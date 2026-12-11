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

*Note: All trials passed full SHA-256 verification (`disk_w` unchanged at `240/2560/280/300/120 MB` across 5 trials because `.parts/` -> `.merge` writes 2x total bytes by design).*

---

## Key Bottleneck Findings & Optimization Decisions

- **Tail-End Idle & Early-Observation Window (`core/scheduler.py`):**
  - Tightening `FLOOR` (`0.75s` -> `0.15s`), `SLACK` (`1.5x` -> `1.2x`), and `MIN_OBS` (`1.0s` -> `0.5s`) prevented slow adapters from claiming new chunks right at the end of a transfer while identifying adapter speeds twice as fast on short multi-adapter transfers (`6 adapters` +13.4 pp, `40+5` +7.7 pp).
  - Increasing `CHUNKS_PER_CONNECTION` from `8` to `16` was tested and **reverted** because doubling `.part` file count on Windows increased per-file handle/AV-scan overhead (`40+5` regressed to `7.74s`, `cpu=24.27s`).
- **Disk I/O & Merge (`core/downloader.py`):**
  - `Downloader` now uses `256 KiB` unthrottled streaming buffers (`64 KiB` when rate-limited), single-`stat` `_part_size()` lookups, and a reusable `4 MiB` `bytearray`/`memoryview` with `readinto()` and `4 MiB` output buffering in `_merge_parts()`.
  - `.parts/` + `.merge` was retained rather than replaced with direct positional writes because `test_integrity.DiskSpace`, `test_integrity.PartDirectory`, `test_nexus`, and `core/cleanup.py` require isolated `.part` files until `_check_integrity()` passes. On `40+5 (256 MB)`, the download phase alone reaches `~93%` (`~6.0s`) while the remaining `~0.9s` is the physical `.parts` -> `.merge` copy + `os.replace()`.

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

| Simulated scenario | Payload | Median time | Median throughput | Utilization | CoV | CPU time | Peak RSS | Disk writes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Equal adapters (`4 + 4 MB/s`) | 24 MB | 3.22 s | 7.46 MB/s | 93.2% | 0.7% | 4.64 s | 63 MB | 240 MB |
| Unequal adapters (`8 + 1 MB/s`) | 24 MB | 3.27 s | 7.34 MB/s | 81.6% | 6.8% | 3.98 s | 87 MB | 240 MB |
| Large file (`40 + 5 MB/s`) | 256 MB | 6.63 s | 38.59 MB/s | 85.8% | 2.1% | 23.28 s | 343 MB | 2560 MB |
| Three adapters (`8 + 4 + 2 MB/s`) | 28 MB | 2.16 s | 12.96 MB/s | 92.5% | 0.1% | 3.09 s | 349 MB | 280 MB |
| Six adapters (`6/5/4/3/2/1 MB/s`) | 30 MB | 1.75 s | 17.15 MB/s | 81.7% | 3.8% | 3.86 s | 379 MB | 300 MB |
| Shared uplink (`2x8 @ 4 MB/s`) | 12 MB | 3.10 s | 3.87 MB/s | 96.6% | 0.5% | 1.86 s | 390 MB | 120 MB |

---

## Architecture & Rust Evaluation

- **Temporary-File Merge Retention:** `.parts/` + `.merge` was retained rather than replaced with direct positional writes to the final destination because existing integrity, disk-space (`test_integrity.DiskSpace`), and cleanup (`core/cleanup.py`) invariants rely on keeping parts isolated until `_check_integrity()` succeeds and publishing atomically via `os.replace()`.
- **Rust Evaluation:** Profiling confirms throughput is bounded by network/TLS I/O (`httpx`/`ssl`) and disk writes rather than Python CPU loops; selective Rust integration (`PyO3`/`maturin`) is **not** justified at this stage.
