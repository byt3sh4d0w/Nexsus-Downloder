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
- The hosted follow-ups and the macOS equal-adapter result are recorded below.

## Hosted verification after the first patch

Both Ruff jobs passed on `97474c7`. Both Linux versions passed all 266 integration tests and failed the same responsive header assertion. Windows Python 3.12 had one failure and Python 3.13 had two. macOS Python 3.12 had three failures and Python 3.13 had five, with zero errors on either version. The existing equal-adapter throughput check passed on both macOS versions. [Hosted run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48702629616)

The follow-up commit `484e594` keeps all 271 tests and adds one POSIX socket cancellation regression. Collection found 267 tests in the main CI suite and 5 in the responsive suite. [Follow-up hosted run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48704294406)

## Cross-platform verification of the stabilized suite

All six jobs on `613865f` passed 268 integration and 6 responsive tests each with zero skips in two consecutive attempts. The standalone Ruff workflow also passed both attempts. The baseline `48312682244` had failures on all six platform jobs and stopped before the responsive step. [First matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48707816547/attempts/1) · [Second matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48707816547/attempts/2) · [First Ruff run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48707816458/attempts/1) · [Second Ruff run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48707816458/attempts/2)

The earlier macOS Python 3.12 equal-adapter failure measured 3.221 seconds combined versus 4.422 seconds on a single adapter. The original 70% threshold passed on both macOS versions in both green attempts. [Original macOS job](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48312682244/job/148333724548)

