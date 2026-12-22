# Development Progress — Nexus Downloader

## Current development checkpoint

### v10.8.0 beta.2 PR #15 CI fix — NetworkCombiner font-metric layout

- PR #15 (`58229e5`) failed `test_combiner_paint_keeps_compact_labels_and_chart_separate`
  on Linux CI (3.12/3.13) + Linux packaging (`ubuntu-22.04`) because
  `('WideWideWideWireles…', '7.25 GB/s')` overlapped (`sy = y + name_height` left
  0 px gap while `QFontMetrics.boundingRect()` under `AlignVCenter` exceeded
  `height()` by 2 px; reproduced locally on `Sans Serif`, `Noto Sans`,
  `Liberation Sans` at 15pt/22pt and `DejaVu Sans` at 10pt), and on Windows CI
  (3.12/3.13) because readout labels were elided at `center_x = int(w * 0.48)`
  (`readout_width = 297 px`). macOS 3.12/3.13 and `packages (macos-15, ARM64)`
  were cancelled with empty `steps: []`; `packages (windows-2022)` and
  `packages (macos-15-intel)` passed.
- Fixed in `gui/theme.py` (`NetworkCombiner.paintEvent`): measure line heights
  with `max(lineSpacing, height, boundingRect)` including elided adapter names
  and `"Ag…—"`, add font-metric vertical gaps (`label_gap`, `row_gap`,
  `readout_gap`), and shift `center_x` left only when
  `default_readout_width < wanted_width`. Added regression coverage in
  `tests/test_responsive.py` across available font families, 10–22 pt sizes,
  and a wide-font readout check.

### v10.8.0 beta.2 candidate — N108-18 final integration

- Codex reached its usage limit during beta.2 integration; primary worker
  handover passed to OpenCode (Muse Ember 1.1 Free) on branch
  `opencode/v10.8.0-local` from exact clean `27832fb`. The earlier Settings
  branch/commit (`72a225b`, cherry-picked upstream as `04467fe`) and the
  Codex worktree are preserved untouched. No remote changes, tags, archives
  or releases were made.
- The two full-discovery failures open at `27832fb` were root-caused in
  exact top-level discovery order (dotted `tests.` invocation can import a
  second `test_nexus` module instance and is not the discovery mode):
  1. *Queue:* `closeEvent` never stopped the 1s UI/net timers and `_ui_tick`
     had no shutdown guard, so a closed second MainWindow sharing the DB
     (restart-simulation `win2` in `GuiTests.test12`) autostarted queued rows
     on the dead window while the live window's table never showed
     DOWNLOADING. Fixed in `f276962` (stop timers on close + `_ui_tick`
     guard) with a `GuiTests` regression; leaked modal `ConflictDialog`s in
     `test_torrent_flow` and the dual-instance import in
     `test_security_fixes` were also cleaned up there.
  2. *Delete:* `NewDownloadDialog.__init__` scheduled
     `QTimer.singleShot(0, _bring_to_front)` and `_bring_to_front` called
     `showNormal()` unconditionally, so a dialog constructed only for
     inspection popped up ApplicationModal on the next tick and blocked the
     main window's Delete `QShortcut` (focus/selection healthy, dispatch
     never reached `delete_selected`; Enter still worked via direct
     `keyPressEvent`). Fixed in follow-up `9c91380` by guarding
     `_bring_to_front` on visibility, with a `ConnectionSettings`
     regression. No timeouts were increased and no assertions weakened.
- Evidence on the fixed tree (Python 3.12.16 `.venv312`, isolated HOME/XDG,
  `QT_QPA_PLATFORM=offscreen`, loopback fixtures):
  `f276962`: discovery 367 tests, 1 failure (Delete, above).
  `9c91380`: discovery **368 tests OK in 458.165 s, zero skips**; Ruff
  0.17.8 (private `/tmp` wheel, SHA-256 verified against PyPI metadata)
  `ruff check .` clean; packaging smoke from source passed (window/icon,
  libtorrent init, cert store, adapters, theme persistence, SQLite,
  loopback HTTP fixture and torrent transfer; the HTTPS fixture directory
  was not supplied for this run, so `https_loopback` is inherited from the
  beta.2 smoke at `27832fb`, not re-earned here). `git diff --check` clean.
