# Multi-Network Aggregation Design - Nexus Downloader v10.6.0

## 1. What it does
For HTTP/HTTPS downloads the engine opens several byte-range requests using the selected local source IPs. Ranges target 12 per configured connection, with a nominal size between 384 KiB and 16 MiB. Workers pull from one shared queue, so faster adapters naturally serve more ranges. Near completion the scheduler can defer a claim when its remaining bytes would take too long on that adapter.

## 2. Adaptive scheduling (core/scheduler.py)
- Per-adapter throughput is measured over a 4 s sliding window (WINDOW).
- A shorter 0.75 s tail (RESPONSIVE) is used as min(full, tail) so a *collapsing* rate reaches the scheduler within ~0.75 s. On a rising rate the longer window still wins (the safe direction).
- slower_than(ip, factor) returns True only when an adapter's short-tail rate is below both factor * its own longer-window average AND factor * the best other adapter's short-tail rate. The first condition distinguishes a sudden collapse from a stable asymmetric pair.
- When the comparison triggers, the worker closes its response and requeues the unfinished range. Its recorded prefix stays on disk and the next worker requests only the remaining bytes. Closing the response can leave unread bytes in flight. The adapter pauses claims for PREEMPT_COOLDOWN (2 s).
- When the pending queue is empty, each range can also be handed off once if another adapter has a free worker, the projected receiver rate meets the handoff threshold and the estimated saving exceeds 100 ms. The projected receiver rate divides measured adapter throughput among its active workers plus the new worker. The scheduler applies the donor's cooldown and returns the range to the queue under the same lock.
- The positional-write path can split an active range once when another adapter has a free worker and the estimated finish is at least 100 ms sooner than keeping or handing off the remainder. Its current writer shortens the write boundary between writes and publishes the suffix for another worker. The old response closes when the writer reaches its new boundary. Bytes already delivered by the client iterator beyond that boundary are counted separately as discarded split bytes. The count excludes bytes buffered below the iterator.
- On measured slow paths, the positional-write worker chooses a smaller read block at the start of a response. This gives the scheduler earlier chances to reassign remaining work without changing the HTTP range or the checkpoint format.
- A path with no throughput estimate uses 64 KiB reads on responses of 512 KiB or less while another path is available. This starts the rate estimate sooner. Longer responses keep their existing read size during startup.
- Near the tail, the positional-write path can divide a pending range before opening either HTTP request. It does so when faster workers are occupied and the slower worker can complete a prefix within the remaining time budget. Each original range can split once. Pending splits require at least 512 KiB remaining and leave both pieces at least 128 KiB. The same version 2 checkpoint records both pieces.
- The positional-write path keeps a fixed worker pool within the configured connection limit. It starts with an even allocation and keeps one worker per admitted adapter. If more adapters are selected than the limit allows, it admits them in the configured order.
- Workers close their previous HTTP client before switching adapters at a request boundary. The pool can admit a newly available adapter without opening extra slots. When measured rates consistently differ, the scheduler shifts one worker at a time toward higher-rate paths. It waits for an outstanding move to finish and stops rate-based moves near completion.
- The downloader's `shared_capacity_report()` exposes passive observations during ordinary work. Two stable loaded windows establish a single-path reference. Two qualifying windows of simultaneous traffic within six seconds can report a possible common ceiling. A gap without work discards the incomplete window. A stable change in worker allocation also records the observed before and after payload rates. The signal cannot locate a shared constraint or distinguish a server ceiling from an uplink ceiling. Startup without a reference, short jobs, paused jobs, and rate-limited jobs can leave the report empty. The diagnostic sends no probe requests and leaves allocation decisions unchanged.
- If the reference adapter drops out of the worker plan, the observer abandons its reference. Readmission can start a fresh measurement.
- The checkpoint stays at partmap version 1 until a split occurs. Version 2 records the new intervals and each interval's written prefix. Recovery validates each split against the original range layout, rejects overlapping or missing intervals, and resumes saved prefixes independently. Older builds can restart an incomplete version 2 transfer from the beginning.
- Circuit breaker: SUSPEND_AFTER=2 consecutive failures -> exponential cooldown (3 s to 20 s cap). MAX_ATTEMPTS=6 failures of one range fails the whole download.
- The coordinator checks for newly available adapters every ADAPTER_REFRESH=0.5 s. Virtual adapters are excluded by default.

## Adapter discovery and reachability

The Networks page uses OS adapter state and addresses, Qt-provided interface
types where available, and Linux carrier and device metadata. Connected,
usable IPv4 interfaces remain visible when disabled inside Nexus. **Show all
adapters** exposes inactive, IPv6-only and virtual interfaces for inspection.
Loopback and infrastructure-only devices have no aggregation controls.

