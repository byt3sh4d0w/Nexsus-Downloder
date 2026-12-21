# Performance Benchmark Report — Nexus Downloader v10.5

**Test Harness:** 5-trial `tests/bench_multinet.py` scenarios (simulated loopback adapters via `tests/netsim.py`, SHA-256 verified on every trial; **not** real physical WAN hardware).  
**Environment:** Python 3.13.17 (`.venv313`), Windows x86_64.

---

## Multi-Network Benchmark Results (5-Trial Median: Phase 1 Baseline vs Cycle 6 Optimized)

| Scenario | Ideal | Phase 1 Baseline (Median) | Cycle 6 Merge-Mode (Median) | Phase 15 Current Config (5-Trial Median) |
|---|---:|---:|---:|---:|
| `equal 4+4, 24 MB` | 8.00 MB/s (`3.00s`) | `3.72s` (`6.46 MB/s`, `80.7%`) | `3.69s` (`6.50 MB/s`, `81.2%`) | **`3.20s` (`7.50 MB/s`, `93.8%`, `cov=0.4%`, `cpu=3.36s`)** |
| `8+1, 24 MB` | 9.00 MB/s (`2.67s`) | `3.71s` (`6.47 MB/s`, `71.9%`) | `3.81s` (`6.30 MB/s`, `70.0%`) | **`3.26s` (`7.36 MB/s`, `81.8%`, `cov=5.4%`, `cpu=3.34s`)** |
| `40+5, 256 MB` | 45.00 MB/s (`5.69s`) | `7.58s` (`33.76 MB/s`, `75.0%`) | `6.88s` (`37.20 MB/s`, `82.7%`) | **`6.47s` (`39.56 MB/s`, `87.9%`, `cov=1.1%`, `cpu=19.75s`)** |
| `8+4+2, 28 MB` | 14.00 MB/s (`2.00s`) | `2.97s` (`9.42 MB/s`, `67.3%`) | `2.88s` (`9.72 MB/s`, `69.4%`) | **`2.17s` (`12.91 MB/s`, `92.2%`, `cov=1.1%`, `cpu=3.84s`)** |
| `6 adapters 6/5/4/3/2/1, 30 MB` | 21.00 MB/s (`1.43s`) | `2.91s` (`10.30 MB/s`, `49.0%`) | `2.29s` (`13.10 MB/s`, `62.4%`) | **`1.69s` (`17.77 MB/s`, `84.6%`, `cov=2.6%`, `cpu=3.61s`)** |
| `shared uplink: 2x8 @ 4 MB/s, 12 MB` | 4.00 MB/s (`3.00s`) | `3.40s` (`3.53 MB/s`, `88.4%`) | `3.40s` (`3.53 MB/s`, `88.2%`) | **`3.11s` (`3.86 MB/s`, `96.5%`, `cov=0.3%`, `cpu=2.09s`)** |

*250ms fixed-interval transfer stability (raw `info.done` deltas, not GUI-smoothed): `40+5, 256 MB` `mean=44.78 MB/s`, `std=1.18 MB/s`, `CoV=2.6%` (`n=21`); `8+4+2, 28 MB` `mean=13.67 MB/s`, `std=0.79 MB/s`, `CoV=5.7%` (`n=6`).*

All historical trials passed SHA-256. The `disk_w` label used in this earlier sample denotes cumulative process write I/O. See the accounting note below.

---

## Key Bottleneck Findings & Optimization Decisions

- **Tail-End Idle & Early-Observation Window (`core/scheduler.py`):**
  - Tightening `FLOOR` (`0.75s` -> `0.15s`), `SLACK` (`1.5x` -> `1.2x`), and `MIN_OBS` (`1.0s` -> `0.5s`) prevented slow adapters from claiming new chunks right at the end of a transfer while identifying adapter speeds twice as fast on short multi-adapter transfers (`6 adapters` +13.4 pp, `40+5` +7.7 pp).
  - Increasing `CHUNKS_PER_CONNECTION` from `8` to `16` was tested and **reverted** because doubling `.part` file count on Windows increased per-file handle/AV-scan overhead (`40+5` regressed to `7.74s`, `cpu=24.27s`).
- **Disk I/O & Merge (`core/downloader.py`):**
  - `Downloader` now uses `256 KiB` unthrottled streaming buffers (`64 KiB` when rate-limited), single-`stat` `_part_size()` lookups, and a reusable `4 MiB` `bytearray`/`memoryview` with `readinto()` and `4 MiB` output buffering in `_merge_parts()`.
  - In the historical merge-mode measurement, the `40+5 (256 MB)` transfer phase took about `6.0s`, followed by about `0.9s` for the `.parts` to `.merge` copy and publication. Current downloads use positional writes by default and retain the merge path for legacy partial downloads.

---

## Startup & Rate-Limiter Measurements

- **Isolated `MainWindow` startup/shutdown (`QT_QPA_PLATFORM=offscreen`):**
  - Module imports (`PySide6` + `libtorrent`): `1.294s`
  - Window init + show: `0.130s`
  - Close + event flush: `0.036s`
  - **Total:** `1.460s`
- **Rate Limiter (`tests.test_ratelimit`, 8 MB payload over 4.0s):**
  - `100 KB/s x1 conn`: `96 KB/s`
  - `100 KB/s x8 conn`: `96 KB/s`
  - `500 KB/s x1 conn`: `496 KB/s`
  - `500 KB/s x8 conn`: `496 KB/s`

## December 11, 2026 CI verification

The three-trial medians below come from `python tests/bench_multinet.py 3` on Windows x64 with Python 3.13.17 and the v10.5 zero-merge scheduler. All 54 loopback transfers passed SHA-256 verification. The harness used 8 connections for five scenarios and 12 for the six-adapter scenario, with the same count across all three modes within each scenario.