- Reviews: `f276962` was reviewed cleanly by Antigravity (N108-21) and a
  fresh Claude session (N108-24). The `f276962..9c91380` delta was then
  independently reviewed cleanly by Claude (N108-26) and Antigravity
  (N108-27), supplementing their earlier cumulative clean reviews through
  `f276962`; no remaining source blocker is known. With discovery green on
  `9c91380` and this checkpoint committed, clean local source archives
  (`Nexus-Downloder-v10.8.0-Source.zip` / `.tar.gz` + `SHA256SUMS.txt`) were
  prepared from the exact final local commit for handoff. This is local
  candidate evidence only: no push, tag, release or hosted CI, and the
  packaging gates below remain open.
- Evidence-loss limits: the beta.1 harness/raw samples under
  `/tmp/n108-beta1.BraQn9rR` and Codex's temporary Ruff were unavailable
  after resumption; the beta.1 matched before/after summary below is
  carried forward from the recorded checkpoint text (see
  `PERFORMANCE_BENCHMARK.md`), and Ruff 0.17.8 was restored only into a
  private `/tmp` directory from the official PyPI wheel (hash-verified, no
  environment or dependency changes).
- Inherited gates unchanged: Qt corresponding source, AppImage static
  sources, Windows CRT redistribution rights, CPython embedded-dependency
  audit, macOS libtorrent OpenSSL advisories, signing/notarization — see
  `docs/PACKAGING.md`. Physical adapter/throughput and Windows/macOS
  native rendering remain unverified locally.

### v10.8.0 beta.2 — N108-15 local candidate

- App and Arch recipe metadata identify 10.8.0. The README and changelog mark
  beta.2 as a development candidate pending independent review and retain the
  published release history and packaging gates. (That status was superseded
  by the N108-18 final-integration section above.)
