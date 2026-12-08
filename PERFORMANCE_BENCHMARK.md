# Performance Benchmark Report — Nexus Downloader v10.5

**Test Harness:** `tests/bench_multinet.py 1` (simulated loopback adapters via `tests/netsim.py`, SHA-256 verified on every trial; **not** real physical WAN hardware).  
**Environment:** Python 3.13.17 (`.venv313`), Windows x86_64.

---

## Multi-Network Benchmark Results (Before vs After Cycle 2)

| Scenario | Ideal | Baseline Combined | Cycle 2 Combined | Fastest Alone (C2) | Slowest Alone (C2) |
|---|---:|---:|---:|---:|---:|
| `equal 4+4, 24 MB` | 3.0s | 3.7s (6.5 MB/s) | 3.9s (6.2 MB/s) | 6.9s (3.5 MB/s) | 6.8s (3.5 MB/s) |
| `8+1, 24 MB` | 2.7s | 3.6s (6.7 MB/s) | 3.8s (6.3 MB/s) | 3.8s (6.4 MB/s) | 24.9s (1.0 MB/s) |
| `40+5, 256 MB` | 5.7s | 7.5s (34.3 MB/s) | 7.9s (32.3 MB/s) | 7.6s (33.8 MB/s) | 52.8s (4.8 MB/s) |
| `8+4+2, 28 MB` | 2.0s | 2.9s (9.6 MB/s) | 3.2s (8.8 MB/s) | 5.2s (5.4 MB/s) | 14.9s (1.9 MB/s) |
| `6 adapters 6/5/4/3/2/1, 30 MB` | 1.4s | 2.4s (12.4 MB/s) | 2.4s (12.6 MB/s) | 5.9s (5.1 MB/s) | 30.7s (1.0 MB/s) |
| `shared uplink: 2x8 @ 4 MB/s, 12 MB` | 3.0s | 3.4s (3.5 MB/s) | 3.5s (3.4 MB/s) | 3.4s (3.5 MB/s) | 3.4s (3.5 MB/s) |

*Note: Single-trial loopback variance is ~0.1–0.4s; every trial passed full SHA-256 verification.*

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