| Simulated scenario | Fastest alone | Slowest alone | Combined |
|---|---:|---:|---:|
| 4 + 4 MB/s | 3.9 MB/s | 3.9 MB/s | 7.5 MB/s |
| 8 + 1 MB/s | 7.7 MB/s | 1.0 MB/s | 7.1 MB/s |
| 40 + 5 MB/s | 34.2 MB/s | 4.9 MB/s | 40.0 MB/s |
| 8 + 4 + 2 MB/s | 7.6 MB/s | 2.0 MB/s | 12.8 MB/s |
| 6 + 5 + 4 + 3 + 2 + 1 MB/s | 5.8 MB/s | 1.0 MB/s | 17.7 MB/s |
| Two 8 MB/s adapters sharing a 4 MB/s uplink | 3.9 MB/s | 3.6 MB/s | 3.6 MB/s |

The fast adapter alone led in the 8 + 1 case. The shared-uplink case stayed within the simulated 4 MB/s cap. The CI patches preserve the scheduler and its throughput assertions. These measurements describe loopback behavior on this machine.

## Post-handover 5-trial loopback benchmark (`613865f`)

Measured on Windows x64 (`Python 3.13.17`, `.venv313`) across 5 trials per scenario (`30/30` transfers passed SHA-256 verification). *Note: simulated loopback adapter throttling only, not physical multi-NIC hardware.*

| Simulated scenario | Payload | Median time | Median throughput | Utilization | CoV | CPU time | Peak RSS | Process write I/O (5 trials) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Equal adapters (`4 + 4 MB/s`) | 24 MB | 3.22 s | 7.46 MB/s | 93.2% | 0.7% | 4.64 s | 63 MB | 240 MB |
| Unequal adapters (`8 + 1 MB/s`) | 24 MB | 3.27 s | 7.34 MB/s | 81.6% | 6.8% | 3.98 s | 87 MB | 240 MB |
| Large file (`40 + 5 MB/s`) | 256 MB | 6.63 s | 38.59 MB/s | 85.8% | 2.1% | 23.28 s | 343 MB | 2560 MB |
| Three adapters (`8 + 4 + 2 MB/s`) | 28 MB | 2.16 s | 12.96 MB/s | 92.5% | 0.1% | 3.09 s | 349 MB | 280 MB |
| Six adapters (`6/5/4/3/2/1 MB/s`) | 30 MB | 1.75 s | 17.15 MB/s | 81.7% | 3.8% | 3.86 s | 379 MB | 300 MB |
| Shared uplink (`2x8 @ 4 MB/s`) | 12 MB | 3.10 s | 3.87 MB/s | 96.6% | 0.5% | 1.86 s | 390 MB | 120 MB |

The process write I/O column records the cumulative change in `psutil.Process().io_counters().write_bytes` over five trials. Windows process counters can include file, network and device I/O. In separate Windows Python 3.12 probes, 1 MiB loopback writes through TCP `sendall()` and an HTTP server's `wfile.write()` each moved the counter by zero bytes. A flushed 1 MiB file write moved it by 1,048,576 bytes. The benchmark totals alone cannot establish a socket/file split or physical disk writes. [Windows I/O counters](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-io_counters) · [Windows process I/O definitions](https://learn.microsoft.com/en-us/previous-versions/aa394323(v=vs.85))

![Five-trial median utilization in the six simulated scenarios](docs/assets/benchmark-utilization.png)

---

## Architecture & Rust Evaluation

- **Zero-Merge Engine Active (with Legacy Fallback):** `Downloader._multi()` delegates by default to `_multi_zeromerge()` (single `.part` positional writes + `.partmap` + atomic `os.replace()`), eliminating the `2x` `.parts/` -> `.merge` file copy. Legacy `.parts/` + `.merge` is retained only as a compatibility fallback via `_use_legacy_merge()` when resuming pre-existing `.parts/` directories.
- **Rust Evaluation:** Profiling confirms throughput is bounded by network/TLS I/O (`httpx`/`ssl`) and disk writes rather than Python CPU loops; selective Rust integration (`PyO3`/`maturin`) is **not** justified at this stage.

## Phase 3 Linux loopback baseline and pending-range correction

Arch Linux, CPython 3.13.18. Five combined trials per scenario on stable commit
`7bfc2ee` and five after the remaining-byte correction. The runs use the same
payload sizes, simulated caps and connection settings as `tests/bench_multinet.py`
(8 workers requested, 12 for six adapters). Each trial uses a fresh process and
checks SHA-256 in the downloader and again after publication. All 60 transfers
passed. Equal and three-adapter paths already approached 96% in the Linux
baseline. The correction allows small requeued ranges to be picked up sooner.
The healthy-path results show no clear throughput gain.

| Scenario | Time, s | MB/s | Utilization | Elapsed time CoV |
|---|---:|---:|---:|---:|
| 4 + 4 MB/s | 3.13 → 3.12 | 7.68 → 7.70 | 96.0 → 96.3 | 1.7% → 1.5% |
| 8 + 1 MB/s | 3.19 → 3.19 | 7.52 → 7.51 | 83.5 → 83.5 | 0.1% → 5.7% |
| 40 + 5 MB/s, 256 MB | 6.10 → 6.10 | 41.95 → 41.96 | 93.2 → 93.2 | 0.4% → 0.1% |
| 8 + 4 + 2 MB/s | 2.10 → 2.10 | 13.35 → 13.36 | 95.4 → 95.4 | 0.2% → 1.0% |
| 6 + 5 + 4 + 3 + 2 + 1 MB/s | 1.65 → 1.64 | 18.19 → 18.31 | 86.6 → 87.2 | 5.9% → 6.4% |
| Shared 4 MB/s uplink | 3.08 → 3.08 | 3.89 → 3.90 | 97.4 → 97.5 | 0.3% → 0.1% |

All comparisons read baseline → candidate. Utilization uses the 4 MB/s shared
cap for the shared-uplink scenario. Other scenarios use the sum of the independent
simulated caps.

