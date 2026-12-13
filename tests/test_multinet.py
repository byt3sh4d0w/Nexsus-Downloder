"""Multi-adapter scheduler + HTTP range correctness + reliability, against a real local HTTP server (tests/netsim.py).
Adapter speeds are caps on each simulated adapter's TOTAL rate. These are loopback simulations: they verify the scheduling and
HTTP logic, NOT real Wi-Fi/Ethernet hardware (see README, 'Verifying on Windows')."""
import hashlib, os, statistics, sys, tempfile, threading, time, unittest
import json
import subprocess
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolate  # noqa: F401,E402  (keeps tests out of the real ~/NexusDownloader; must stay first)
from core import downloader as D
from core import scheduler as S
from core.partmap import restore_layout
from core.shared_capacity import SharedCapacityObserver
from core.network_monitor import NetworkMonitor, is_virtual
from netsim import IPS, Sim, make_downloader, run

MB = 1_000_000
A, B, C, E, F, G = IPS[:6]


class Clock:
    def __init__(self): self.t = 100.0
    def __call__(self): return self.t


class SchedulerUnit(unittest.TestCase):
    """Pure scheduling logic with a fake clock."""

    def test_startup_read_sizes_are_small_only_for_short_multipath_responses(self):
        s = self.mk()
        default = 256 * 1024
        self.assertEqual(s.read_block_size(A, default, range_bytes=384 * 1024), 64 * 1024)
        self.assertEqual(s.read_block_size(A, default, range_bytes=MB), default)
        self.assertEqual(s.read_block_size(A, 32 * 1024, range_bytes=384 * 1024), 32 * 1024)
        s.add_adapter(B, capacity=0)
        self.assertEqual(s.read_block_size(A, default, range_bytes=384 * 1024), default)
        s.add_adapter(B)
        s.adapters[A].last_rate = 4 * MB
        self.assertEqual(s.read_block_size(A, default, range_bytes=384 * 1024), default)

    def test_pending_partition_keeps_both_pieces_claimable_without_overlap(self):
        s = self.mk(2, MB)
        self.assertEqual(s.claim(A), 0)
        s.adapters[A].last_rate = 8 * MB
        s.adapters[B].last_rate = MB
        self.assertIs(s.claim(B), S.WAIT)
        cuts = []

        def partition(idx, suffix):
            cuts.append((idx, suffix))
            return 2

        self.assertEqual(s.claim_partition(B, partition), 1)
        idx, suffix = cuts[0]
        self.assertEqual(idx, 1)
        self.assertEqual(s.remaining[1] + s.remaining[2], MB)
        self.assertEqual(s.remaining[2], suffix)
        self.assertEqual(s.claim(A), 2)
        self.assertEqual(s.left, 2 * MB)

    def test_pending_partition_avoids_small_ranges_and_spare_fast_workers(self):
        for size, fast_capacity in ((384 * 1024, 1), (MB, 2)):
            with self.subTest(size=size, fast_capacity=fast_capacity):
                s = self.mk(2, size)
                self.assertEqual(s.claim(A), 0)
                s.add_adapter(A, capacity=fast_capacity).last_rate = 8 * MB
                s.adapters[B].last_rate = MB
                partition = mock.Mock(return_value=2)
                self.assertIs(s.claim_partition(B, partition), S.WAIT)
                partition.assert_not_called()
                self.assertEqual(list(s.queue), [1])
                self.assertEqual(s.remaining[1], size)

    def test_slow_lane_uses_bounded_read_blocks_for_tail_decisions(self):
        s = self.mk(2)
        fast, slow = s.adapters[A], s.adapters[B]
        self.assertEqual(s.read_block_size(B, 256 * 1024), 256 * 1024)
        fast.last_rate = 8 * MB
        slow.last_rate = MB
        slow.active = 4
        self.assertEqual(s.read_block_size(B, 256 * 1024), 64 * 1024)
        self.assertEqual(s.read_block_size(B, 64 * 1024), 64 * 1024)
        self.assertEqual(s.read_block_size(A, 256 * 1024), 256 * 1024)
        slow.last_rate = fast.last_rate
        self.assertEqual(s.read_block_size(B, 256 * 1024), 256 * 1024)

    def test_slow_tail_can_use_a_free_slot_on_a_busy_fast_adapter(self):
        s = self.mk(2, MB)
        s.claim(A)
        donor = s.claim(B)
        s.adapters[A].last_rate = 8 * MB
        s.adapters[B].last_rate = MB
        self.assertFalse(s.should_preempt(donor, B))
        s.add_adapter(A, capacity=4)
        self.assertTrue(s.should_preempt(donor, B))

    def mk(self, n=40, size=1000, clock=None):
        s = S.RangeScheduler([(i, i * size, (i + 1) * size - 1) for i in range(n)], n * size, clock or Clock())
        for ip in (A, B): s.add_adapter(ip)
        return s

    def feed(self, s, clk, ip, rate, secs=2.0):
        for _ in range(int(secs * 10)):
            clk.t += 0.1; s.on_bytes(ip, int(rate * 0.1))

    def test_connection_targets_respect_budget_and_keep_each_admitted_path(self):
        self.assertEqual(S.connection_targets([A, B, C], 8), {A: 3, B: 3, C: 2})
        self.assertEqual(S.connection_targets([A, B], 8, {A: 8 * MB, B: MB}), {A: 7, B: 1})
        self.assertEqual(S.connection_targets([A, B], 8, {A: 8 * MB}), {A: 4, B: 4})
        self.assertEqual(S.connection_targets([A, B, C], 2), {A: 1, B: 1})

    def test_unassigned_adapter_does_not_hold_back_a_live_path(self):
        s = self.mk(2, MB)
        s.add_adapter(A, capacity=0)
        s.adapters[A].last_rate = 8 * MB
        s.adapters[B].last_rate = MB
        s.left = MB
        self.assertIsInstance(s.claim(B), int)
        self.assertIsInstance(s.claim(B), int)

    def test_ranges_are_exclusive_and_all_complete(self):
        s = self.mk(10); got = []
        while True:
            a, b = s.claim(A), s.claim(B)
            for ip, i in ((A, a), (B, b)):
                if i is S.DONE or i is S.WAIT: continue
                got.append(i); s.complete(i, ip)
            if a is S.DONE and b is S.DONE: break
        self.assertEqual(sorted(got), list(range(10)), "every range handed out exactly once")

    def test_unknown_rate_explores_then_slow_adapter_is_held_back_only_at_the_tail(self):
        clk = Clock(); s = self.mk(40, MB, clk)
        self.assertIsInstance(s.claim(B), int, "no measurement yet -> may claim")
        self.feed(s, clk, A, 8 * MB); self.feed(s, clk, B, 0.5 * MB)
        s.left = 40 * MB                                        # lots left: the slow adapter still contributes
        s.inflight.clear(); self.assertIsInstance(s.claim(B), int)
        s.left = MB                                              # almost done: a 1 MB range on a ~0.25 MB/s share (4 s) is too slow
        self.assertTrue(s.inflight); self.assertIs(s.claim(B), S.WAIT)
        self.assertIsInstance(s.claim(A), int, "the fast adapter keeps claiming")

    def test_holding_back_can_never_stall_the_download(self):
        """Regression: after many failures every adapter looked slow while `left` was small -> all workers waited forever."""
        clk = Clock(); s = self.mk(40, MB, clk)
        s.adapters[A].last_rate, s.adapters[B].last_rate = 20_000.0, 10_000.0; s.left = 1000
        self.assertIsInstance(s.claim(B), int, "nothing in flight: somebody must take the range")
        self.assertIs(s.claim(B), S.WAIT, "something in flight and a faster adapter is available: B waits")
        s.adapters[A].until = clk.t + 100                         # the only faster adapter is suspended -> no reason to wait for it
        self.assertIsInstance(s.claim(B), int)

    def test_failures_suspend_then_readmit_with_exponential_cooldown(self):
        clk = Clock(); s = self.mk(5, 10, clk); i = s.claim(A)
        d, fatal = s.fail(i, A, RuntimeError("x")); self.assertFalse(fatal); self.assertGreater(d, 0)
        i = s.claim(A); s.fail(i, A, RuntimeError("x"))                          # 2nd consecutive failure -> suspended
        self.assertIs(s.claim(A), S.WAIT); self.assertTrue(s.report()[A]["suspended"])
        self.assertIsInstance(s.claim(B), int, "healthy adapters keep working")
        clk.t += 4.0; self.assertFalse(s.report()[A]["suspended"], "cooldown expired -> re-admitted")
        i = s.claim(A); self.assertIsInstance(i, int); s.complete(i, A); self.assertEqual(s.adapters[A].strikes, 0)
        # repeated suspensions lengthen the cooldown but never beyond the cap
        for _ in range(12):
            for _ in range(2):
                clk.t += 100; j = s.claim(A)
                if isinstance(j, int): s.attempts.clear(); s.fail(j, A, RuntimeError("x"))
        self.assertLessEqual(s.adapters[A].until - clk.t, S.MAX_COOLDOWN * 1.2 + 0.01)

    def test_range_attempts_are_bounded(self):
        s = self.mk(1, 10); last = None
        for _ in range(S.MAX_ATTEMPTS):
            clk = s.clock; clk.t += 100
            i = s.claim(A if s.claim(A) is not S.WAIT else B); last = s.fail(i, A, RuntimeError("boom"))
        self.assertTrue(last[1]); self.assertIs(s.claim(B), S.DONE, "after the fatal failure nobody claims more")

    def test_release_returns_range_without_penalty(self):
        s = self.mk(1, 10); i = s.claim(A); s.release(i, A)
        self.assertEqual((s.adapters[A].errors, s.adapters[A].fails), (0, 0)); self.assertEqual(s.claim(B), i)

    def test_tail_claim_uses_remaining_bytes_of_released_range(self):
        clk = Clock()
        s = self.mk(2, MB, clk)
        first = s.claim(A)
        second = s.claim(A)
        s.on_bytes(A, MB - 10_000, range_id=second)
        s.release(second, A)
        clk.t += S.WINDOW + 1
        s.adapters[A].last_rate = 8 * MB
        s.adapters[B].last_rate = MB
        self.assertIn(first, s.inflight)
        self.assertEqual(s.claim(B), second)

    def test_slow_tail_handoff_preserves_progress_and_cooldown(self):
        clk = Clock()
        s = self.mk(1, MB, clk)
        idx = s.claim(B)
        s.on_bytes(B, MB // 2, range_id=idx)
        clk.t += S.WINDOW + 1
        s.adapters[A].last_rate = 8 * MB
        s.adapters[B].last_rate = MB
        self.assertTrue(s.should_preempt(idx, B))
        self.assertIs(s.claim(A), S.WAIT, "the first worker still owns the range")
        s.release(idx, B, cooldown=S.PREEMPT_COOLDOWN)
        self.assertIs(s.claim(B), S.WAIT, "the donor cannot immediately reclaim it")
        self.assertEqual(s.claim(A), idx)
        self.assertEqual(s.remaining[idx], MB // 2)
        s.release(idx, A)
        clk.t += S.PREEMPT_COOLDOWN + 1
        s.adapters[A].until = clk.t + 1
        self.assertEqual(s.claim(B), idx)
        clk.t += 2
        self.assertFalse(s.should_preempt(idx, B), "each range can hand off at the tail once")

    def test_tail_handoff_does_not_interrupt_useful_work(self):
        clk = Clock()
        s = self.mk(2, MB, clk)
        idx = s.claim(B)
        s.adapters[A].last_rate = 8 * MB
        s.adapters[B].last_rate = MB
        self.assertFalse(s.should_preempt(idx, B), "a free worker can claim queued work")
        s.claim(A)
        self.assertFalse(s.should_preempt(idx, B), "the other adapter is busy")

    def test_split_partmap_rejects_overlap_gap_and_invalid_progress(self):
        planned = [(0, 0, 99), (1, 100, 199)]
        meta = {"version": 2, "ranges": [[0, 49], [100, 199], [50, 99]], "progress": [20, 100, 50]}
        self.assertEqual(restore_layout(meta, planned)[1], {0: 20, 1: 100, 2: 50})
        for ranges, progress in (
            ([[0, 50], [100, 199], [50, 99]], [20, 100, 50]),
            ([[0, 48], [100, 199], [50, 99]], [20, 100, 50]),
            (meta["ranges"], [51, 100, 50]),
            (meta["ranges"], [True, 100, 50]),
        ):
            with self.subTest(ranges=ranges, progress=progress), self.assertRaises(ValueError):
                restore_layout(dict(meta, ranges=ranges, progress=progress), planned)

    def test_split_moves_only_unwritten_bytes_when_it_beats_a_full_handoff(self):
        s = self.mk(2, MB)
        first = s.claim(B)
        s.adapters[A].last_rate = 8 * MB
        s.adapters[B].last_rate = MB
        with s.lock:
            self.assertEqual(s.split_suffix(first, B), 0, "idle workers can use queued work")
        second = s.claim(A)
        with s.lock:
            self.assertEqual(s.split_suffix(first, B), 0, "the faster adapter already has work")
        s.complete(second, A)
        s.on_bytes(B, 200_000, range_id=first)
        left = s.left
        with s.lock:
            self.assertEqual(s.split_suffix(first, B), 0, "a much faster peer should take the whole remainder")
            s.adapters[A].last_rate = MB
            suffix = s.split_suffix(first, B)
            self.assertEqual(suffix, 350_000)
            s.enqueue_split(first, 2, suffix)
        self.assertEqual(s.left, left)
        self.assertEqual(s.remaining[first], 450_000)
        self.assertEqual(s.claim(A), 2)
        self.assertIn(first, s.inflight)


class SharedCapacityUnit(unittest.TestCase):
    def test_reference_is_invalidated_when_its_adapter_leaves_the_plan(self):
        self.sample({A: 4 * MB}, {A: 8})
        self.sample({B: 4 * MB}, {B: 8}, samples=1)
        self.sample({A: 2 * MB, B: 2 * MB}, {A: 4, B: 4})
        self.assertIsNone(self.observer.report)

    def setUp(self):
        self.observer = SharedCapacityObserver()
        self.now = 0.0
        self.totals = {}

    def sample(self, rate, workers, samples=8, *, loaded=True):
        for _ in range(samples):
            self.now += .5
            for ip in rate:
                self.totals[ip] = self.totals.get(ip, 0) + rate[ip] * .5
            self.observer.observe(self.now, workers, {ip: self.totals[ip] for ip in workers}, loaded=loaded)

    def test_requires_a_stable_solo_reference_and_two_combined_windows(self):
        self.sample({A: 4 * MB}, {A: 8})
        self.sample({A: 2 * MB, B: 2 * MB}, {A: 4, B: 4}, samples=5)
        self.assertIsNone(self.observer.report)
        self.sample({A: 2 * MB, B: 2 * MB}, {A: 4, B: 4}, samples=3)
        self.assertEqual(self.observer.report["combined_bytes_per_second"], 4 * MB)
        self.assertEqual(self.observer.marginal["added_workers"], {B: 4})
        self.assertEqual(self.observer.marginal["gain_bytes_per_second"], 0)
        self.sample({A: 4 * MB, B: 4 * MB}, {A: 4, B: 4}, samples=6)
        self.assertIsNone(self.observer.report)

    def test_independent_traffic_reports_gain_without_a_shared_signal(self):
        self.sample({A: 4 * MB}, {A: 8})
        self.sample({A: 4 * MB, B: 4 * MB}, {A: 4, B: 4})
        self.assertIsNone(self.observer.report)
        self.assertEqual(self.observer.marginal["gain_bytes_per_second"], 4 * MB)

    def test_startup_and_unloaded_traffic_do_not_infer_a_shared_ceiling(self):
        self.sample({A: 2 * MB, B: 2 * MB}, {A: 4, B: 4}, samples=24)
        self.assertIsNone(self.observer.report)
        self.sample({A: 4 * MB}, {A: 8})
        self.sample({A: 2 * MB, B: 2 * MB}, {A: 4, B: 4}, samples=12, loaded=False)
        self.assertIsNone(self.observer.report)
        self.assertIsNone(self.observer.marginal)

    def test_measurement_gap_discards_stale_reference(self):
        self.sample({A: 4 * MB}, {A: 8})
        self.now += 2
        self.sample({A: 2 * MB, B: 2 * MB}, {A: 4, B: 4}, samples=12)
        self.assertIsNone(self.observer.report)
        self.assertIsNone(self.observer.marginal)

    def test_one_congested_window_does_not_confirm_a_ceiling(self):
        self.sample({A: 4 * MB}, {A: 8})
        self.sample({A: 2 * MB, B: 2 * MB}, {A: 4, B: 4}, samples=5)
        self.assertIsNone(self.observer.report)
        self.sample({A: 4 * MB, B: 4 * MB}, {A: 4, B: 4})
        self.assertIsNone(self.observer.report)

    def test_short_unloaded_gap_does_not_invalidate_completed_windows(self):
        self.sample({A: 4 * MB}, {A: 8})
        shared = {A: 2 * MB, B: 2 * MB}
        workers = {A: 4, B: 4}
        self.sample(shared, workers, samples=5)
        self.assertIsNone(self.observer.report)
        self.sample(shared, workers, samples=1, loaded=False)
        self.sample(shared, workers, samples=4)
        self.assertIsNotNone(self.observer.report)
        self.sample(shared, workers, samples=13, loaded=False)
        self.assertIsNone(self.observer.report)

    def test_worker_shift_measures_gain_only_after_the_new_plan_settles(self):
        self.sample({A: 3 * MB, B: 2 * MB}, {A: 4, B: 4})
        self.sample({A: 4 * MB, B: 2 * MB}, {A: 5, B: 3}, samples=5)
        self.assertIsNone(self.observer.marginal)
        self.sample({A: 4 * MB, B: 2 * MB}, {A: 5, B: 3}, samples=3)
        self.assertEqual(self.observer.marginal["added_workers"], {A: 1})
        self.assertEqual(self.observer.marginal["gain_bytes_per_second"], MB)
        self.assertIsNone(self.observer.report)

    def test_ceiling_signal_under_varied_rates_and_window_jitter(self):
        for solo in (2 * MB, 7 * MB, 24 * MB):
            for share in (.25, .45, .65):
                for gain in (0, .35):
                    with self.subTest(solo=solo, share=share, gain=gain):
                        self.setUp()
                        self.sample({A: solo}, {A: 8})
                        for jitter in (.95, 1.08, .97, 1.03, 1, 1.04, .96, 1.02):
                            total = solo * (1 + gain) * jitter
                            self.sample({A: share * total, B: (1 - share) * total},
                                        {A: 4, B: 4}, samples=1)
                        self.assertEqual(self.observer.report is not None, gain == 0)


class VirtualInterfaces(unittest.TestCase):
    def test_virtual_names_are_recognised_and_start_excluded(self):
        for n in ("vEthernet (Default Switch)", "VMware Network Adapter VMnet8", "Tailscale", "docker0", "OpenVPN TAP-Windows", "WireGuard Tunnel", "Loopback Pseudo-Interface 1"):
            self.assertTrue(is_virtual(n), n)
        for n in ("Wi-Fi", "Ethernet", "Ethernet 2", "Local Area Connection", "Cellular", "USB Ethernet"):
            self.assertFalse(is_virtual(n), n)
        import collections
        st = collections.namedtuple("st", "isup speed"); ad = collections.namedtuple("ad", "family address")
        import socket
        stats = {"Ethernet": st(True, 1000), "vEthernet (WSL)": st(True, 10000), "Wi-Fi": st(True, 300)}
        addrs = {k: [ad(socket.AF_INET, ip)] for k, ip in zip(stats, ("10.0.0.2", "172.20.0.1", "192.168.1.5"))}
        with mock.patch("core.network_monitor.psutil.net_if_stats", return_value=stats), mock.patch("core.network_monitor.psutil.net_if_addrs", return_value=addrs):
            rows = {i.ifname: i for i in NetworkMonitor().snapshot()}
        self.assertEqual({k: (v.enabled, v.virtual) for k, v in rows.items()},
                         {"Ethernet": (True, False), "vEthernet (WSL)": (False, True), "Wi-Fi": (True, False)})


class Base(unittest.TestCase):
    def sim(self, size=12 * MB, **kw):
        s = Sim(size, **kw); self.addCleanup(s.close); return s

    def done(self, job, dt, ok, label=""):
        self.assertEqual(job.info.status, "COMPLETED", f"{label}: {job.info.status} {job.info.error}")
        self.assertTrue(ok, f"{label}: downloaded bytes differ from the remote file")
        self.assertFalse(os.path.exists(job.path + ".parts"), "temp parts cleaned up")


class SchedulerPerformance(Base):
    def test_one_adapter(self):
        s = self.sim(8 * MB, rates={A: 8 * MB}); j, dt, ok = run(D, s, [A]); self.done(j, dt, ok)
        self.assertEqual(j.info.network_mode, "SINGLE-NETWORK"); self.assertLess(dt, 2.5)

    def test_two_equal_adapters_add_up(self):
        def timed_transfer(adapters):
            sim = Sim(16 * MB, rates={A: 4 * MB, B: 4 * MB})
            try:
                job, elapsed, intact = run(D, sim, adapters)
                self.done(job, elapsed, intact)
                self.assertEqual(set(job.network_usage()), set(adapters))
                return elapsed, job.info.network_mode
            finally:
                sim.close()

        trials = []
        for _ in range(3):
            single, single_mode = timed_transfer([A])
            combined, combined_mode = timed_transfer([A, B])
            self.assertEqual(single_mode, "SINGLE-NETWORK")
            self.assertEqual(combined_mode, "COMBINED")
            trials.append((single, combined))
        # Use the median paired ratio so one slow sample does not decide the result.
        self.assertLess(statistics.median(combined / single for single, combined in trials), 0.7, trials)

    def test_strongly_asymmetric_adapters_never_slower_than_the_fastest(self):
        """The v10.4.1 regression: 8 + 1 MB/s took 12.3 s vs 3.3 s for the fast adapter alone."""
        s = self.sim(24 * MB, rates={A: 8 * MB, B: 1 * MB})
        j1, t1, ok1 = run(D, s, [A]); self.done(j1, t1, ok1)
        s.served.clear(); j2, t2, ok2 = run(D, s, [A, B]); self.done(j2, t2, ok2)
        self.assertLess(t2, t1 * 1.25, f"combined {t2:.1f}s vs fastest alone {t1:.1f}s")
        self.assertGreater(s.served[A], 4 * s.served.get(B, 1), "the fast adapter carried most of the bytes")

    def test_three_adapters_with_different_speeds(self):
        s = self.sim(28 * MB, rates={A: 8 * MB, B: 4 * MB, C: 2 * MB})
        j1, t1, ok1 = run(D, s, [A]); self.done(j1, t1, ok1)
        j2, t2, ok2 = run(D, s, [A, B, C]); self.done(j2, t2, ok2)
        self.assertLess(t2, t1 * 0.85, (t1, t2))
        self.assertEqual(set(j2.network_usage()), {A, B, C}, "every adapter contributed")

    def test_six_adapters(self):
        rates = dict(zip((A, B, C, E, F, G), (6 * MB, 5 * MB, 4 * MB, 3 * MB, 2 * MB, 1 * MB)))
        s = self.sim(30 * MB, rates=rates)
        j1, t1, ok1 = run(D, s, [A]); self.done(j1, t1, ok1)
        j2, t2, ok2 = run(D, s, list(rates), connections=12); self.done(j2, t2, ok2)
        self.assertLess(t2, t1 * 0.8, (t1, t2)); self.assertEqual(len(j2.adapter_report()), 6)

    def test_shared_uplink_bottleneck_does_not_hurt(self):
        """Adapters that share one uplink cannot add speed; combining must not make it worse either."""
        s = self.sim(12 * MB, rates={A: 8 * MB, B: 8 * MB}, cap=4 * MB)
        j1, t1, ok1 = run(D, s, [A]); self.done(j1, t1, ok1)
        j2, t2, ok2 = run(D, s, [A, B]); self.done(j2, t2, ok2)
        self.assertLess(t2, t1 * 1.3, (t1, t2))

    def test_fast_adapter_becomes_slow(self):
        s = self.sim(24 * MB, rates={A: 8 * MB, B: 2 * MB})
        # Baseline: the formerly-slow adapter alone, measured in the *same* run so the
        # comparison is load-invariant. The old hardcoded 24/2*0.85 threshold assumed an
        # idle machine; under the full suite it fluctuated between 10.1 s and 11.9 s for
        # the same scheduler. Same pattern as test_strongly_asymmetric below.
        j1, t1, ok1 = run(D, s, [B]); self.done(j1, t1, ok1, "B alone (formerly slow)")
        s.served.clear()
        threading.Timer(1.0, lambda: s.rates.update({A: 0.5 * MB})).start()
        j, dt, ok = run(D, s, [A, B]); self.done(j, dt, ok, "A fast then slow + B")
        self.assertLess(dt, t1 * 0.85, f"combined {dt:.1f}s vs formerly-slow adapter alone {t1:.1f}s")

    def test_slow_adapter_recovers_and_contributes_again(self):
        s = self.sim(40 * MB, rates={A: 6 * MB, B: 0.3 * MB})
        threading.Timer(2.0, lambda: s.rates.update({B: 6 * MB})).start()
        j, dt, ok = run(D, s, [A, B]); self.done(j, dt, ok)
        self.assertGreater(s.served[B], 0.2 * 40 * MB, f"B served only {s.served[B] / MB:.1f} MB after recovering")

    def test_adapter_disconnects_during_download(self):
        s = self.sim(24 * MB, rates={A: 4 * MB, B: 4 * MB})
        threading.Timer(1.0, lambda: s.dead.add(B)).start()
        j, dt, ok = run(D, s, [A, B]); self.done(j, dt, ok)
        rep = j.adapter_report(); self.assertGreater(rep[B]["errors"], 0); self.assertTrue(rep[B]["error"])
        self.assertLess(dt, 30)

    def test_adapter_that_appears_during_download_is_adopted(self):
        s = self.sim(24 * MB, rates={A: 2 * MB, B: 2 * MB}); t0 = time.monotonic()
        j, out = make_downloader(D, s, [A], network_provider=lambda: [A] if time.monotonic() - t0 < 1.5 else [A, B])
        j.ADAPTER_REFRESH = 0.3; j.start(); j.wait(60)
        self.assertEqual(j.info.status, "COMPLETED", j.info.error); self.assertEqual(hashlib.sha256(open(out, "rb").read()).hexdigest(), s.sha())
        self.assertGreater(s.served.get(B, 0), 0.25 * 24 * MB); self.assertEqual(j.info.network_mode, "COMBINED")
        self.assertEqual(sum(j.network_plan().values()), j.connections)

    def test_rebalances_connections_without_exceeding_budget(self):
        sim = self.sim(24 * MB, rates={A: 3 * MB, B: MB})
        job, _ = make_downloader(D, sim, [A, B], connections=8, expected_sha256=sim.sha())
        job.ADAPTER_REFRESH = 0.2
        job.start()
        plans = []
        deadline = time.monotonic() + 20
        while job.is_alive() and time.monotonic() < deadline:
            plan = job.network_plan()
            if plan and (not plans or plans[-1] != plan):
                plans.append(plan)
            time.sleep(0.02)
        job.wait(1)
        self.assertEqual(job.info.status, "COMPLETED", job.info.error)
        self.assertTrue(any(plan.get(A, 0) > 4 for plan in plans), plans)
        self.assertTrue(all(sum(plan.values()) == 8 and plan.get(B, 0) >= 1 for plan in plans), plans)

    def test_no_silent_default_route_when_selected_adapters_vanish(self):
        s = self.sim(2 * MB, rates={})
        j, out = make_downloader(D, s, ["127.0.0.9"], max_retries=0); j._local_ipv4s = lambda: {"127.0.0.1"}
        j.start(); j.wait(20)
        self.assertEqual(j.info.status, "ERROR"); self.assertIn("selected network adapters", j.info.error); self.assertEqual(s.requests, 0)


class HttpCorrectness(Base):
    def check(self, s, ips=(A, B), label="", **kw):
        j, dt, ok = run(D, s, list(ips), **kw); self.done(j, dt, ok, label); return j

    def test_sizes_including_boundaries(self):
        M = D.Downloader.MIN_CHUNK
        for n in (0, 1, 100, M - 1, M, M + 1, 3 * M, 3 * M + 7, 8 * M + 3):
            s = self.sim(n); j, dt, ok = run(D, s, [A, B], timeout=30); self.done(j, dt, ok, f"size {n}")
            self.assertEqual(os.path.getsize(j.path), n)

    def test_server_ignores_range_falls_back_to_single_stream(self):
        s = self.sim(6 * MB); s.ignore_range = True; self.check(s, label="ignore-range")

    def test_invalid_content_range_is_never_trusted(self):
        s = self.sim(6 * MB); s.bad_range = True; self.check(s, label="bad Content-Range")

    def test_truncated_responses_are_retried_without_corruption(self):
        s = self.sim(8 * MB, rates={A: 8 * MB, B: 8 * MB}); s.truncate_every = 3; self.check(s, label="truncated")

    def test_transient_503s_are_retried(self):
        s = self.sim(8 * MB); s.flaky_pct = 30; self.check(s, label="flaky", ips=(A, B, C))

    def test_redirect_is_followed(self):
        s = self.sim(4 * MB); s.url = s.url.rsplit("/", 1)[0] + "/r"; self.check(s, label="redirect")

    def test_remote_file_changing_mid_download_never_mixes_versions(self):
        s = self.sim(8 * MB, rates={A: 4 * MB, B: 4 * MB}); old = s.sha()
        import random; s.new_blob = random.Random(99).randbytes(8 * MB); s.change_after = 4
        new_sha = hashlib.sha256(s.new_blob).hexdigest()
        j, dt, ok_new = run(D, s, [A, B], expect_sha=new_sha)
        self.assertEqual(j.info.status, "COMPLETED", j.info.error)
        self.assertTrue(ok_new, "result must be the complete NEW file, never a mix of old and new bytes"); self.assertNotEqual(new_sha, old)

    def test_validator_in_layout_wipes_stale_parts(self):
        s = self.sim(6 * MB); j, out = make_downloader(D, s, [A, B])
        pd = out + ".parts"; os.makedirs(pd); open(os.path.join(pd, "layout.txt"), "w").write("v3:1:1:1:\"old-etag\"")
        open(os.path.join(pd, "0.part"), "wb").write(b"stale-from-another-version")
        j.start(); j.wait(60); self.assertEqual(j.info.status, "COMPLETED"); self.assertEqual(hashlib.sha256(open(out, "rb").read()).hexdigest(), s.sha())

    def test_connection_is_bound_to_the_selected_adapter(self):
        s = self.sim(4 * MB)
        j, dt, ok = run(D, s, [B]); self.done(j, dt, ok)
        self.assertEqual(set(s.served), {B}, "server saw bytes only from the selected source address")


class SimultaneousJobs(Base):
    def test_two_jobs_share_two_adapters_and_rates_are_summed_across_jobs(self):
        import time
        from core.network_monitor import attribute_rates
        s = self.sim(16 * MB, rates={A: 4 * MB, B: 4 * MB})
        j1, _ = make_downloader(D, s, [A, B]); j2, _ = make_downloader(D, s, [A, B])
        j1.start(); j2.start()
        seen = {}
        t0 = time.time()
        while time.time() - t0 < 60 and (j1.info.status == "DOWNLOADING" or j2.info.status == "DOWNLOADING" or j1.info.status == "QUEUED"):
            if j1.info.status == j2.info.status == "DOWNLOADING":
                per_ip, _ = attribute_rates([j1.adapter_report(), j2.adapter_report()], j1.info.speed + j2.info.speed)
                for ip, r in per_ip.items():
                    seen[ip] = max(seen.get(ip, 0.0), r)
            time.sleep(0.1)
        j1.wait(60); j2.wait(60)
        self.assertEqual((j1.info.status, j2.info.status), ("COMPLETED", "COMPLETED"))
        for ip in (A, B):
            self.assertGreater(seen.get(ip, 0), 0, f"adapter {ip} measured while both jobs ran")


class Reliability(Base):
    def test_pending_partition_requests_disjoint_http_ranges(self):
        size = 4 * 1024**2
        sim = self.sim(size, rates={A: 8 * MB, B: 4 * MB})
        job, _ = make_downloader(D, sim, [A, B], connections=2, expected_sha256=sim.sha())
        claim = S.RangeScheduler.claim
        requested = []
        cut = []
        handler = sim.srv.RequestHandlerClass
        serve = handler.do_GET

        def record_request(request):
            header = request.headers.get("Range")
            if header:
                start, end = map(int, header.removeprefix("bytes=").split("-"))
                if end > start:
                    with sim.lock:
                        requested.append((start, end))
            serve(request)

        def request_partition(scheduler, ip):
            with scheduler.lock:
                # Reserve a pending range for B even if its worker starts late.
                if not cut and scheduler.queue and (ip == B or len(scheduler.queue) == 1):
                    return S.WAIT
            return claim(scheduler, ip)

        def force_partition(scheduler, ip, partition):
            with scheduler.lock:
                if not scheduler.queue or cut or ip != B:
                    return S.WAIT
                idx = scheduler.queue[0]
                suffix = scheduler.remaining[idx] // 2
                child = partition(idx, suffix)
                if child is None:
                    return S.WAIT
                scheduler.queue.popleft()
                scheduler.inflight.add(idx)
                scheduler.adapters[ip].active += 1
                scheduler.enqueue_split(idx, child, suffix)
                cut.append(suffix)
                return idx

        with mock.patch.object(handler, "do_GET", record_request), \
             mock.patch.object(D.Downloader, "MIN_CHUNK", 1024**2), \
             mock.patch.object(S.RangeScheduler, "claim", request_partition), \
             mock.patch.object(S.RangeScheduler, "claim_partition", force_partition), \
             mock.patch.object(S.RangeScheduler, "split_suffix", return_value=0), \
             mock.patch.object(S.RangeScheduler, "should_preempt", return_value=False):
            job.start()
            job.wait(20)

        self.assertEqual(job.info.status, "COMPLETED", job.info.error)
        self.assertEqual(cut, [512 * 1024])
        self.assertEqual(job.discarded_split_bytes, 0)
        cursor = 0
        for start, end in sorted(requested):
            self.assertEqual(start, cursor)
            cursor = end + 1
        self.assertEqual(cursor, size)

    def test_stop_during_rate_wait_does_not_write_buffered_data(self):
        sim = self.sim(2 * MB)
        job, out = make_downloader(D, sim, [A], connections=2)
        with mock.patch.object(job, "_rate_wait", side_effect=lambda n: job._stop.set()), \
             mock.patch.object(job, "_write_range_at", wraps=job._write_range_at) as write:
            job.start()
            job.wait(10)
        self.assertFalse(job.is_alive())
        write.assert_not_called()
        self.assertEqual(job.info.done, 0)
        self.assertFalse(os.path.exists(out))

    def test_split_keeps_concurrent_writes_disjoint_and_counts_discarded_bytes(self):
        size = 4 * 1024**2
        sim = self.sim(size, rates={A: 8 * MB, B: 4 * MB})
        job, out = make_downloader(D, sim, [A, B], connections=2, expected_sha256=sim.sha())
        write = job._write_range_at
        writes = []
        split = threading.Event()
        suffix_started = threading.Event()
        boundaries = []
        lock = threading.Lock()

        def split_once(scheduler, idx, ip):
            if ip != B or split.is_set() or scheduler.remaining[idx] < 512 * 1024:
                return 0
            start = idx * 1024**2
            suffix = scheduler.remaining[idx] // 2
            boundaries.extend((start + 1024**2 - suffix, start + 1024**2))
            split.set()
            return suffix

        def record_write(fd, fh, use_pwrite, pos, data):
            if split.is_set():
                boundary, end = boundaries
                if boundary <= pos < end:
                    suffix_started.set()
                elif pos + len(data) == boundary and not suffix_started.wait(5):
                    raise OSError("the suffix did not start while its donor was still active")
            write(fd, fh, use_pwrite, pos, data)
            with lock:
                writes.append((pos, len(data)))

        with mock.patch.object(D.Downloader, "MIN_CHUNK", 1024**2), \
             mock.patch.object(S.RangeScheduler, "split_suffix", split_once), \
             mock.patch.object(job, "_write_range_at", side_effect=record_write):
            job.start()
            job.wait(20)
        self.assertTrue(split.is_set())
        self.assertTrue(suffix_started.is_set())
        self.assertEqual(job.info.status, "COMPLETED", job.info.error)
        self.assertEqual(job.discarded_split_bytes, 128 * 1024)
        cursor = 0
        for start, length in sorted(writes):
            self.assertEqual(cursor, start)
            cursor += length
        self.assertEqual(cursor, size)
        with open(out, "rb") as completed:
            self.assertEqual(hashlib.file_digest(completed, "sha256").hexdigest(), sim.sha())

    def test_resume_restores_completed_split_suffix_without_refetching_it(self):
        size = 2 * 1024**2
        sim = self.sim(size)
        job, out = make_downloader(D, sim, [A, B], connections=2, expected_sha256=sim.sha())
        chunk = 1024**2
        prefix = 128 * 1024
        boundary = chunk // 2
        with open(out + ".part", "wb") as staged:
            staged.truncate(size)
            staged.write(sim.blob[:prefix])
            staged.seek(boundary)
            staged.write(sim.blob[boundary:chunk])
        with open(out + ".partmap", "w", encoding="utf-8") as checkpoint:
            json.dump({"version": 2, "total": size, "validator": sim.etag, "chunk": chunk,
                       "ranges": [[0, boundary - 1], [chunk, size - 1], [boundary, chunk - 1]],
                       "progress": [prefix, 0, chunk - boundary]}, checkpoint)
        with mock.patch.object(D.Downloader, "MIN_CHUNK", chunk):
            job.start()
            job.wait(20)
        self.assertEqual(job.info.status, "COMPLETED", job.info.error)
        self.assertEqual(sum(sim.served.values()), size - prefix - (chunk - boundary))

    def test_restart_after_process_kill_during_split(self):
        size = 6 * 1024**2
        sim = self.sim(size, rates={A: MB, B: MB})
        job, out = make_downloader(D, sim, [A, B], connections=2, expected_sha256=sim.sha())
        child_code = """
import json
import os
import sys
from core.downloader import Downloader
from core.scheduler import RangeScheduler
from core.security import DestinationPolicy

Downloader.MIN_CHUNK = 1024**2
RangeScheduler.split_suffix = lambda s, idx, ip: s.remaining[idx] // 2 if s.remaining[idx] >= 512 * 1024 else 0
job = Downloader(sys.argv[1], sys.argv[2], connections=2, network_ips=sys.argv[3:],
                 destination_policy=DestinationPolicy(allow_loopback=True))
job._local_ipv4s = lambda: set(sys.argv[3:])
replace = os.replace

def observe_checkpoint(source, destination):
    replace(source, destination)
    if destination != sys.argv[2] + ".partmap":
        return
    with open(destination, encoding="utf-8") as checkpoint:
        split_saved = json.load(checkpoint)["version"] == 2
    if split_saved:
        with open(sys.argv[2] + ".split-saved", "w", encoding="utf-8"):
            pass

os.replace = observe_checkpoint
job.start()
job.wait(30)
"""
        checkpoint = out + ".partmap"
        child = subprocess.Popen([sys.executable, "-c", child_code, sim.url, out, A, B])
        try:
            deadline = time.monotonic() + 10
            while not os.path.isfile(out + ".split-saved"):
                self.assertIsNone(child.poll(), "child exited before saving a split")
                self.assertLess(time.monotonic(), deadline, "no split checkpoint appeared")
                time.sleep(0.025)
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)
        with open(checkpoint, encoding="utf-8") as saved:
            meta = json.load(saved)
        self.assertEqual(meta["version"], 2)
        self.assertFalse(os.path.exists(out))
        self.assertGreater(sum(meta["progress"]), 0)
        with sim.lock:
            sim.rates = {A: 8 * MB, B: 8 * MB}
        write = job._write_range_at
        writes = []
        lock = threading.Lock()

        def record_write(fd, fh, use_pwrite, pos, data):
            write(fd, fh, use_pwrite, pos, data)
            with lock:
                writes.append((pos, pos + len(data)))

        with mock.patch.object(D.Downloader, "MIN_CHUNK", 1024**2), \
             mock.patch.object(job, "_write_range_at", side_effect=record_write):
            job.start()
            job.wait(20)
        self.assertEqual(job.info.status, "COMPLETED", job.info.error)
        for (start, _), progress in zip(meta["ranges"], meta["progress"]):
            if progress:
                self.assertTrue(all(stop <= start or begin >= start + progress for begin, stop in writes))

    def test_preempted_range_preserves_exact_write_coverage(self):
        size = 4 * MB
        sim = self.sim(size, rates={A: 4 * MB, B: 2 * MB})
        job, out = make_downloader(D, sim, [A, B], expected_sha256=sim.sha())
        write = job._write_range_at
        writes = []
        lock = threading.Lock()
        preempted = threading.Event()

        def record_write(fd, fh, use_pwrite, pos, data):
            write(fd, fh, use_pwrite, pos, data)
            with lock:
                writes.append((pos, len(data)))

        def hand_off_once(scheduler, idx, ip):
            with lock:
                if ip != B or preempted.is_set():
                    return False
                preempted.set()
                return True

        with mock.patch.object(job, "_write_range_at", side_effect=record_write):
            with mock.patch.object(S.RangeScheduler, "should_preempt", hand_off_once):
                job.start()
                job.wait(20)

        self.assertTrue(preempted.is_set())
        self.assertEqual(job.info.status, "COMPLETED", job.info.error)
        cursor = 0
        for start, length in sorted(writes):
            self.assertEqual(start, cursor, "a resumed write overlaps or leaves a hole")
            cursor += length
        self.assertEqual(cursor, size)
        with open(out, "rb") as completed:
            self.assertEqual(hashlib.file_digest(completed, "sha256").hexdigest(), sim.sha())

    def test_pause_resume(self):
        s = self.sim(16 * MB, rates={A: 3 * MB, B: 3 * MB}); j, out = make_downloader(D, s, [A, B]); j.start(); time.sleep(1.0)
        j.pause(); time.sleep(0.6); d1 = j.info.done; time.sleep(1.0)
        self.assertLessEqual(j.info.done - d1, 256 * 1024, "no progress while paused (only in-flight buffers)")
        self.assertEqual(j.info.status, "PAUSED"); j.resume(); j.wait(60)
        self.assertEqual(j.info.status, "COMPLETED"); self.assertEqual(hashlib.sha256(open(out, "rb").read()).hexdigest(), s.sha())

    def test_cancel_then_restart_resumes_from_existing_parts(self):
        s = self.sim(24 * MB, rates={A: 4 * MB, B: 4 * MB}); j, out = make_downloader(D, s, [A, B]); j.start(); time.sleep(2.0)
        j.stop(); j.wait(10); partial = j.info.done; self.assertGreater(partial, 2 * MB); served_before = sum(s.served.values())
        j2 = D.Downloader(s.url, out, 8, network_ips=[A, B]); j2._local_ipv4s = lambda: set(IPS) | {"127.0.0.1"}   # "application restart"
        j2.start(); j2.wait(60)
        self.assertEqual(j2.info.status, "COMPLETED"); self.assertEqual(hashlib.sha256(open(out, "rb").read()).hexdigest(), s.sha())
        self.assertLess(sum(s.served.values()) - served_before, 24 * MB - 0.5 * partial, "finished bytes were not downloaded again")

    def test_disk_write_failure_is_reported_not_retried_forever(self):
        s = self.sim(6 * MB); j, out = make_downloader(D, s, [A, B], max_retries=3)
        real = open
        real_os_open = D.os.open
        def bad(path, mode="r", *a, **k):
            if str(path).endswith(".part") and ("a" in mode or "r+" in mode): raise OSError(28, "No space left on device")
            return real(path, mode, *a, **k)
        def bad_os_open(path, flags, *a, **k):
            if str(path).endswith(".part") and (flags & (os.O_WRONLY | os.O_RDWR)): raise OSError(28, "No space left on device")
            return real_os_open(path, flags, *a, **k)
        with mock.patch.object(D, "open", bad, create=True), mock.patch.object(D.os, "open", bad_os_open):
            t = time.perf_counter(); j.start(); j.wait(30)
        self.assertEqual(j.info.status, "ERROR"); self.assertIn("disk", j.info.error.lower()); self.assertLess(time.perf_counter() - t, 10)
        self.assertFalse(os.path.exists(out), "no false completion")

    def test_concurrent_worker_failures_do_not_corrupt(self):
        s = self.sim(12 * MB, rates={A: 4 * MB, B: 4 * MB, C: 4 * MB}); s.flaky_pct = 25; s.truncate_every = 5
        j, dt, ok = run(D, s, [A, B, C], connections=12); self.done(j, dt, ok)

    def test_progress_and_sizes_are_exact(self):
        s = self.sim(10 * MB, rates={A: 8 * MB, B: 8 * MB}); ticks = []
        j, out = make_downloader(D, s, [A, B]); j.on_update = lambda i: ticks.append((i.done, i.total)); j.start(); j.wait(30)
        self.assertEqual((j.info.done, j.info.total, os.path.getsize(out)), (10 * MB, 10 * MB, 10 * MB))
        self.assertTrue(all(d <= t for d, t in ticks if t)); self.assertEqual(sum(j.network_usage().values()) > 0, True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