The instrumented Windows run found incomplete magnet payloads at the first apparent completion and exact SHA-256 matches after shutdown. Libtorrent reports an automatic file release and a requested flush through the same alert type. Restricting completion to explicit flush alerts cleared the Windows integrity failure. [Instrumented matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48706128678) · [Libtorrent flush implementation](https://github.com/arvidn/libtorrent/blob/v2.1.3/src/torrent.cpp)

## Post-handover verification & Node 24 CI modernization

- **Local consecutive suites (`613865f`):** Recovered Codex's three consecutive local runs (`.ruff_cache/release-local-{1,2,3}.log`): `274` tests each -> `OK` (`659.887s`, `460.660s`, `525.785s`), plus Python 3.12.10 focused check (`13` tests in `10.506s` -> `OK`).
- **Static & hygiene checks:** `ruff check .` (`All checks passed!`), `pip check` (`No broken requirements found.`), `compileall -q core gui database tests main.py` (`exit 0`), and `git diff --check` (`exit 0`).
- **Workflow modernization (`d09fdac`):** Updated `.github/workflows/tests.yml` and `.github/workflows/lint.yml` to `actions/checkout@v5` and `actions/setup-python@v6` (Node.js 24). Confirmed 0 Node.js 20 deprecation warnings in `linux (3.13)` logs.
- **Hosted CI verification (`d09fdac`):**
  - Standalone lint: [48715685230](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48715685230) — `success`.
  - Cross-platform test matrix: [48715685229 attempt 2](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48715685229/attempts/2) — all 7 jobs (`windows (3.12)`, `windows (3.13)`, `linux (3.12)`, `linux (3.13)`, `macos (3.12)`, `macos (3.13)`, `lint`) `success`. *(Attempt 1 had 1 intermittent `test_recheck_detects_corruption_and_missing_data` stall on `windows (3.12)` with `peers=0, seeds=0`; attempt 2 passed.)*
- **Branch & merge audit:** `origin/main` (`2cf91b3`) and `origin/nexus-fixed-upload` (`3ad8bda`) contain `0` unique commits relative to `improve/v10.5-autonomous-cycles`. `git merge-tree --write-tree origin/main HEAD` exits `0` with zero merge conflicts. Ready for pull request review and merge into `main`.

## Pre-merge verification on `fa8c6a2` (Python 3.12, CI, security & dependency audit)

- **Full local Python 3.12.10 suite (`C:\Python-3.12\python.exe`, isolated `HOME`/`USERPROFILE`, `QT_QPA_PLATFORM=offscreen`):**
  - `unittest discover -s tests`: **274 / 274 passing** in `465.244s` (`0` failures, `0` skips).
  - `unittest tests.test_responsive`: **6 / 6 passing** in `16.877s` (`0` failures, `0` skips).
- **Hosted CI (`fa8c6a2`):**
  - `push` workflows: `lint` ([48718588752](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48718588752)) -> `success`; `tests` ([48718588800](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48718588800)) -> **7/7 jobs `success`** (`windows (3.12)`, `windows (3.13)`, `linux (3.12)`, `linux (3.13)`, `macos (3.12)`, `macos (3.13)`, `lint`).
  - `pull_request` workflows (PR #3): `lint` ([48718626136](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48718626136)) -> `success`; `tests` ([48718626099](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48718626099)) -> `6/7` `success`, `windows (3.12)` failed on `test_recheck_detects_corruption_and_missing_data` (`peers=0, seeds=0`, `done=1467232/1500000`).
- **Intermittent Windows Python 3.12 torrent reconnect:** The GitHub log showed that the engine rejected one 32 KiB piece, entered `DOWNLOADING`, and spent the repair window with no connected peers. The fixture disables discovery and previously offered its only peer once after resume. The log did not identify why that specific connection was unavailable.
- **Security & dependency audit:**
  - `tests.test_security_fixes`: **11 / 11 passing** in `1.664s`.
  - The preliminary scan found no explicit TLS bypass or shell execution in the reviewed files. `database/db.py` uses fixed or allowlisted schema identifiers in dynamically generated SQL and binds values separately. Defender receives its path through an environment variable. macOS `open` and Linux `xdg-open` receive argument arrays.
  - `pip check`: `No broken requirements found.` on both `.venv313` (Python 3.13.17: `PySide6 6.12.1`, `httpx 0.29.0`, `httpcore 1.0.9`, `h11 0.16.0`, `certifi 2026.11.20`, `psutil 7.2.2`, `libtorrent 2.1.3`, `ruff 0.17.6`) and `C:\Python-3.12\python.exe` (Python 3.12.10: `PySide6 6.12.0`, `httpx 0.28.1`, `httpcore 1.0.9`, `psutil 7.2.2`, `libtorrent 2.1.1`, `ruff 0.17.3`).
  - This preliminary check did not query advisory data. The follow-up scan is recorded below.

## PR #3 follow-up

- On Windows Python 3.12.10, stopped the original seeder and dropped the first explicit contact to a fresh local seeder while retaining the old one-shot logic. The test reproduced the hosted plateau at 1,467,232 of 1,500,000 bytes, zero peers and 97.8154%. A bounded retry at libtorrent's configured reconnect interval, issued when the engine reports `DOWNLOADING`, made the same injection pass with the original SHA-256 assertion. The test still checks missing data and the original 30-second repair budget. The change is confined to the test fixture.
- Isolated `pip-audit` 2.10.1 used the PyPI advisory service and scanned 15 runtime packages for each local Windows Python environment. Python 3.12 initially had Certifi 2026.7.22 and one unique finding. Python 3.13 had Certifi 2026.11.20 and zero findings. The new requirements floor follows the upstream recommendation of 2026.10.19. A Python 3.12 virtual environment using the same runtime packages with Certifi 2026.11.20 returned zero known findings and passed `pip check`. [CVE-2026-144304](https://github.com/advisories/GHSA-6q48-6c7w-9gw2)
- Nexus's downloader verifies certificates and hostnames with an explicit system/OpenSSL context and uses DNS and redirect checks. Remote filenames are sanitized and staging files use path and link guards. Torrent paths and renames are validated before admission, including checks for symlinks and Windows reparse points. These checks do not establish protection if a local actor can swap paths concurrently. Sensitive URL components are redacted in covered errors, while local download history stores original URLs in plaintext.
- The dependency scan covers the installed Windows Python distributions. Native Qt, libtorrent internals, operating-system trust stores and exact Linux/macOS dependency resolutions are outside that scan. Minimum versions and hosted compatibility checks are in place. Dependencies are not hash-locked.
- On Windows, the Python 3.12 environment with corrected dependencies passed all 11 focused security tests and the affected torrent test. The GitHub Actions jobs provide the per-platform dependency installation and test evidence. [PR #3 checks](https://github.com/byt3sh4d0w/Nexsus-Downloder/pull/3/checks)
- Windows Python 3.12.10 passed 10 affected-test repeats in 34.980s, the 61-test torrent suite in 80.947s and all 274 tests under `unittest discover` in 617.624s. These full regressions used the installation present at the start of the run. The isolated Certifi verification above used the updated dependency.
- Windows Python 3.13.17 passed 10 affected-test repeats in 34.584s, the 61-test torrent suite in 79.889s and all 274 tests under `unittest discover` in 612.200s. Both Python versions passed with zero failures and zero skips, including forced-kill and corrupt-partmap recovery. Ruff, `pip check`, `compileall` and `git diff --check` passed locally.
- At `fa8c6a2`, independently verified no commits unique to `main` or `nexus-fixed-upload` relative to the development branch. The development branch was 20 commits ahead of `main` and 21 ahead of `nexus-fixed-upload`. GitHub returned `MERGEABLE` and an empty applicable ruleset list for `main`. PR #3 remains open for the owner to merge after CI.

### Findings from `b38cc62`

- Windows 3.12 push and both Windows PR jobs still stalled during torrent repair at the same 97.8154% with zero connected peers. Occupying the replacement seeder's requested TCP port on Windows reproduced the `b38cc62` stall in 32.357s. The revised fixture used the actual bound port and repaired the file in 3.468s. The change also enables per-endpoint peer tracking in this fixture so the two loopback seeders have independent entries, and records the bound endpoint and connection alerts on failure. The hosted logs did not identify the bind result. [Windows 3.12 PR log](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48748122390/job/149856803969) · [Libtorrent peer-list implementation](https://github.com/arvidn/libtorrent/blob/v2.1.3/src/peer_list.cpp)
- macOS 3.12 passed on push and missed the equal-adapter throughput target on the PR event at the same commit. The PR runner measured 3.455s combined versus 4.639s single, giving a 74.5% ratio against the 70% limit. The test now takes three paired measurements with fresh simulators and applies the 70% limit to the median ratio. The 16 MB payload and 4 MB/s adapter caps stay in each trial, with SHA-256 verification and measured adapter participation on every transfer. [macOS PR log](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48748122390/job/149856803970)
- A third local Windows run with the remediated Certifi dependency reported one responsive test error after 274 tests in 609.710s. A deliberately delayed real scan worker reproduced the missing Action widget. The fixture now blocks new scans, joins the previous worker and processes its queued result before setting the test rows. The same delayed-worker test passed after the fix. The layout test also verifies the exact number of rows and the presence of every Action widget.
- Both Python versions passed the revised equal-adapter test. Python 3.12.10 passed 10 torrent repair repeats in 64.719s and the 67 torrent and responsive tests in 115.398s. Python 3.13.17 passed 10 repair repeats in 64.901s and the same 67 tests in 110.711s.
- Full post-fix suites with Certifi 2026.11.20 passed all 274 tests on Python 3.12.10 in 655.843s and on Python 3.13.17 in 656.581s. Both runs recorded zero failures and zero skips. Ruff, `pip check`, `compileall`, and `git diff --check` passed.

### Shared seeder follow-up

- `fdbe4de` reached 16/16 after retrying the macOS 3.13 job that GitHub cancelled before runner assignment. The second PR matrix passed all six platforms. In the second push matrix, Windows Python 3.12 reported 12 torrent-related failures, including multiple transfers at zero bytes with no peers. The other five platform jobs and all Ruff checks passed. [First PR verification](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48757922333/attempts/3) · [Second PR matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48757922333/attempts/4) · [Windows push log](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48757913720/job/149921646286)
- The shared seeder fixture used a predicted port, even when libtorrent bound a different one. Occupying the predicted port reproduced the magnet metadata timeout in 21.842s. The fixture now requests an ephemeral loopback port and advertises the bound endpoint after libtorrent reports readiness. The same busy-port test passed in 3.848s. The torrent-flow teardown also cancels previews and waits for their actual session removal. An abandoned-preview probe confirmed the shared session was empty after teardown.
- Windows Python 3.12.10 passed ten recheck repeats in 64.808s and all 61 torrent tests in 85.772s. Python 3.13.17 passed ten repeats in 66.404s and all 61 torrent tests in 81.901s. Ruff, `pip check`, `compileall`, and `git diff --check` passed.
- The full updated suites with Certifi 2026.11.20 passed 274 tests on both Windows Python versions, in 689.873s on 3.12.10 and 655.054s on 3.13.17, with zero failures or skips.

## Post-merge Linux verification (`ff06abb` / `f4dbe4f`, Arch Linux)

- **PR #3 Hosted CI (`ff06abb`):** **16 / 16** checks passed (`lint` and `tests` on `push` and `pull_request` across `linux 3.12/3.13`, `windows 3.12/3.13`, `macos 3.12/3.13`). Merged into `main` at `f4dbe4f` (`2026-12-12T10:05:34Z`).
- **Local Arch Linux Python `3.13.18` (isolated venv, `PySide6==6.12.1`, `libtorrent==2.1.3`, `httpx==0.29.0`, `certifi==2026.11.20`, `QT_QPA_PLATFORM=offscreen`):**
  - `ruff check .` → `All checks passed!` (`exit 0`)
  - `uv pip check` → `All installed packages are compatible` (`exit 0`)
  - `python -m compileall -q core gui database tests main.py` → `exit 0`
  - `tests.test_responsive` (isolated `HOME`) → **6 / 6 OK** in `14.866s` (`0` failures, `0` skips)
  - 15-module `unittest` suite → **268 / 268 OK** in `405.594s` (`0` failures, `0` skips)
  - **Total:** **274 / 274 passing, 0 failures, 0 skips.**

## Phase 3 stabilization for PR #7

- The development branch incorporates stable `main` at `a5a0c0f`, including
  the v10.5.1 license and third-party notices, which were current during
  stabilization.
- A deterministic regression covers a solo reference adapter leaving and
  quickly rejoining the worker plan. The observer invalidates its old
  reference. Scheduling, HTTP range validation, ownership, positional writes
  and checkpoint handling continue to use the existing implementation.
- The 95.00% matched Linux loopback milestone, stabilization repeat, final
  observer comparison and six-path recheck are recorded with SHA-256 and
  resource measurements in the [benchmark report](PERFORMANCE_BENCHMARK.md).
  The shared-capacity diagnostic remains advisory. See the
  [physical verification procedure](docs/MULTI_NETWORK_DESIGN.md#6-physical-verification-procedure)
  for testing beyond loopback.
- On Arch Linux with Python 3.13.18 and `QT_QPA_PLATFORM=offscreen`, the
  15-module `unittest` run passed 296 tests in 414.277 s. The separate
  `tests.test_responsive` run passed six in 14.901 s. There were zero
  failures and zero skips across all 302 tests. The collection guard and
  observer suite also passed together after the collection floor was raised.
- Dependency compatibility, byte compilation, Ruff and the dashboard
  regeneration check passed. PyPI's
  version metadata listed zero non-withdrawn advisories for the 15 installed
  runtime distributions. This covers Python package advisories. Native
  components and the operating system require separate review.
- [PR #7 checks](https://github.com/byt3sh4d0w/Nexsus-Downloder/pull/7/checks)
  provide the pull-request matrix. The
  [branch workflow history](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions?query=branch%3Aimprove%2Fv10.6-hybrid-adaptive-engine)
  provides the separate push matrix.

## Phase 3 merge verification

- PR #7 merged approved head `199be3a` into main at `58f9b16`. The two commits
  have identical source trees. All 16 hosted checks passed on the approved
  head across push and pull request, and all eight post-merge checks passed
  on main. [PR #7](https://github.com/byt3sh4d0w/Nexsus-Downloder/pull/7) ·
  [Post-merge matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49107124331) ·
  [Post-merge Ruff](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49107124263)
- The regression baseline is 302 passing tests and zero skips. All 82
  stabilization loopback transfers passed SHA-256. The best matched
  optimization milestone was 95.00% mean simulated utilization and the final
  stabilization repeat averaged 94.72%. Separate sustained profiles reached
  approximately 99–100% through the middle of the payload. Shared-capacity
  reports are advisory and may be inconclusive.
- The release-preparation matrix exposed a race in the pending-range test
  fixture. Delaying the second worker reproduced the missing split. The
  fixture now reserves a pending range for that worker and keeps the
  existing disjoint-range, byte-coverage and SHA-256 checks.

## v10.6.0 publication verification

- v10.6.0 was published as the latest stable release on December 13, 2026.
  The tag still identifies release commit `0f6b88d`. v10.5.1 remains
  published and v10.5.0 retains its draft. [Public release](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.6.0)
- The release commit passed all eight post-merge checks. The final Linux
  run passed 302 regression tests with zero skips. [Test matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49119000080) · [Ruff](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49119000049)
- Both GitHub-generated source archives matched 119/119 tracked files
  byte for byte. The release page, ZIP and TAR.GZ all returned HTTP 200
  without authentication after publication.

### Personal GitHub achievements

Quickdraw and Pull Shark were visible on the public profile during
publication verification. YOLO remains unverified.
[Public profile](https://github.com/byt3sh4d0w?tab=achievements)

## v10.8.0 beta.2 candidate verification (N108-18)

Local candidate on branch `opencode/v10.8.0-local` (from clean `27832fb`;
Codex allowance handover to OpenCode primary worker). Not a release: no
push, tag, uploads or hosted CI. Independent reviews returned no
actionable issues on `f276962` (Antigravity N108-21, Claude N108-24) and
on the `f276962..9c91380` delta (Claude N108-26, Antigravity N108-27);
clean local source archives were prepared from the exact final local
commit with an external `SHA256SUMS.txt` (archive hashes live there, not in the Git checkpoint).

- **Fixes landed first, docs after (traceable test-before-docs):**
  `f276962` stops MainWindow timers on close and guards `_ui_tick` when
  shutting down (a closed second window sharing the DB was autostarting
  queued rows on the dead window), closes leaked modal `ConflictDialog`s
  in tests, and removes a dual `test_nexus` module-instance import.
  `9c91380` guards `NewDownloadDialog._bring_to_front` on visibility (a
  never-shown dialog previously popped up ApplicationModal via the ctor's
  0 ms timer and blocked the main window's Delete shortcut), plus a
  regression test for each.
- **Full discovery, exact top-level order** (`python -m unittest discover
  -s tests`, Python 3.12.16 `.venv312`, fresh isolated HOME/XDG,
  `QT_QPA_PLATFORM=offscreen`, loopback fixtures, zero skips):
  `f276962` → 367 ran in 453.870 s, **1 failure** (Delete; queue fixed).
  `9c91380` → **368 ran in 458.165 s, OK**. No timeouts were increased and
  no assertions weakened; the predecessor combinations above were
  reproduced failing before the fixes and passing after, in top-level
  import mode (dotted `tests.` invocation is a different, dual-instance
  mode and was not used for the verdict).
- **Lint:** Ruff 0.17.8 from the official PyPI wheel (SHA-256
  `c7bd5eca…824`, verified against PyPI metadata; restored only into a
  private `/tmp` directory — no environment/dependency changes):
  `ruff check .` → All checks passed. `git diff --check` clean.
- **Smoke (from source, final tree):** `distribution.smoke.run_smoke`
  passed — GUI window/icon, libtorrent init, image decode, cert store,
  adapter enumeration, Networks page, theme persistence, SQLite history
  reconnection, loopback HTTP fixture (0.52 s) and torrent loopback. The
  HTTPS fixture directory was not supplied for this run; trusted/untrusted
  HTTPS evidence remains the beta.2 smoke at `27832fb`.
- **Dependencies:** `uv pip check` clean for the 15 installed packages;
  pip-audit 2.10.1 reported no known advisories for the installed set and
  the hash-locked build set (native libraries out of scope). Inherited
  packaging gates (Qt corresponding source, AppImage static sources,
  Windows CRT rights, CPython embedded audit, macOS libtorrent OpenSSL,
  signing) are unchanged and remain publication blockers.
- **Evidence limits:** beta.1 harness/raw samples and Codex's temporary
  Ruff binary under `/tmp` were unavailable after resumption; the matched
  before/after performance summary is carried forward in
  `PERFORMANCE_BENCHMARK.md` from the recorded checkpoint. Windows/macOS
  native rendering, physical adapters and screen-reader behaviour remain
  unverified locally.