| Scenario | CPU seconds | Peak RSS, MiB | Write call time, ms | HTTP requests | Excess server payload, bytes |
|---|---:|---:|---:|---:|---:|
| 4 + 4 MB/s | 0.48 → 0.48 | 74.4 → 74.4 | 19.6 → 19.3 | 63 → 63 | 0 → 0 |
| 8 + 1 MB/s | 0.43 → 0.41 | 74.4 → 74.4 | 19.7 → 19.1 | 63 → 63 | 0 → 0 |
| 40 + 5 MB/s, 256 MB | 2.97 → 2.82 | 531.6 → 531.7 | 235.0 → 216.1 | 97 → 97 | 0 → 0 |
| 8 + 4 + 2 MB/s | 0.58 → 0.54 | 82.3 → 82.3 | 28.8 → 27.0 | 73 → 73 | 0 → 0 |
| 6 + 5 + 4 + 3 + 2 + 1 MB/s | 0.48 → 0.56 | 86.3 → 86.2 | 25.7 → 39.9 | 78 → 78 | 0 → 0 |
| Shared 4 MB/s uplink | 0.30 → 0.31 | 51.6 → 51.8 | 11.2 → 11.1 | 33 → 33 | 32768 → 32768 |

CPU and peak RSS include the local HTTP simulator. Write call time sums wall
time inside positional writes across concurrent workers. It does not measure
physical disk I/O. Excess server payload is the simulator's sent-byte total
above the file size, including bytes buffered in the sender when a response
is interrupted. It cannot establish exact client-side duplicate bytes.

### Bounded tail handoff

The same five-trial protocol was repeated with one optional handoff per range
when the pending queue is empty and an idle adapter is predicted to finish
sooner. All 30 candidate transfers passed SHA-256. The 8 + 1 MB/s median
increased from 7.51 to 7.67 MB/s, still below the 8 MB/s fast-path cap. The
other medians showed no material change at this sample size.

| Scenario | Time, s | MB/s | Utilization | Time CoV | CPU seconds | Peak RSS, MiB | Write call time, ms | HTTP requests | Max excess server payload, bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 + 4 MB/s | 3.12 | 7.69 | 96.2% | 1.6% | 0.46 | 74.4 | 18.9 | 63 | 0 |
| 8 + 1 MB/s | 3.13 | 7.67 | 85.2% | 0.4% | 0.44 | 74.4 | 19.9 | 64 | 32768 |
| 40 + 5 MB/s, 256 MB | 6.10 | 41.97 | 93.3% | 0.1% | 2.94 | 531.7 | 223.1 | 97 | 0 |
| 8 + 4 + 2 MB/s | 2.10 | 13.32 | 95.1% | 0.1% | 0.53 | 82.3 | 26.9 | 73 | 0 |
| 6 + 5 + 4 + 3 + 2 + 1 MB/s | 1.64 | 18.31 | 87.2% | 6.0% | 0.57 | 86.2 | 37.1 | 78 | 32768 |
| Shared 4 MB/s uplink | 3.06 | 3.92 | 98.0% | 0.5% | 0.32 | 51.6 | 11.7 | 32 | 65536 |

### Concurrent split and checkpoint recovery

Arch Linux, Python 3.13.18, same payloads, rates, worker settings and five-trial
SHA-256 protocol as above. The split policy estimates the finish time for keeping,
handing off and splitting the outstanding bytes. An earlier split policy reduced
the median 8 + 1 MB/s throughput to 7.51 MB/s. The revised policy preserves the
whole-range handoff when it is estimated to finish sooner.

| Scenario | Median MB/s | Median utilization | Time CoV | CPU seconds | Peak RSS, MiB | Write wall / thread CPU, ms | HTTP requests |
|---|---:|---:|---:|---:|---:|---:|---:|
| 4 + 4 MB/s | 7.70 | 96.2% | 0.2% | 0.45 | 74.4 | 17.7 / 17.1 | 63 |
| 8 + 1 MB/s | 7.66 | 85.1% | 0.3% | 0.41 | 74.5 | 19.7 / 19.0 | 64 |
| 40 + 5 MB/s, 256 MB | 41.98 | 93.3% | 0.1% | 2.98 | 531.7 | 237.4 / 187.3 | 97 |
| 8 + 4 + 2 MB/s | 13.37 | 95.5% | 0.4% | 0.51 | 82.3 | 27.6 / 24.0 | 73 |
| 6 + 5 + 4 + 3 + 2 + 1 MB/s | 18.34 | 87.3% | 0.2% | 0.48 | 86.3 | 29.4 / 22.7 | 78 |
| Shared 4 MB/s uplink | 3.90 | 97.4% | 0.1% | 0.28 | 51.6 | 10.7 / 10.1 | 33 |

All 30 transfers passed SHA-256. The normal trials recorded zero bytes discarded
from the client iterator at a split boundary. A forced concurrent split delivered
128 KiB beyond the donor's new write boundary, which the downloader counted and
discarded. These counts exclude socket buffers and TCP retransmissions.

The six-adapter trial still made 153 positional writes. A separate five-trial
control with splitting disabled measured 35.0 ms median write wall time and
23.4 ms thread CPU time. The final candidate measured 29.4 ms and 22.7 ms.
The wall-time change from earlier runs did not coincide with an increase in
write calls. Process timing and the Linux temporary filesystem cannot identify
a physical disk regression.

A separate five-trial scheduler trace measured time with zero active ranges
from adapter registration to download completion. In the 8 + 1 MB/s case,
the fast adapter spent a median 0.50 s idle and the slow adapter 0.07 s.
In the six-adapter case, the median idle times in descending cap order were
0.20, 0.22, 0.26, 0.16, 0.25, and 0.09 s. The totals include time at the tail
after an adapter has finished its contribution.

### Spare-worker handoffs and bounded read blocks

On Arch Linux with Python 3.13.18, five traced 8 + 1 MB/s runs showed an empty
queue as the fast adapter went idle. Three slow requests still held about
128 KiB each. Their next 256 KiB read could complete the whole request, leaving
no intervening scheduler decision. Reducing measured slow paths' read blocks
alone changed the median from 7.66 to 7.67 MB/s. Allowing handoffs to spare
workers on an adapter already transferring bytes reduced median fast-path idle
time from 0.501 to 0.404 s in the traced runs.

