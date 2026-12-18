# Development Progress — Nexus Downloader

## Current development checkpoint

- GUI test windows use a fixture for background adapter scans.
  Adapter and manual-scan tests keep their own fixtures and assertions.
  This removes the dependency on public connectivity probes during GUI test setup.
- The torrent status refresh shares one backend snapshot between the table and
  database. A deterministic regression covers the transition to Seeding while
  the existing loopback lifecycle test still checks saved completion and SHA-256.

- v10.7.0 packaging continues in draft [PR #14](https://github.com/byt3sh4d0w/Nexsus-Downloder/pull/14) on `codex/v10.7.0-packaging`. The unpublished release and its existing assets are pinned to `028b6a3`. Build `1b9d7e5` passed all platform packaging, regression and lint jobs. The Linux packaging lock ran 330 regressions plus nine responsive-layout tests. An earlier Apple Silicon job at `250d0d5` was cancelled by runner capacity and passed on retry. OpenSSL attribution covers PBS CPython and the macOS libtorrent wheel. The [packaging review](docs/PACKAGING.md#optimization-and-distribution-review) tracks system CRT exclusion, QtCore loading and source and redistribution gates. [Verified packaging run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50231995173)

- The v10.6.1 Networks maintenance work merged in PR #11 at `dccaff0`.
  It scopes changes to adapter discovery,
  probe feedback and table layout. On the Linux investigation host, `wlo1`
  had carrier, an IPv4 default route and a successful source-bound probe. Its
  historical screenshot status could have reflected the previous probe's
  single endpoint or a transient failure. The historical cause is unverified.
  Stable v10.6.0 benchmark figures and the hybrid scheduler are unchanged.
- Native Arch Linux Wayland verification found that the compact **Used** heading
  was elided in a 908 px tile. Compact sizing reserves room for the action
  buttons, then uses spare space for full headings. Live Wi-Fi and the default
  filter passed, along with fixture-based USB tethering, reconnects, app
  disable/re-enable, and probe grace. Physical USB tethering remains unverified.
- The latest stable release is **v10.6.1** at `67985f6`. All 16 CI checks passed
  on PR #12, and all eight post-merge checks passed. Hosted Linux ran 312
  regression tests with zero skips. Each source archive matched all 120 tracked
  files byte-for-byte. Fetch and run `git rev-parse origin/main` for the current
  protected tip. [Release and source archives](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.6.1)
- Phase 3 is complete. The merged `improve/v10.6-hybrid-adaptive-engine` branch was removed locally and remotely after verifying its ancestry, PR dependencies and worktree status. Phase 4 and further engine optimization require approval.
- Open the same repository in Codex, Antigravity, OpenCode or Kilo Code. Ask the agent to read [AGENTS.md](AGENTS.md) and this checkpoint before working. Use [AGENT_WORKFLOW_PROMPTS.md](AGENT_WORKFLOW_PROMPTS.md) when task-specific guidance is needed.

### Architecture and commands

| Path | Responsibility |
|---|---|
| `main.py`, `gui/` | Application entry point and PySide6 interface |
| `core/` | HTTP transfer engine, range scheduling, network monitoring, safety and libtorrent integration |
| `database/` | SQLite history, schema migration and corruption recovery |
| `tests/` | Regressions, local HTTP fixtures and adapter simulator |
| `docs/`, `scripts/` | Design notes, performance data, graph generation and dashboard assets |

The application runs from source on Python 3.12 or 3.13. Create and activate
an isolated environment with `python -m venv .venv`, install with
`python -m pip install -r requirements-dev.txt`, and launch with
`python main.py`. See the [platform setup](README.md#installation) for
`run_nexus.sh` and `run_nexus.bat`. Native packages are built and verified in the
packaging CI; public binary publication remains blocked by the licensing,
corresponding-source and code-signing gates in [docs/PACKAGING.md](docs/PACKAGING.md).

Use `python -m unittest tests.test_multinet` for focused HTTP scheduler tests
and `python -m unittest discover -s tests -v` for the full suite. Set
`QT_QPA_PLATFORM=offscreen` for headless runs. Use `python -m ruff check .`
and `python -m pip check` for static and dependency checks. The hosted matrix
runs Windows, Linux and macOS on both Python versions.
[Contributor checks](CONTRIBUTING.md#2-run-the-checks-before-every-pull-request)

### Optional skills

The repository provides the shared rules and prompt library above. The
following optional host skills were present under `~/.agents/skills/` at
handover. Other clients can use them when their local skill catalogs expose
the same files. The repository instructions work on their own.

- `systematic-debugging/SKILL.md` and `code-review-skill/SKILL.md` for investigation and review.
- `gravitas-python/SKILL.md` and `bd-clean-code-writing/SKILL.md` for Python and code quality.
- `performance-optimization/SKILL.md` for approved performance work.

### Verified baseline and remaining work

- Release CI passed **8/8** post-merge checks and the Linux suite passed **302 tests with zero skips**. Phase 3 passed **16/16** push and pull-request checks. Both published source archives matched **119/119** tracked files at the release tag. [Verification report](FINAL_VERIFICATION_REPORT.md#v1060-publication-verification)
- Linux loopback reached **95.00%** in the best matched milestone, **94.72%** in final stabilization and about **99–100%** through the middle of separate sustained profiles. All **82/82** stabilization transfers passed SHA-256. [Benchmark evidence](PERFORMANCE_BENCHMARK.md#phase-3-stabilization)
- Physical multi-uplink throughput and physical disk overhead remain unmeasured. Shared-capacity diagnostics are advisory and may be inconclusive. Real throughput depends on routing, server limits, path conditions and file size. Pending work includes physical validation and packaged builds. [Roadmap](ROADMAP.md)

The [agent rules](AGENTS.md) cover security, integrity, the review and repair
cycle, and Git approvals. Update `docs/performance-data.json` when accepting
new benchmark or verification evidence, regenerate the README summary and SVG
with `python scripts/render_performance.py`, and run the same command with
`--check`. Preserve the measured history and keep the release badge aligned
with the latest published release.

## Historical verification

## Cycle Summary

| Cycle | Scope | Status | Key Outcomes |
|---|---|---|---|
| **Cycle 1** | Environment, dependencies & CI repair | **COMPLETE (Local verified; push blocked on credentials)** | Created `.venv313` (Python 3.13.17, `PySide6 6.12.1`, `httpx 0.29.0`, `libtorrent 2.1.3`, `psutil 7.2.2`, `ruff 0.17.6`); restored truncated `tests/test_torrent.py` and v10 fixes from `052822c` while preserving `APP_VERSION="10.5"` and `Database.close()`; fixed Windows path normalization, SQLite test handle locks, loopback source-IP binding (`_effective_bind_ip`), and responsive table/dialog layouts; added Windows + Linux + macOS matrix to `.github/workflows/tests.yml`. |
| **Cycle 2** | Multi-connection & multi-network engine | **COMPLETE** | Added shared verified `SSLContext` reuse, `128 KB` unthrottled transfer buffers (`64 KB` when rate-limited), and `4 MB` merge buffers in `core/downloader.py`; preserved `.parts`/`.merge` atomic recovery and `RangeScheduler` invariants; benchmarked 6 multi-adapter scenarios with SHA-256 verification. |
| **Cycle 3** | Security & architecture | **COMPLETE** | Implemented `DestinationPolicy`, `SafeNetworkBackend` (DNS-rebinding defense at TCP boundary), `build_safe_http_client()` (`trust_env=False`, redirect validation, HTTPS->HTTP downgrade refusal), `redact_url()` for error/log sanitization, `allow_lan_downloads` setting (default `False`), and torrent/magnet path traversal + symlink/junction + `default_dont_download` gating in `core/torrent.py`. Added 5 regression tests in `tests/test_security_fixes.py`. |
| **Cycle 4** | Performance & cross-platform compatibility | **COMPLETE** | Profiled `MainWindow` startup (`1.460s` total offscreen); confirmed Python I/O pacing is network/disk-bound rather than CPU-bound (no Rust migration warranted); added `run_nexus.sh` for Linux/macOS with optional `libtorrent` fallback. |
| **Cycle 5** | Final review, verification & packaging | **COMPLETE** | Fixed headless magnet `status()` finalization and Windows dual-stack LSD peer/cache races in torrent tests; verified **259 / 259** tests, `ruff`, `pip check`, `compileall`, and isolated smoke test; generated reports. |
| **Cycle 6** | 5-trial baseline, scheduler/merge/GUI optimization & final verification | **COMPLETE** | Established 5-trial baseline across all 6 `bench_multinet.py` scenarios; tuned `RangeScheduler` and `Downloader` buffers; reduced idle GUI `update_metrics()` / `NetworkCombiner` repaints; verified **259 / 259** tests. |
| **Cycle 7 (Phases 7–12)** | Zero-merge positional-write engine, scheduler/stability tuning, security & architecture | **COMPLETE** | Implemented `Downloader._multi_zeromerge()` (`.part` + `.partmap` + `os.pwrite`/seeked handles + symlink/junction refusal + 1x disk-space check, keeping `_multi()` `.parts/` fallback); tuned scheduler/refresh parameters; declared `httpcore>=1.0,<2.0` & `httpx>=0.25,<1.0`; enforced loud `SafeNetworkBackend` attachment; added `expected_sha256` verification. |
| **Cycle 8 (Phases 13–19)** | Deterministic magnet adoption, zero-merge crash recovery, stability & CI matrix | **COMPLETE (Local 267/267 verified; pushed to GitHub; CI `lint` green, `linux`/`windows` partial)** | Fixed `TorrentManager._adopt()` awaiting async `remove_torrent()`, added `h.flush_cache()` on `SEEDING`, set `min_reconnect_time=2`, and isolated `enable_discovery=False` in torrent tests (`3/3` consecutive `tests.test_torrent` passes); added `test07d` (forced-kill crash recovery) and `test07e` (corrupt `.partmap` recovery); measured 250ms fixed-interval stability (`40+5`: `44.78 MB/s`, `CoV=2.6%`); fixed `FitTable.fit()` minimum column width (`24px`) & `NetworkTable.DROP_ORDER`; updated `.github/workflows/tests.yml` with `lint` (`ruff`) job, `timeout-minutes: 30`, and isolated `test_responsive` `HOME`; pushed `c726a2e` to `origin/improve/v10.5-autonomous-cycles`. |

## Cross-platform CI follow-up

- Commit `97474c7` resolved the main integration-suite failures on both Linux versions. Each Windows job had at most two failures, down from six per job. macOS reported three failures on Python 3.12 and five on Python 3.13, down from 43 and 42 failures and errors combined. Both Ruff checks passed. [Workflow run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48702629616)
- The follow-up tests both sides of the network header's measured width threshold, checks the torrent restore warning with a long path, verifies that the HTTP worker owns POSIX response closure, and checks offline torrent restore with the original session closed. The animation check drives the real timer's callback and verifies intermediate values and timer shutdown.
- Commit `304dc55` queues Start until a cancelled downloader releases its resources and sizes the Settings folder button from Qt's style. Linux and macOS passed. Windows showed the magnet's payload was incomplete when the app reported seeding, then matched its SHA-256 after the session closed. [Instrumented run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48706128678)
- Commit `bfb21ce` reserves completion for explicit libtorrent flush alerts. Windows and Linux passed. The remaining macOS failure came from sharing an HTTP request counter with older server handlers. [Matrix run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48706425337)
- Commit `613865f` isolated the connection counter and closed fixture listening sockets. All six platform jobs passed 274 tests each with zero skips in two consecutive attempts. Both Ruff checks passed in both attempts. [First matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48707816547/attempts/1) · [Second matrix](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48707816547/attempts/2)

## Final handover & GitHub Actions Node 24 modernization

- Recovered and verified Codex's three consecutive local `unittest` runs on `613865f` (`274` tests each, `0` failures, `0` skips: `659.887s`, `460.660s`, `525.785s`) and Python 3.12 focused verification (`13` tests, `10.506s`).
- Completed a 5-trial controlled loopback benchmark on `613865f` across all 6 `tests/bench_multinet.py` scenarios (`30/30` transfers passed SHA-256 verification; see [PERFORMANCE_BENCHMARK.md](PERFORMANCE_BENCHMARK.md)).
- Modernized `.github/workflows/tests.yml` and `.github/workflows/lint.yml` in commit `d09fdac` from `actions/checkout@v4` / `actions/setup-python@v5` to `actions/checkout@v5` / `actions/setup-python@v6` (Node.js 24), resolving Node.js 20 deprecation warnings.
- Verified hosted CI on `d09fdac`: standalone `lint` ([48715685230](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48715685230)) and all 7 jobs in the matrix workflow ([48715685229 attempt 2](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/48715685229/attempts/2)) passed (`windows 3.12/3.13`, `linux 3.12/3.13`, `macos 3.12/3.13`, `lint`). *(Note: attempt 1 of `48715685229` had one intermittent local-peer reconnect stall in `test_recheck_detects_corruption_and_missing_data` on `windows (3.12)`; attempt 2 passed.)*
- Audited branches: `origin/main` (`2cf91b3`) and `origin/nexus-fixed-upload` (`3ad8bda`) have `0` unique commits relative to `HEAD`, and `git merge-tree --write-tree origin/main HEAD` exits `0` with no conflicts.

## PR #3 reliability and audit follow-up

- Used the failing GitHub job log and fault injection to reproduce the one-shot torrent fixture's stalled repair. The fixture now reconnects to a fresh loopback seeder after checking, retries within the existing deadline and verifies the repaired file's SHA-256. The runtime torrent engine and throughput assertions are unchanged.
- Audited both local runtime dependency sets with an isolated `pip-audit`. Raised the Certifi floor in response to one upstream advisory and rescanned the updated Python 3.12 environment. The verification report records scope and limitations.
- Updated installation, testing, troubleshooting and unreleased notes. Graphed the six recorded simulated benchmark medians and corrected the cumulative Windows write I/O label after a separate file/socket probe.
- Passed 10 focused repeats, all 61 torrent tests, and all 274 local tests on each of Windows Python 3.12.10 and 3.13.17. Both full suites included forced-kill and damaged-partmap recovery.
- The first hosted workflows for `b38cc62` uncovered a persistent Windows repair stall and one macOS timing outlier. An additional local run reproduced an independent responsive-fixture race. The follow-up separates loopback peer entries by endpoint, applies the existing performance limit across three independent pairs and drains the real scan worker before installing layout fixtures. See the [verification report](FINAL_VERIFICATION_REPORT.md) for the per-job evidence.
- The second hosted round for `fdbe4de` exposed the same port assumption across multiple torrent tests. The shared test seeder now uses an OS-selected loopback port and verifies readiness. Torrent-flow teardown cancels unfinished previews and waits for the shared session to empty.


## Linux handover & PR #3 baseline merge (`ff06abb` → `f4dbe4f`)

- Commit `ff06abb` passed all **16 / 16** GitHub Actions checks (both `push` and `pull_request` `lint`/`ruff` and `tests` across `linux`, `windows`, and `macos` on Python `3.12` and `3.13`).
- PR #3 was merged into `main` at `f4dbe4f` on `2026-12-12T10:05:34Z`.
- Verified the merged baseline on Arch Linux in an isolated Python `3.13.18` virtual environment (`QT_QPA_PLATFORM=offscreen`): `ruff check .`, `uv pip check`, `compileall`, `tests.test_responsive` (`6 / 6` in `14.866s`), and the 15-module `unittest` suite (`268 / 268` in `405.594s`) — **274 / 274 passing, 0 failures, 0 skips**.
- Resolved the 89-file Windows-to-Linux CRLF/index-stat mismatch cleanly with zero content changes, and updated `README.md`, `TROUBLESHOOTING.md`, `CONTRIBUTING.md`, `SECURITY.md`, and handover documentation on a dedicated documentation branch (`docs/v10.5-linux-and-community-guides`).

## Phase 3 release preparation

PR #7 merged the HTTP scheduling work at `58f9b16`. All eight post-merge
checks passed. v10.6.0 includes the v10.5.1 licensing corrections and was
published as the latest stable release on December 13, 2026.

Stabilization invalidates a passive capacity reference when its adapter
leaves the worker plan. The new regression covers a quick rejoin. The
six-path follow-up retained the previous startup read size. See the
[stabilization measurements](PERFORMANCE_BENCHMARK.md#phase-3-stabilization)
for the performance tradeoffs and remaining diagnostic uncertainty.

PR #8 set `APP_VERSION` and recorded the changelog through the protected
pull request workflow. The release tag points to `0f6b88d`. Both GitHub
source archives match all 119 tracked files at that commit, including the
license, third-party notices, changelog and version. The public release page
and both download links were verified after publication.
[v10.6.0 release](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.6.0)

The README dashboard reads its published figures from
[`docs/performance-data.json`](docs/performance-data.json). Update that record
when accepting a new measured result or verified test or release count. Run
`python scripts/render_performance.py` to regenerate the affected README
summary and SVG. Use `--check` to verify the generated files. The benchmark
report retains the workloads, historical data and comparison methodology.