- The existing packaging smoke ran from source on Linux with Qt offscreen,
  a disposable profile, adapter probes stubbed, and torrent discovery
  disabled. HTTP payload integrity, trusted and untrusted HTTPS, and local
  torrent transfer passed. Windows and macOS evidence remains historical
  at `b561fb4`. [Platform packaging evidence](docs/PACKAGING.md#optimization-and-distribution-review)
- Offline dependency consistency passed for 15 packages. The earlier
  pip-audit 2.10.1 check reported zero known advisories for 15 installed
  packages and 14 locked packaging packages. Native libraries were outside
  that audit. Dashboard and Python compilation checks passed. The verified
  temporary Ruff binary passed on beta.1 before the interruption and was
  unavailable for the final candidate check after resumption.
- Isolated Python 3.12.16 discovery ran 366 tests in 468.267 s with
  two failures and zero skips. The queue fixture reached both held endpoints
  but did not observe both rows downloading within the existing bound.
  The keyboard test verified Enter but Delete did not remove its row.
  Both passed when rerun together in isolation (2 tests, 3.361 s).
  Their full-suite interaction remains unresolved, so the release gate is open.
- The beta.1 measurement summary survived the interruption in this checkpoint.
  The original temporary harness and sample paths were unavailable after
  resumption.

### v10.8.0 beta.1 — N108-11 GUI animation

- Review findings RM-1, RM-2 and RM-3 were reproduced against alpha.3 before
  source edits. Five focused tests cover idle and visible torrent progress,
  clipping and scrolling, both motion preferences, concurrent row growth,
  and the combiner's immediate response to preference changes. The initial
  four tests reproduced seven failing assertions.
- The focused beta.1 integration rerun passed 70 tests in 45.929 s with zero skips. The first broader run reported a queue-promotion timeout. The rerun included the queue fixture and did not reproduce it.
- The 40 ms torrent timer runs only when a visible downloading bar has
  enough fill to animate. Visibility, scroll position, row removal, progress
  and appearance changes resync it. Reduced motion also suppresses shimmer,
  skips new download-row growth, settles in-flight growth and resyncs the
  Networks combiner without waiting for metrics.
- Matched beta.1 trials used the same Arch Linux, Python 3.12.16, Qt 6.12.1
  offscreen backend, temporary profiles, empty adapter fixture and capped
  8 MB loopback workload as alpha.1. Five trials per workload and revision.
  The repeating 50 ms diagnostic callbacks were timed separately with Qt
  thread CPU accounting. Driver CPU was 0.0059–0.0078 s per five trials.

| Metric, median [min–max] | Idle before | Idle after | Active before | Active after |
|---|---:|---:|---:|---:|
| 40 ms progress callbacks | 99 [97–101] | 0 [0–0] | 101 [101–102] | 0 [0–0] |
| Harness entry to first callback, ms | 365.0 [354.9–395.6] | 352.8 [351.2–368.4] | 373.1 [366.5–388.0] | 372.2 [365.7–397.8] |
| Process CPU, % of one core | 2.22 [2.13–2.47] | 1.42 [1.32–1.48] | 15.19 [11.43–16.37] | 15.53 [14.96–15.74] |
| CPU less measured diagnostic callbacks, % of one core | 1.71 [1.62–1.90] | 0.99 [0.92–1.07] | 14.48 [10.92–15.65] | 14.89 [14.37–15.08] |
| End RSS, MiB | 128.97 [128.87–129.01] | 128.99 [128.86–129.14] | 145.37 [145.26–145.47] | 145.27 [145.22–145.34] |
| 50 ms heartbeat p95, ms | 50.66 [50.42–51.94] | 50.66 [50.60–52.53] | 50.94 [50.84–52.04] | 51.17 [50.85–53.08] |
| Sampled process threads, overall range | 6 | 6 | 7–24 | 7–24 |
| Fixture payload rate, MB/s | — | — | 1.976 [1.957–1.983] | 1.964 [1.953–1.979] |

All ten active payloads matched SHA-256. Active process CPU includes the
in-process fixture server. The 1 s update and 2 s scan callbacks retained
their intervals. The sample establishes reduced idle work. Cold startup,
native frame latency, active torrent throughput and physical adapter rates
remain unmeasured. Startup, RSS and active samples supplied no independent
optimization target. Private harness and raw results:
`/tmp/n108-beta1.BraQn9rR/gui_baseline.py` and sibling `before-*.txt` /
`after-*.txt`. Run the harness from the checkout as `python gui_baseline.py
idle 5` and `python gui_baseline.py active 5` using the absolute harness path.

### v10.8.0 alpha.3 — N108-09 Settings and combiner integration

- Settings commit `72a225bd` was cherry-picked locally as `04467fe`. Folder
  validation focuses the failing field on its owning page. The focused checked
  swatch now keeps the selection color and uses the thicker focus border.
  The regression captured actual focus styles and drawn border pixels in
  both themes. The large-font fixture exceeds the original 780×560 floor.
- The combiner now measures and elides adapter labels in separate rows,
  reserves distinct HTTP, torrent and unattributed readout lines, and shows a
  chart only when the measured readout also fits. Its accessible description
  and metric attribution are preserved.
- N108-14 bounded the queue fixture's release wait and guarantees that held
  handlers are released before server shutdown even if job cleanup fails.
  Fault injection reproduced the missing wait bound and verifies timeout and
  cleanup behavior. Queue promotion is judged by state, transferred bytes
  and completion integrity instead of an incidental partial-file name.
- Python 3.12.16 isolated integration passed 125 tests in 129.175 s. A focused
  queue and Settings rerun passed 12 tests in 2.724 s. At 980 logical pixels,
  both themes passed 18 offscreen tests each at 125% and 150%, including
  combiner paint geometry and narrow-chart omission. The compact combiner
  test also passed on local Linux Wayland at each scale. Windows and macOS
  native rendering remain unverified locally. Ruff 0.17.8 and
  `git diff --check` passed.
- Antigravity N108-16 and Kiro N108-17 reviewed the immutable
  `04467fe46f01e33a05bc14410c3d9e0d89b22d97..46261df10bed23159bb2f87322171e4fa2f521ad`
  range independently, using the integration test evidence. Both reported no
  actionable issues in swatch focus/selection, combiner geometry and
  accessible data, or bounded queue-fixture cleanup. This review applies to
  that alpha.3 range. Beta and final integration reviews remain open.

### v10.8.0 alpha.3 — N108-08 queue and progress

- Devin's queue-flow regression was cherry-picked as `fbad9f6`. In the
  existing Python 3.12.16 environment with isolated offscreen Qt and loopback,
  `python -m unittest -v tests.test_queue_flow` passed in 2.736 s. The third
  row stays queued at a two-download cap, then starts after a held transfer
  completes and its payload matches SHA-256.
- A download with no known total displays **Unknown** in Progress. A reported
  total restores the percentage, and completed rows show 100% even for an
  empty file. The visible text is also carried by the table item. Unknown values
  sort below numeric progress in ascending order.
- Menu and Shift+F10 open the existing actions menu at the current visible
  row without changing selection. Enter and Delete retain their existing
  actions. The focused cell gets a theme-aware outline in both themes.
- Three GUI regressions reproduced four failing assertions before the changes.
  Offscreen tests verify menu activation, focus pixels, long-name behavior,
  compact columns and progress state changes. They exercise rendered Qt
  behavior with fixture snapshots. Native keyboard delivery, assistive
  technology and screen-reader announcements remain unmeasured.
- With the same isolated setup, the alpha.1 GUI command plus
  `tests.test_queue_flow` passed 72 tests in 63.831 s. The regression,
  integrity, distribution and collection command passed 92 tests in
  80.410 s. Both runs had zero skips. An early keyboard test stalled in a
  real popup. The revised test drives the popup with Enter and closes it from
  a Qt callback. The stalled test was stopped by verified PID. Performance
  dashboard validation and `git diff --check` passed.

### v10.8.0 alpha.2 — N108-03 reduced motion

- Download progress and dialog fades now use the same motion policy as the
  network combiner. Reduced motion and disabled animations both display the
  latest progress immediately and skip dialog fades. Changing either setting
  during an animation settles pending progress and restores dialog opacity as
  part of applying the preference, without waiting for another download event.
- Before the fix, five new appearance tests reproduced nine failing assertions
  across immediate progress, timer-driven progress, live preference changes
  and dialog opacity. The normal animation and queue paths retain their
  existing coverage.
- With the alpha.1 Python/Qt environment, isolated offscreen settings and
  loopback fixtures, the same GUI command below passed 67 tests in 55.631 s.
  The regression, integrity, distribution and collection command passed
  92 tests in 82.092 s. Both runs had zero skips. The first combined GUI run
  exposed a fixture that read the wrong row after sorting. The corrected
  fixture passed the combined rerun. Changed Python files compiled and
  `git diff --check` passed.

### v10.8.0 alpha.1 — N108-01 local baseline

- Isolated branch `codex/v10.8.0-local` starts at
  `6df3ed6f8b4a3dc5e4473869200c255f4000ae88`, the local `origin/main`
  ref and PR #14 merge. Tree `ae797188416cc912655f62132d36b567fa78a748`
  also matches the clean primary checkout at `c1fca67`. The v10.7.0 release
  is published at the older tag commit `028b6a3`. The [packaging review](docs/PACKAGING.md#optimization-and-distribution-review)
  records publication separately from CRT provenance, redistribution rights,
  corresponding source, native dependency review and publisher signing.
- The original `Nexus-Latest-2026-12-20_215951.tar.gz` passed `gzip -t`.
  All 154 regular members matched baseline Git blobs, including docs, manifests,
  tests and assets. Eighteen members differed in executable mode. A Git archive
  replacement passed the same blob and mode checks and is registered locally as
  `Nexus-v10.8.0-alpha.1-baseline-source.tar.gz`. Its SHA-256 is
  `8f7df652394eb238ab8ed7b3a6dd05c59ebbf0a57a08e138ef923e57a0ba57ab`.
  Checks streamed members without extraction and screened paths, member types,
  ignored environments/builds/caches, local configuration names, binary/data
  artifact names and common credential signatures. Classifiers are heuristic.
  The original archive SHA-256 is
  `1faead269b272a565366cbd86ed1c038d8cf2af041bb27a41d4e3546695d6b0e`.
- Existing primary `.venv312` (Python 3.12.16, Qt 6.12.1), fresh HOME/XDG,
  offscreen Qt and loopback fixtures. `python -m unittest tests.test_ui
  tests.test_layout tests.test_responsive tests.test_appearance
  tests.test_network_buttons` passed 62 tests in 48.961 s.
  `python -m unittest tests.test_regressions tests.test_integrity
  tests.test_distribution tests.test_collection_guard` passed 92 tests in
  80.462 s. Zero skips in both runs. The sandboxed attempts reported 14 GUI
  and 53 regression errors from denied socket creation. Loopback-enabled
  reruns passed. The offline dependency check verified 15 packages. Ruff was
  unavailable in the selected environment.

**Offscreen GUI baseline**

Run the private harness from the checkout with the same Python interpreter.
It creates a fresh HOME and XDG directories for every child and replaces live
adapter probes with an empty fixture. Five serial samples per workload on Arch
Linux x86_64, kernel 6.18.67-1-lts, Intel Core i5-12450H. Values are median
[minimum–maximum].

```sh
n108_python=/home/samurai/My-Project/Nexsus-Downloder/.venv312/bin/python
UV_OFFLINE=1 UV_NO_CACHE=1 uv pip check --python "$n108_python"
"$n108_python" /tmp/n108-alpha1.3YVgwhZJ/gui_baseline.py idle 5
"$n108_python" /tmp/n108-alpha1.3YVgwhZJ/gui_baseline.py active 5
```

| Metric | Empty Downloads page | One loopback HTTP transfer |
|---|---:|---:|
| Harness entry to first Qt callback after show, ms | 363.0 [355.0–390.5] | 371.8 [370.1–391.9] |
| Process CPU, % of one logical core | 1.94 [1.69–2.13] | 13.15 [12.61–13.90] |
| End-of-sample RSS, MiB | 129.00 [128.82–129.02] | 145.30 [145.14–145.33] |
| Sampled process threads, overall range | 6–7 | 7–24 |
| 50 ms heartbeat p95, ms | 51.85 [50.93–52.01] | 50.98 [50.91–52.37] |
| 40 ms progress timer calls | 102 [101–104] | 102 [101–102] |
| 1 s UI/torrent tick and 2 s scan tick calls | 3 and 1 | 4 and 2 |
| Fixture payload throughput, MB/s | — | 1.961 [1.953–1.968] |

Idle observation ran about four seconds. Active throughput covers 8 MB from the
existing `tests.netsim.Sim` capped at 2 MB/s, from job start to the Qt observer
seeing persisted completion. All five payloads matched SHA-256. Active process
metrics include fixture server threads, and active startup includes fixture
setup. The heartbeat measures event-loop scheduling. Native first paint, input
latency, screen reader behavior, active torrent animation, physical adapter
participation and physical throughput remain unmeasured. The eight 1440×880
dark/light baseline PNGs are in `/tmp/n108-alpha1.3YVgwhZJ/before/`.

**GUI paths and next increments**

1. **Layout and appearance:** keep `gui/main_window.py`, `gui/download_table.py`
   and `gui/theme.py` changes focused on existing controls. Use responsive,
   layout and appearance tests. Preserve keyboard focus, legible status text
   and both themes at 980 px and wider.
2. **Queue and settings:** trace queue admission and the existing
   `SettingsDialog` save path before changing `gui/main_window.py` or
   `gui/settings_dialog.py`. Extend UI/regression coverage for each changed
   transition. Preserve restored rows, sorting/filtering, limits, cancel and
   live appearance changes while a fixture transfer runs. Keep settings and
   SQLite compatibility.
3. **Measured GUI work:** `MainWindow` builds widgets and restores SQLite state
   before show. Worker notifications reach Qt slots via `download_update` and
   `network_update`. The GUI tick admits queued jobs and refreshes metrics,
   while torrent polling persists a shared status snapshot. Check the 40 ms
   torrent progress timer first. Tie its activity to visible animation and
   reduced motion, with regression coverage for the measured idle callbacks.
   Re-run identical idle and active workloads and keep a change only if it
   removes avoidable callbacks while preserving active progress and completion.

### Prior checkpoints

- GUI test windows use a fixture for background adapter scans.
  Adapter and manual-scan tests keep their own fixtures and assertions.
  This removes the dependency on public connectivity probes during GUI test setup.
- The torrent status refresh shares one backend snapshot between the table and
  database. A deterministic regression covers the transition to Seeding while
  the existing loopback lifecycle test still checks saved completion and SHA-256.

- v10.7.0 packaging merged in [PR #14](https://github.com/byt3sh4d0w/Nexsus-Downloder/pull/14). The published release tag points to `028b6a3`. Later build `b561fb4` passed all platform packaging, regression and lint jobs. The Linux packaging lock ran 330 regressions plus nine responsive-layout tests. An earlier Apple Silicon job at `250d0d5` was cancelled by runner capacity and passed on retry. OpenSSL attribution covers PBS CPython and the macOS libtorrent wheel. The [packaging review](docs/PACKAGING.md#optimization-and-distribution-review) tracks system CRT exclusion, QtCore loading and source and redistribution gates. [Verified packaging run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50240294605)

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
- The v10.6.1 stable release is at `67985f6`. All 16 CI checks passed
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