The table shows a separate five-trial comparison for each of the unchanged
loopback scenarios. All 30 candidate outputs passed SHA-256. The utilization
denominator for the shared scenario is the actual simulated 4 MB/s cap.

| Scenario | MB/s, before → after | Utilization, before → after | Candidate elapsed time CoV | CPU seconds, before → after | Peak RSS MiB, before → after | Write wall ms, before → after |
|---|---:|---:|---:|---:|---:|---:|
| 4 + 4 MB/s | 7.70 → 7.69 | 96.2 → 96.2% | 0.1% | 0.451 → 0.436 | 74.4 → 74.5 | 17.7 → 20.0 |
| 8 + 1 MB/s | 7.66 → 7.85 | 85.1 → 87.2% | 0.2% | 0.406 → 0.443 | 74.5 → 74.5 | 19.7 → 21.9 |
| 40 + 5 MB/s, 256 MB | 41.98 → 42.03 | 93.3 → 93.4% | 0.3% | 2.978 → 2.534 | 531.7 → 531.8 | 237.4 → 191.4 |
| 8 + 4 + 2 MB/s | 13.37 → 13.37 | 95.5 → 95.5% | 0.2% | 0.513 → 0.566 | 82.3 → 82.4 | 27.6 → 32.3 |
| 6 + 5 + 4 + 3 + 2 + 1 MB/s | 18.34 → 18.28 | 87.3 → 87.0% | 0.3% | 0.476 → 0.586 | 86.3 → 86.3 | 29.4 → 38.9 |
| Shared 4 MB/s uplink | 3.90 → 3.90 | 97.4 → 97.4% | 0.4% | 0.276 → 0.307 | 51.6 → 51.8 | 10.7 → 12.0 |

The six-path case had 153 → 155 median writes, with higher process CPU and
write-call wall time in this run. The measurements include the loopback server
and temporary filesystem. No candidate trial reported bytes discarded at a
split boundary. The count excludes socket buffers, retransmissions and other
bytes below the HTTP client iterator.

### Bounded connection allocation

Arch Linux, Python 3.13.18. Five interleaved control and candidate transfers per
scenario, using identical payload sizes, simulated caps and requested worker
limits. All 60 outputs passed SHA-256. The control used the HTTP engine and
scheduler from `1fd278b`. All candidate runs stayed within the configured
worker budget. The old behavior allocated 12 workers to an eight-connection job
after a second adapter appeared.

| Scenario | Median MB/s, control → candidate | Median utilization | Candidate elapsed time CoV | CPU seconds, control → candidate | Write wall ms, control → candidate |
|---|---:|---:|---:|---:|---:|
| 4 + 4 MB/s | 7.68 → 7.69 | 96.0 → 96.1% | 1.4% | 0.532 → 0.526 | 22.8 → 21.9 |
| 8 + 1 MB/s | 7.86 → 7.86 | 87.3 → 87.3% | 0.9% | 0.482 → 0.490 | 23.4 → 25.6 |
| 40 + 5 MB/s, 256 MB | 42.03 → 42.24 | 93.4 → 93.9% | 0.9% | 2.893 → 3.034 | 233.2 → 234.9 |
| 8 + 4 + 2 MB/s | 13.30 → 13.36 | 95.0 → 95.4% | 0.4% | 0.476 → 0.521 | 23.5 → 26.6 |
| Six independent paths | 18.31 → 18.27 | 87.2 → 87.0% | 0.4% | 0.549 → 0.565 | 33.3 → 34.6 |
| Shared 4 MB/s uplink | 3.89 → 3.90 | 97.3 → 97.5% | 0.6% | 0.300 → 0.295 | 11.0 → 11.4 |

The large asymmetric run shifted from four workers per adapter to seven on
the fast adapter and one on the slow adapter. The shorter 8 + 1 and six-adapter
runs retained their starting assignments. The three-path case used eight
workers (3 + 3 + 2), down from the control's nine despite the same requested
limit. The main benefit here is enforcing the limit and reusing existing slots
as adapters appear. Throughput differences were small. Candidate trials reported
zero client-iterator bytes discarded at split boundaries, a count that excludes
lower-level buffering. The control's source preloading adds RSS overhead, so
its peak RSS cannot establish a memory improvement.

### Pre-request range sizing and sustained phase measurements

Arch Linux and Python 3.13.18. The original six configurations were unchanged.
Three interleaved trials per scenario and build compared the candidate against
`9455f90`. All 36 transfers passed SHA-256. An earlier sizing rule that also
split 384 KiB pending ranges lowered the six-path median from 18.08 to 17.77 MB/s
and added a request. The retained policy excludes pending ranges below 512 KiB.

| Scenario | MB/s, control → candidate | Utilization, control → candidate | Time CoV, candidate | Requests, control → candidate | CPU s, control → candidate | Write wall ms, control → candidate |
|---|---:|---:|---:|---:|---:|---:|
| 8 + 1 MB/s | 7.86 → 7.86 | 87.3 → 87.3% | 1.1% | 66 → 66 | 0.388 → 0.335 | 16.7 → 15.0 |
| Six paths | 17.79 → 18.30 | 84.7 → 87.1% | 1.9% | 78 → 78 | 0.492 → 0.535 | 28.3 → 31.6 |
| 40 + 5 MB/s, 256 MB | 42.16 → 42.30 | 93.7 → 94.0% | 0.7% | 98 → 98 | 3.037 → 3.015 | 246.4 → 237.7 |
| 8 + 4 + 2 MB/s | 13.38 → 13.33 | 95.6 → 95.2% | 0.2% | 73 → 73 | 0.601 → 0.561 | 30.6 → 28.6 |
| 4 + 4 MB/s | 7.69 → 7.69 | 96.1 → 96.1% | 1.7% | 63 → 63 | 0.489 → 0.526 | 21.0 → 22.2 |
| Shared 4 MB/s uplink | 3.90 → 3.90 | 97.4 → 97.6% | 0.2% | 33 → 33 | 0.237 → 0.233 | 8.5 → 8.2 |

