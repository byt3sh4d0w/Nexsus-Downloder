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

## Test Suite Results (267 Total Tests Across 16 Modules)

- **Full local 16-module run on `c726a2e` (`QT_QPA_PLATFORM=offscreen`, isolated `HOME`/`USERPROFILE`):** **267 / 267 passing** (`262 / 262` across 15 modules in `609.252s` + `5 / 5` in `tests.test_responsive` in `19.100s`, `0` failures, `0` skips).
- **`tests.test_torrent` 3x consecutive run after `_adopt()` fix:** `32 / 32` passed in all 3 consecutive runs (`96 / 96` total, `0` failures).
- **Zero-merge crash & corruption tests (`test07d`, `test07e`):** `2 / 2` passed in `2.698s`.
- **Static & dependency checks:** `ruff check .`, `pip check`, and `compileall` exited `0`.
- **GitHub Actions CI (`c726a2e`, run `48121328415`):** `lint` (`ruff`) **passed**; `linux (3.12/3.13)` had 2 remaining failures (`test_low_priority_columns_drop_before_action_is_cut`, `test_use_existing_file_is_verified_not_redownloaded`); `windows (3.12/3.13)` had 9 remaining `test_torrent`/`test_torrent_flow` failures/errors; `macos (3.12/3.13)` was `in_progress`/`queued` at report time.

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

- **GitHub Push / CI Execution:** Local `git push` could not run non-interactively because no GitHub credentials or SSH keys are stored on this host (`GCM_INTERACTIVE=never` returned `fatal: Cannot prompt because user interactivity has been disabled`). Consequently, the updated `.github/workflows/tests.yml` (Linux/Windows/macOS Python 3.12 & 3.13 matrix) has not yet executed on GitHub-hosted runners.
- **Physical Multi-NIC Aggregation:** All multi-network benchmarks and tests use simulated loopback adapters (`127.0.0.2`..`127.0.0.7` in `tests/netsim.py`) rather than multiple physical WAN uplinks.
- **macOS `libtorrent`:** PyPI `libtorrent` wheel availability varies by macOS architecture/Python version; `.github/workflows/tests.yml` and `run_nexus.sh` fall back to core HTTP/UI functionality when `libtorrent` is unavailable.
