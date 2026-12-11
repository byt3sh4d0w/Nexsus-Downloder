# Final Verification Report — Nexus Downloader v10.5

**Python Interpreter:** `.venv313\Scripts\python.exe` — Python 3.13.17  
**Environment Isolation:** Temporary `HOME` and `USERPROFILE`, `QT_QPA_PLATFORM=offscreen`  
**OS Verified:** Windows (x86_64)  

---

## Static & Environment Checks

- `ruff check .` -> **All checks passed!** (`exit=0`)
- `python -m pip check` -> **No broken requirements found.** (`exit=0`)
- `python -m compileall -q core gui database tests` -> **`exit=0`**

---

## Historical test runs

- **Full local 16-module run on `c726a2e` (`QT_QPA_PLATFORM=offscreen`, isolated `HOME`/`USERPROFILE`):** **267 / 267 passing** (`262 / 262` across 15 modules in `609.252s` + `5 / 5` in `tests.test_responsive` in `19.100s`, `0` failures, `0` skips).
- **`tests.test_torrent` 3x consecutive run after `_adopt()` fix:** `32 / 32` passed in all 3 consecutive runs (`96 / 96` total, `0` failures).
- **Zero-merge crash & corruption tests (`test07d`, `test07e`):** `2 / 2` passed in `2.698s`.
- **Static & dependency checks:** `ruff check .`, `pip check`, and `compileall` exited `0`.
- **GitHub Actions CI (`c726a2e`, run `48121328415`):** `lint` (`ruff`) **passed**; `linux (3.12/3.13)` had 2 remaining failures (`test_low_priority_columns_drop_before_action_is_cut`, `test_use_existing_file_is_verified_not_redownloaded`); `windows (3.12/3.13)` had 9 remaining `test_torrent`/`test_torrent_flow` failures/errors; `macos (3.12/3.13)` was `in_progress`/`queued` at report time.

The table records the older 259-test run. The subsequent 267-test run is recorded above.

| Module | Tests | Result | Duration |
|---|---:|---|---:|
| `tests.test_collection_guard` | 2 | **OK** | 0.567s |
| `tests.test_security_fixes` | 9 | **OK** | 0.941s |
| `tests.test_layout` | 3 | **OK** | 4.138s |
| `tests.test_network_buttons` | 10 | **OK** | 3.190s |
| `tests.test_responsive` | 5 | **OK** | 19.409s |
| `tests.test_adapters` | 5 | **OK** | 0.003s |
| `tests.test_combiner` | 8 | **OK** | 0.011s |
| `tests.test_integrity` | 11 | **OK** | 3.453s |
| `tests.test_ratelimit` | 8 | **OK** | ~16s |
| `tests.test_appearance` | 21 | **OK** | 8.777s |
| `tests.test_ui` | 14 | **OK** | 14.691s |
| `tests.test_nexus` | 19 | **OK** | 23.548s |
| `tests.test_torrent` | 32 | **OK** | 56.867s |
| `tests.test_torrent_flow` | 28 | **OK** | 26.468s |
| `tests.test_regressions` | 51 | **OK** | 199.751s |
| `tests.test_multinet` | 33 | **OK** | 124.231s |
| **Total** | **259** | **259 PASS, 0 FAIL, 0 SKIP** | — |

---

## Remaining Limitations & Platform Notes

- **Historical GitHub CI:** The six-job platform matrix ran on GitHub by commit `c726a2e`. The CI result recorded above is for that commit.
- **Physical Multi-NIC Aggregation:** All multi-network benchmarks and tests use simulated loopback adapters (`127.0.0.2`..`127.0.0.7` in `tests/netsim.py`) rather than multiple physical WAN uplinks.
- **macOS `libtorrent`:** PyPI `libtorrent` wheel availability varies by macOS architecture/Python version; `.github/workflows/tests.yml` and `run_nexus.sh` fall back to core HTTP/UI functionality when `libtorrent` is unavailable.

## CI investigation on December 11, 2026

- The last `main` lint run reported 11 Ruff errors in the damaged `tests/test_torrent.py`. The development branch already has the restored file. [Main lint logs](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/47127563275)
- At development commit `7f8233a`, both lint jobs passed. Each Linux job had 3 test failures and each Windows job had 6. macOS Python 3.12 had 20 failures and 23 errors, and macOS Python 3.13 had 19 failures and 23 errors. All six jobs installed libtorrent 2.1.3 and started the integration suite. [Test matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48312682244) · [Lint workflow](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48312682147)
- The local patch addresses the undersized Qt Action column, file-order-dependent torrent verification, macOS fixtures reached through the `/var` symlink, cancellation of blocked HTTP reads, and torrent completion reported before the disk flush alert. The file-priority and animation tests now wait for the updates they verify.
- Windows Python 3.13.17 passed the 266-test CI command in 630.031 seconds and all 5 responsive tests in 19.300 seconds using Qt offscreen. The updated file-priority test passed separately on both installed Python versions. Windows Python 3.12.10 passed 14 distinct focused tests, including both zero-merge recovery cases. No failures or skips in these runs.
- Ruff, `pip check`, `compileall`, and `git diff --check` passed locally.
- The updated patch still needs a hosted matrix run. The macOS Python 3.12 simulated equal-adapter throughput check also needs verification on a macOS runner.

## Hosted verification after the first patch

Both Ruff jobs passed on `97474c7`. Both Linux versions passed all 266 integration tests and failed the same responsive header assertion. Windows Python 3.12 had one failure and Python 3.13 had two. macOS Python 3.12 had three failures and Python 3.13 had five, with zero errors on either version. The existing equal-adapter throughput check passed on both macOS versions. [Hosted run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48702629616)

The follow-up commit `484e594` keeps all 271 tests and adds one POSIX socket cancellation regression. Collection found 267 tests in the main CI suite and 5 in the responsive suite. [Follow-up hosted run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48704294406)