The 256 MB comparison recorded 556,464
client-iterator bytes discarded in the three control trials and
0 in the three candidate
trials. This count excludes socket buffers and retransmissions. The control
loader preloads code, so its peak RSS values cannot establish a memory advantage.

Separate sustained tests used 96 MB for 8 + 1, 126 MB for six paths, and 384 MB
for 40 + 5. Each build ran two trials per scenario with the original speed caps
and connection settings. All 12 completed with matching SHA-256. Middle throughput
uses sampled progress between approximately 20% and 80% of the payload.

| Sustained case | End-to-end MB/s, control → candidate | Middle MB/s, control → candidate | First write, candidate ms | Last write to publication, candidate ms | Candidate TCP accepts / requests | Candidate cold / reused GET headers, ms |
|---|---:|---:|---:|---:|---:|---:|
| 8 + 1 MB/s | 8.80 → 8.84 | 8.95 → 8.94 | 114 | 125 | 12 / 98.5 | 3.63 / 1.57 |
| Six paths | 19.47 → 19.91 | 21.06 → 21.00 | 83 | 137 | 15 / 146.5 | 5.24 / 1.77 |
| 40 + 5 MB/s | 42.72 → 42.95 | 44.89 → 44.92 | 27 | 276 | 12 / 98.0 | 3.42 / 2.04 |

The 40 + 5 MB/s case spent about 0.28 s after the last write, including final
hash verification and publication. The 8 + 1 and six-path jobs reached their
simulated caps through the middle of the transfer. The gap in shorter cases
comes primarily from the startup and tail phases under this simulator. These
loopback timings do not measure TLS handshakes, physical interfaces, or disk
latency on a different filesystem. The sustained six-path candidate discarded
256,751 split bytes in one of the two trials, so the reduction in the shorter
large-file case does not eliminate client discard in general.

| Sustained case | CPU s, control → candidate | Peak RSS MiB, control → candidate | Candidate idle worker-seconds | Candidate active worker fraction | Candidate last 10% incl. publication, s | Candidate median GET lifetime, ms |
|---|---:|---:|---:|---:|---:|---:|
| 96 MB, 8 + 1 | 1.72 → 1.41 | 216.5 → 216.6 | 2.18 | 97.5% | 1.13 | 622 |
| 126 MB, six paths | 2.14 → 1.75 | 275.7 → 275.8 | 3.49 | 95.3% | 0.81 | 440 |
| 384 MB, 40 + 5 | 4.60 → 4.29 | 784.3 → 784.3 | 2.54 | 96.4% | 1.11 | 505 |

Idle capacity and the final 10% are approximate because progress and worker
counts were sampled every 100 ms. CPU and RSS include the simulator.

The production diagnostic was also exercised with a second path joining during
72, 80, and 88 MB transfers. All six outputs passed SHA-256. It reported a
possible shared ceiling in two of three shared-cap runs at 3.99 and 4.02 MB/s.
One shared run remained inconclusive. None of the three independent runs
reported a shared ceiling. The 72 MB independent run measured a 3.90 MB/s
increase after the second path joined. The detector leaves allocation unchanged
when the available samples provide insufficient evidence.

### Earlier throughput samples on short responses

A separate three-trial lab experiment compared the default timing with a 50 ms
handoff threshold and with 64 KiB reads before a path had a throughput estimate.
The lower threshold did not improve either short case. Earlier sampling raised
the 8 + 1 median from 7.86 to 8.59 MB/s and the six-path median from 18.35 to
18.92 MB/s. All 18 lab transfers passed SHA-256. The retained policy uses those
startup reads only when another path is available and the response is at most
512 KiB.

Three interleaved control and candidate runs per unchanged scenario compared the
retained code with `670190e`. All 36 outputs passed SHA-256.

| Scenario | MB/s, control → candidate | Utilization, control → candidate | Writes, control → candidate | CPU s, control → candidate | Write wall ms, control → candidate |
|---|---:|---:|---:|---:|---:|
| 8 + 1 MB/s | 7.85 → 8.57 | 87.2 → 95.2% | 137 → 199 | 0.437 → 0.482 | 21.1 → 27.5 |
| Six paths | 18.32 → 19.18 | 87.2 → 91.3% | 159 → 297 | 0.559 → 0.607 | 33.5 → 46.5 |
| 4 + 4 MB/s | 7.69 → 7.70 | 96.1 → 96.2% | 123 → 187 | 0.531 → 0.539 | 23.6 → 27.3 |
| 8 + 4 + 2 MB/s | 13.33 → 13.36 | 95.2 → 95.4% | 161 → 268 | 0.546 → 0.571 | 32.1 → 38.8 |
| 40 + 5 MB/s, 256 MB | 42.47 → 42.50 | 94.4 → 94.4% | 1106 → 1095 | 3.037 → 3.078 | 231.7 → 242.2 |
| Shared 4 MB/s uplink | 3.91 → 3.90 | 97.8 → 97.4% | 61 → 93 | 0.304 → 0.312 | 12.3 → 13.6 |

Mean utilization across the six scenario medians was 92.99% → 95.00%.
The additional writes trade modest measured write-call time for earlier
rate estimates. Write timings on temporary storage cannot establish the cost
on a slower physical device.

### Phase 3 stabilization

The best matched optimization milestone was 95.00% mean simulated
utilization across six scenario medians. The final stabilization repeat
averaged 94.72% over the same configurations. Separate sustained profiles
reached about 99–100% of the simulated caps through the middle of the
payload. All 82 stabilization transfers passed SHA-256 across the trials
below, including the six diagnostic transfers. These results cover loopback.
Physical multi-uplink throughput and physical disk overhead remain
unmeasured. Actual utilization depends on network conditions, server
limits, operating-system routing and file size.