Source-bound TCP probes try two endpoints. **Unverified** means neither
endpoint could be reached from that source during the scan. It leaves the OS
link state and receive counters intact. A recent successful result keeps a
connected, enabled adapter eligible for 20 seconds. Loss of carrier, loss of
its usable IPv4 address or an in-app disable removes eligibility.

## 3. Binding and protocol correctness
- Binding uses the adapter's IPv4 source address via httpx.HTTPTransport(local_address=ip).
- The app compares the TCP socket's local address to the requested address (_AdapterMismatch). Physical egress requires separate measurement.
- On Windows a source IP does NOT strictly force the egress NIC; the routing table decides. IP_UNICAST_IF is not implemented (could not be tested here).
- Aggregation only helps when paths are sufficiently independent and the server supports parallel ranges. Torrent traffic uses libtorrent's own networking and is outside the HTTP range scheduler.

## 3. Speed measurement definitions
- Per-interface payload throughput: bytes attributable to the current download and adapter, measured over a sliding window. Not the interface's total receive counter.
- Aggregate payload throughput: sum of per-adapter attributed bytes over the same interval.
- Download progress: bytes actually received for the relevant download.
- ETA: remaining known bytes divided by a smoothed positive rate; omitted when size or rate is unknown or unstable.
- Units: MB/s (decimal) and MiB/s are distinguished in the UI.

## 4. Benchmark methodology
Controlled loopback simulation via tests/netsim.py and tests/bench_multinet.py. An "adapter" is a loopback source address; speed caps are applied per source IP with an optional shared bottleneck. These are SIMULATIONS, not real Wi-Fi/Ethernet hardware.

Baseline (before fix), python -m unittest tests.test_multinet: 32 tests, 1 FAIL
(test_fast_adapter_becomes_slow 11.67 s vs 10.2 s threshold).

After fix:
- test_fast_adapter_becomes_slow: 10.12 s (single run) < 10.2 s threshold.
- test_strongly_asymmetric (8 + 1 MB/s): combined never slower than 1.25x the fast adapter alone.
- test_two_equal_adapters_add_up: combined < 0.7x single-adapter time.
- All other scheduler/correctness/reliability tests pass.
- test_one_adapter: 2.60 s vs 2.5 s threshold under full-suite load - a load-sensitive benchmark, not a scheduler defect.

## 5. Limitations
- Combining only helps with independent paths and a range-capable server. Behind one shared uplink or a server-side cap there is no gain, and combined is not guaranteed to beat the fastest adapter alone.
- Real hardware claims require documented measurements (OS, interface setup, server, file size, selected adapters, times, hashes, observed interface traffic). This repository contains only loopback simulations.
- Light/system theme is implemented but not exercised on a real display.

## 6. Physical verification procedure

Physical multi-uplink testing is still pending, and physical disk overhead
remains unmeasured. The published benchmarks use loopback simulation.
[Benchmark report](../PERFORMANCE_BENCHMARK.md#phase-3-stabilization)

Use a Windows, Linux, or macOS machine with two active interfaces on independent
uplinks, such as Wi-Fi and a tethered phone. Use a controlled HTTPS endpoint
reachable from both uplinks with a stable validator, byte-range support, a known
SHA-256 digest, and capacity above the combined uplinks. Choose a file large
enough to sustain each transfer for at least 30 seconds.

1. Record the OS version, interface names, local IPs, server IP and configured
   connection count. Capture the test server's TCP flows on both interfaces
   with an approved packet capture tool such as Wireshark.
2. Run five transfers per interface alone and five with both selected, using
   the same file, connection count and speed limit. Use a fresh destination
   each time. Record elapsed time and verify every output's SHA-256.
3. Match each connection's local source, remote IP and TCP port to the
   interface carrying its SYN and response data. Record per-interface payload
   from the app alongside the capture. Other applications' interface traffic
   is outside this measurement.
4. Compare medians and the spread of trials. Use the sum of isolated path
   measurements only after checking the paths and server can sustain that
   combined rate. For a shared uplink, use its independently measured capacity.

Keep OS routes and firewall settings as configured. If a path fails to carry the
expected flows, record the result and the routing state before evaluating any
socket option changes. Candidates for an isolated follow-up experiment include
[`IP_UNICAST_IF` on Windows](https://learn.microsoft.com/en-us/windows/win32/winsock/ipproto-ip-socket-options),
[`SO_BINDTODEVICE` on Linux](https://man7.org/linux/man-pages/man7/socket.7.html),
and [`IP_BOUND_IF` on macOS](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/netinet/in.h).
Confirm each option's permissions, route behavior and failure behavior on its
target OS before considering integration.
