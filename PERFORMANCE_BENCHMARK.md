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

---

## Architecture & Rust Evaluation

- **Temporary-File Merge Retention:** `.parts/` + `.merge` was retained rather than replaced with direct positional writes to the final destination because existing integrity, disk-space (`test_integrity.DiskSpace`), and cleanup (`core/cleanup.py`) invariants rely on keeping parts isolated until `_check_integrity()` succeeds and publishing atomically via `os.replace()`.
- **Rust Evaluation:** Profiling confirms throughput is bounded by network/TLS I/O (`httpx`/`ssl`) and disk writes rather than Python CPU loops; selective Rust integration (`PyO3`/`maturin`) is **not** justified at this stage.