The v10.6.0 release records these Phase 3 measurements. Both source archives
matched the 119 tracked files at `0f6b88d`.
[Publication verification](FINAL_VERIFICATION_REPORT.md#v1060-publication-verification)

Three paired trials per workload compared 64 KiB with 128 KiB startup reads
under the same short-response gate. All 12 files passed SHA-256.

| Scenario | MB/s, 64 → 128 KiB | Writes, 64 → 128 KiB | Write-call wall ms, 64 → 128 KiB |
|---|---:|---:|---:|
| 8 + 1 MB/s | 8.51 → 8.57 | 199 → 152 | 28.3 → 24.5 |
| Six paths | 18.48 → 17.77 | 301 → 205 | 37.3 → 42.3 |

The six-path slowdown and higher total write-call time outweighed the lower
call count. The 64 KiB policy remains in place. Earlier sustained six-path
profiling measured 83 ms to first write, 137 ms in finalization and integrity
checks, and approximately 0.81 s for the last 10% including publication.
Steady-state throughput approached the 21 MB/s simulated cap. Each write-call
measurement sums elapsed time across workers. It includes concurrent waiting
and operating-system overhead and cannot isolate physical-device latency.

An 18-transfer repeat across the six original configurations averaged 94.72%
across scenario medians. Six paths reached 18.89 MB/s (89.93%) and the unequal
pair reached 8.56 MB/s (95.06%). All outputs passed SHA-256 and the three
256 MB transfers again discarded zero payload bytes at the client iterator.
That counter excludes data buffered below the HTTP iterator. The 95.00%
matched milestone and 94.72% repeat show the run-to-run variation on loopback.

The final comparison interleaved three trials per scenario with the old
observer and three with the fixed observer, holding the scheduler and HTTP
engine constant. All 36 outputs passed SHA-256. Mean utilization was 95.05%
with the old observer and 92.49% with the fixed observer in this sample.
The short six-path case accounted for the whole net gap. Its medians were
19.22 and 15.91 MB/s. Five additional interleaved pairs measured 18.93 and
19.18 MB/s, respectively, and all ten outputs passed SHA-256. The fix's new
condition needs a solo reference. The six-path benchmark starts all paths
together, and the observer has no influence on worker allocation. The
throughput drop did not reproduce. In the first six-path sample, median
process CPU was 0.583 → 0.698 s, peak RSS was 86.74 → 86.35 MiB, and
write-call wall time was 50.6 → 61.8 ms. The slower runs made one or two
additional requests. In the recheck, median CPU was 0.592 → 0.604 s, peak
RSS was 86.76 → 86.33 MiB, and write-call wall time was 41.9 → 44.8 ms.
These observations cannot isolate the simulator, Python thread scheduling,
or storage as the cause.

The diagnostic was observed during six separate capped loopback transfers.
Each output passed its expected SHA-256 check. Sustained cases used 72 MB and
the short case used 5 MB.

| Configured path condition | Passive result |
|---|---|
| Independent 4 + 4 MB/s | Throughput gain of 3.91 MB/s after the second path joined |
| 4 MB/s shared uplink | Possible ceiling, approximately 4 MB/s |
| 1.9-second temporary cap | Throughput gain of 3.99 MB/s after recovery |
| Asymmetric 5 + 1 MB/s | Inconclusive |
| Second adapter disconnects | Inconclusive, download completed |
| Both paths active from startup, short transfer | Inconclusive |

The sustained shared case produced one detection and zero inconclusive
results. Among the five other cases there were zero shared-ceiling false
positives, two gains and three inconclusive results. The earlier shared trials
above still include one inconclusive shared case. These counts describe the
sample only. The detector stays advisory and adds no probe requests. See
[physical verification instructions](docs/MULTI_NETWORK_DESIGN.md#6-physical-verification-procedure)
for adapter and storage measurements outside the simulator.

The README dashboard uses [the verified figures](docs/performance-data.json).

## v10.7.0 packaging measurements

These Arch Linux Wayland samples use Python 3.12.16, PySide6 6.12.1, and the same isolated GUI and 1 MiB loopback HTTP fixture. The source launch uses the v10.7.0 candidate. The v10.6.1 release contained 1,922,692 bytes of tracked application source and icons, excluding Python and dependencies. The packaging work did not change the measured Phase 3 transfer scenarios above.

| Launch | Python entry to visible window | RSS after a one-second startup idle sample | CPU during that sample | CPU for the HTTP fixture |
| --- | ---: | ---: | ---: | ---: |
| Source, median of three | 0.365 s | 135.43 MiB | 2.90% of one core | 0.01 s |
| AppImage, single sample | 0.301 s | 132.68 MiB | 9.84% of one core | 0.03 s |

The startup timer excludes AppImage extraction and executable bootstrapping. The first source sample took 0.580 s and OS caches were not reset. The single packaged sample and the small fixture cannot establish a steady-state performance change, production transfer overhead or cold-start timing. Physical multi-uplink throughput remains unverified.

### v10.7.0 Linux packaging optimization

The control was the verified Ubuntu-built x86_64 draft AppImage. The experiment
repackaged the same payload with zstd level 19 and 256 KiB blocks and stripped
nonessential symbols from CPython and libtorrent. The dynamic symbol listings
matched before and after. Windows and macOS package options were held constant.

| Metric | Draft control | Repackaged prototype |
| --- | ---: | ---: |
| AppImage bytes | 71,268,856 | 67,402,232 |
| Median extraction, three alternating runs | 0.516 s | 0.516 s |
| Median Python entry to visible Wayland window | 0.528 s | 0.527 s |
| Median one-second startup idle RSS | 128.47 MiB | 127.78 MiB |
| Median one-second startup CPU, one core | 6.31% | 6.31% |

The original 11-second first launch did not recur in the extraction measurements.
These runs did not flush the OS cache and do not establish cold-start latency.
A level-3, 128 KiB trial extracted in 0.466 s median but grew to 81,930,744 bytes.
The small RSS difference is insufficient to claim a sustained memory gain.

#### v10.7.0 CI candidate packages (`0b212a8`)

The packaged GitHub Actions run [49691069989](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49691069989)
built the candidate packages from `0b212a8`. All six package SHA-256 manifests passed,
and every packaged smoke report passed `https_loopback` and `torrent_loopback` checks.
Changes are computed against the draft release assets pinned to `028b6a3`.

| Package | Draft bytes | Candidate bytes | Change |
| --- | ---: | ---: | ---: |
| Windows x64 Setup | 34,699,413 | 34,712,553 | +0.04% |
| Windows x64 Portable ZIP | 47,471,450 | 47,472,447 | +0.00% |
| Linux x86_64 AppImage | 71,268,856 | 67,406,328 | -5.42% |
| Arch x86_64 package | 73,734,881 | 72,300,285 | -1.95% |
| macOS x86_64 DMG | 48,936,023 | 49,018,363 | +0.17% |
| macOS arm64 DMG | 46,606,468 | 46,608,550 | +0.00% |

The CI packaged smoke runs are single point samples. Startup is Python entry to visible
window, RSS is measured after the one-second idle sample, and CPU is one-core percentage
during that sample. Each smoke also performs the same 1 MiB loopback HTTP fixture and a
local torrent transfer. They are not cold-start or steady-state measurements and runner
load varies.

| Packaged smoke | Draft startup / RSS / idle CPU | Candidate startup / RSS / idle CPU | Candidate HTTP fixture |
| --- | --- | --- | ---: |
| Linux AppImage (xcb) | 0.450 s / 120.57 MiB / 1.90% | 0.683 s / 120.49 MiB / 1.90% | 0.510 s |
| Arch package (offscreen) | 0.307 s / 116.54 MiB / 1.96% | 0.400 s / 115.91 MiB / 0.95% | 0.507 s |
| Windows installed | 0.956 s / 116.23 MiB / 6.35% | 0.913 s / 116.04 MiB / 6.22% | 0.531 s |
| Windows portable | 4.367 s / 145.10 MiB / 7.89% | 3.746 s / 145.58 MiB / 6.18% | 0.537 s |
| macOS arm64 | 3.237 s / 166.58 MiB / 14.98% | 3.201 s / 166.80 MiB / 16.18% | 0.574 s |
| macOS x86_64 | 4.842 s / 137.36 MiB / 37.39% | 4.051 s / 134.96 MiB / 23.41% | 0.587 s |

The candidate Linux AppImage passed glibc 2.35 compatibility inspection. Logs for the run
record 303 tests plus 9 responsive-layout tests passing against the hash-locked packaging
environment. Notice generation and native provenance improved in the follow-up packaging
commit, and the measured `43db1d1` rebuild pinned Windows OpenSSL and shipped the source
offer; its sizes are recorded separately below.

#### v10.7.0 measured candidate packages (`43db1d1`)

The packaged GitHub Actions run [50065328338](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50065328338)
built the measured candidate packages from `43db1d1`, a rebuild of the `8af8b8b` candidate with
Windows OpenSSL pinned to the PBS CPython DLLs, a shipped source offer, and annotated macOS
SBOM labels. All four platform jobs passed, all six packages across the four per-platform
SHA-256 manifests verified, and every packaged
smoke report passed `https_loopback` and `torrent_loopback` checks. Changes below are computed
against the same draft release assets pinned to `028b6a3`; the intermediate `0b212a8` sizes are
retained above. Every platform inventory now has zero top-level unresolved native
files (43 Windows platform-runtime files retain toolchain collection `source_path`
under `bundled_by`).

| Package | Draft bytes | Final candidate bytes | Change |
| --- | ---: | ---: | ---: |
| Windows x64 Setup | 34,699,413 | 34,490,036 | -0.60% |
| Windows x64 Portable ZIP | 47,471,450 | 47,289,902 | -0.38% |
| Linux x86_64 AppImage | 71,268,856 | 67,422,712 | -5.40% |
| Arch x86_64 package | 73,734,881 | 72,329,223 | -1.91% |
| macOS x86_64 DMG | 48,936,023 | 49,988,794 | +2.15% |
| macOS arm64 DMG | 46,606,468 | 47,650,189 | +2.24% |

![Linux AppImage size before and after optimization](docs/assets/packaging-size.svg)

Relative to the intermediate `0b212a8` candidate, the final run shrank Windows Setup by
222,517 bytes and Portable by 182,545 bytes, grew AppImage by 16,384 bytes, Arch by
28,938 bytes, macOS x86_64 by 970,431 bytes and macOS arm64 by 1,041,639 bytes.
Relative to the superseded `8af8b8b` candidate, Windows Setup and Portable shrank by
220,712 and 195,355 bytes (pinned PBS OpenSSL DLLs replacing the previously collected
MySQL copies) and macOS x86_64 by 192,607 bytes; the other packages moved by under
6,500 bytes. Linux remains smaller than the draft while both macOS DMGs are about 2% larger.

The CI packaged smoke runs are single point samples. Startup is Python entry to visible
window, RSS is measured after the one-second idle sample, and CPU is one-core percentage
during that sample. Each smoke also performs the same 1 MiB loopback HTTP fixture and a
local torrent transfer. They are not cold-start or steady-state measurements and runner
load varies.

| Packaged smoke | Draft startup / RSS / idle CPU | Final startup / RSS / idle CPU | Final HTTP fixture |
| --- | --- | --- | ---: |
| Linux AppImage (xcb) | 0.450 s / 120.57 MiB / 1.90% | 0.687 s / 120.50 MiB / 0.95% | 0.579 s |
| Arch package (offscreen) | 0.307 s / 116.54 MiB / 1.96% | 0.317 s / 116.52 MiB / 2.06% | 0.507 s |
| Windows installed | 0.956 s / 116.23 MiB / 6.35% | 0.847 s / 116.50 MiB / 6.16% | 0.533 s |
| Windows portable | 4.367 s / 145.10 MiB / 7.89% | 7.252 s / 146.50 MiB / 6.32% | 0.532 s |
| macOS arm64 | 3.237 s / 166.58 MiB / 14.98% | 2.867 s / 165.08 MiB / 12.89% | 0.563 s |
| macOS x86_64 | 4.842 s / 137.36 MiB / 37.39% | 6.083 s / 128.34 MiB / 38.08% | 0.621 s |

The final Linux AppImage passed glibc 2.35 compatibility inspection. The packaging lock ran
324 tests plus 9 responsive-layout tests, and the required hosted matrix passed all 324
tests plus 9 responsive-layout tests on Linux, Windows and macOS for Python 3.12 and 3.13.
The Windows native inventory records both OpenSSL DLLs from the pinned PBS CPython
build (builds before the pinning collected them from the runner's MySQL 8.4
directory as `toolchain-or-unresolved`); publication remains blocked pending the
corresponding-source, runtime-terms and signing gates in
[docs/PACKAGING.md](docs/PACKAGING.md).

Build [`e3543f7` / run 50223429915](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50223429915)
passed all four platform packaging jobs after the license attribution changes.
The Linux packaging lock ran 327 regressions and nine responsive-layout tests,
and its AppImage remained within glibc 2.35. These smoke samples do not replace
the matched measurements above. The packaging follow-up preserves the existing
download performance data and reproducible graph inputs.

The Windows build at [`335caa4` / run 50228877236](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50228877236)
removed 43 copies of system runtime DLLs. The installer measured 33,938,910
bytes (2.19% below the draft) and the portable ZIP measured 46,302,664 bytes
(2.46% below the draft). Both passed their hosted packaged smoke tests.

Final candidate [`b561fb4` / run 50240294605](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50240294605)
passed all four platform packaging jobs. Against the draft assets: Windows Setup
33,928,396 bytes (-2.22%), Portable ZIP 46,303,552 (-2.46%), Linux AppImage
67,435,000 (-5.38%), Arch package 72,329,961 (-1.91%), macOS x86_64 DMG 49,995,346
(+2.16%) and macOS arm64 DMG 47,664,170 (+2.27%). Final packaged smokes (startup /
RSS / idle CPU / fixture): AppImage 0.512 s / 120.52 MiB / 1.90% / 0.512 s; Arch
0.656 s / 116.45 MiB / 1.05% / 0.508 s; Windows installed 0.899 s / 116.84 MiB /
6.17% / 0.535 s; Windows portable 5.326 s / 146.46 MiB / 9.24% / 0.532 s; macOS
arm64 2.062 s / 167.81 MiB / 10.82% / 0.556 s; macOS x86_64 2.690 s / 133.75 MiB /
16.20% / 35.519 s (runner stall during the fixture sample; the check still passed).
Byte-changed QtCore replacement smokes passed on disposable
Windows portable and installed copies, the extracted Linux AppImage and locally
re-signed macOS copies. The Windows inventory has 67 records (10 Visual C++
platform-runtime files; the 43 system CRT copies are excluded) and every platform
inventory has zero unresolved files. The packaging lock ran 330 tests plus 9
responsive-layout tests; the hosted matrix passed the same suites.

## v10.8.0 beta.1 GUI animation, carried into beta.2 (matched before/after)

The beta.1 change runs the 40 ms torrent-progress timer only while a
visible downloading bar has enough fill to animate, and makes
reduced-motion settle pending progress and dialog fades immediately.
Matched trials used the same Arch Linux x86_64 host, Python 3.12.16,
Qt 6.12.1 offscreen backend, temporary profiles, empty adapter fixture
and capped 8 MB loopback workload as alpha.1; five serial trials per
workload and revision. Values are median [minimum–maximum].

| Metric | Idle before | Idle after | Active before | Active after |
|---|---:|---:|---:|---:|
| 40 ms progress callbacks | 99 [97–101] | 0 [0–0] | 101 [101–102] | 0 [0–0] |
| Harness entry to first callback, ms | 365.0 [354.9–395.6] | 352.8 [351.2–368.4] | 373.1 [366.5–388.0] | 372.2 [365.7–397.8] |
| Process CPU, % of one core | 2.22 [2.13–2.47] | 1.42 [1.32–1.48] | 15.19 [11.43–16.37] | 15.53 [14.96–15.74] |
| CPU less measured diagnostic callbacks, % of one core | 1.71 [1.62–1.90] | 0.99 [0.92–1.07] | 14.48 [10.92–15.65] | 14.89 [14.37–15.08] |
| End RSS, MiB | 128.97 [128.87–129.01] | 128.99 [128.86–129.14] | 145.37 [145.26–145.47] | 145.27 [145.22–145.34] |
| 50 ms heartbeat p95, ms | 50.66 [50.42–51.94] | 50.66 [50.60–52.53] | 50.94 [50.84–52.04] | 51.17 [50.85–53.08] |
| Sampled process threads, overall range | 6 | 6 | 7–24 | 7–24 |
| Fixture payload rate, MB/s | — | — | 1.976 [1.957–1.983] | 1.964 [1.953–1.979] |

All ten active payloads matched SHA-256; active CPU includes the
in-process fixture server. The repeating 40 ms callbacks (99–102 per
~4 s sample) drop to zero in both workloads, and idle process CPU falls
from 2.22% to 1.42% of one core (0.99% excluding the measured diagnostic
callbacks); startup latency, RSS and active throughput are unchanged
within noise, so no further optimization target was taken from this
sample. Cold startup, native frame latency, active torrent throughput
and physical adapter rates remain unmeasured.

The beta.2 integration fixes (`f276962`, `9c91380`) do not alter these
measured paths: timers now stop only when a window closes, and the
download dialog's bring-to-front now no-ops only while it is hidden.
The original beta.1 harness and raw samples lived under
`/tmp/n108-beta1.BraQn9rR` and were unavailable after the Codex
allowance resumption; the table above is carried forward verbatim from
the recorded checkpoint summary in `DEVELOPMENT_PROGRESS.md` rather
than re-measured, and should be treated as beta.1 evidence.
