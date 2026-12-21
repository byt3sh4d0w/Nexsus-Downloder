<div align="center">

<img src="assets/logo.png" alt="Nexus Downloader logo" width="96">

# Nexus Downloader

**A resumable desktop download manager for Windows, Linux and macOS, with multi-connection HTTP/HTTPS, optional multi-network downloads and BitTorrent.**

[![Stable source release v10.6.1](https://img.shields.io/badge/stable-v10.6.1-ff9a3c)](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.6.1) ![Main CI](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/workflows/tests.yml/badge.svg?branch=main) ![Main lint](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/workflows/lint.yml/badge.svg?branch=main) ![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-3776ab) ![OS](https://img.shields.io/badge/OS-Windows%20%7C%20Linux%20%7C%20macOS-555555) [![MIT license](https://img.shields.io/badge/license-MIT-2fd39a)](LICENSE)

[Install](#installation) · [Quick Start](#usage-guide) · [Releases](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases) · [How it works](#how-nexus-downloader-works) · [Security](#security-and-privacy) · [Tests](#testing-and-quality)

<img src="docs/assets/downloads-active.png" alt="Nexus Downloader main window with two active downloads, one completed download, progress bars, speed and ETA" width="860">

</div>

> GitHub Actions tests Python 3.12 and 3.13 on Windows, Linux and macOS. The gallery was captured on Linux, including native Wayland captures of the Networks page. See the [verification report](FINAL_VERIFICATION_REPORT.md) for results and platform limits.

## About the project

**v10.6.1** is a published stable source release for Windows, Linux and macOS. It improves the Networks page layout, adapter discovery and connection status. [Release notes and source downloads](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.6.1)

The tagged release passed 312 regression tests with zero skips on hosted Linux. Live Wi-Fi was verified on Arch Linux. USB tethering was tested with fixtures. Physical USB tethering remains unverified. [Changelog](CHANGELOG.md)

Nexus Downloader is a Python desktop application for people who download large files and want more control than a browser gives them: pausing and resuming, several connections per file, a clear queue, and a view of what each network adapter is doing. It also manages torrents in the same window.

Its main strengths, all present in the source:

- **Safe by construction for the common cases:** certificates are always verified, HTTPS links are never followed onto plain HTTP, remote file names are reduced to one safe path component, and a file only receives its final name once it is complete.
- **Real resume:** part files are reused only when the range layout and the remote file version still match.
- **Optional multi-network downloading:** different adapters can fetch byte ranges of the same file (see the limits below).
- **No hidden services:** no account, no update check, no analytics.

## Project achievements

<!-- performance-summary:start -->
The best matched optimization milestone reached **95.00% mean simulated utilization** across six scenario medians, up from **92.99%** in the matched control. The final stabilization repeat averaged **94.72%**. Separate sustained tests reached about **99–100%** of the simulated caps through the middle of the payload.

All **36** transfers in the original matched comparison and **82/82** subsequent stabilization transfers passed SHA-256. Phase 3 passed **302 regression tests** with zero skips and **16/16 hosted checks** across its push and pull-request workflows. Both v10.6.0 source archives matched **119/119 tracked files** at the release commit. [Benchmark report](PERFORMANCE_BENCHMARK.md#phase-3-stabilization) · [Verification report](FINAL_VERIFICATION_REPORT.md#v1060-publication-verification)
<!-- performance-summary:end -->

- The HTTP engine splits active ranges, sizes pending ranges before requests, samples short responses earlier, and reallocates workers within the configured connection budget.
- Zero-merge positional writes and recoverable checkpoints protect resumable downloads. Shared-capacity diagnostics are advisory and may be inconclusive.
- Physical multi-uplink throughput and physical disk overhead remain unmeasured. Results depend on the network, server limits, OS routing and file size.
- The stable release ships Python source for Windows, Linux and macOS. The original application code is available under the MIT license.

## Features

**Download management**
- Add by URL, paste or drag-and-drop; search, filter (All / Active / Queued / Paused / Completed / Failed / Cancelled).
- Pause, resume, cancel, retry; duplicate-link detection; rename / overwrite / cancel on name conflicts.
- Downloads to start automatically, "at once" limit (1–16), default connections per download (up to 32).

**HTTP / HTTPS**
- TLS verification on, redirect limit of 10, timeouts and bounded retries (both configurable), optional per-download speed limit.
- Real file name taken from `Content-Disposition` or the URL; `Content-MD5` verified when the server sends it.

**Multi-connection downloading**
- For servers that support byte ranges, workers draw from a shared queue and write at their offsets in a staging file. The planner uses 384 KiB–16 MiB chunks, which workers can subdivide. Nexus checks the file before publishing it and can still resume older downloads stored as separate part files.
- If a server's range answers cannot be trusted, the download falls back to one sequential stream. The engine validates `206` and `Content-Range` and sends `If-Range` when it has a remote validator to avoid mixing file versions.

**Multi-network**
- Adapters are listed with link, internet state, latency and receive rate; each can be enabled or disabled for Nexus (this only affects Nexus, never Windows).
- Workers are bound to an adapter's local IP; a scheduler gives ranges to the adapters that are actually finishing them faster.

**Torrent and magnet**
- libtorrent engine: magnet preview (metadata only, nothing written), file selection and priorities, renames, force-recheck, resume data, rate limits and listen port. Optional: the app runs without libtorrent and the Torrents tab says so.

**Resume and recovery**
- Partial files survive restarts; downloads that were running come back paused. A damaged database is quarantined and replaced instead of crashing the app.
- **Remove from list** keeps the finished file and clears Nexus temporary files. **Delete downloaded files** also removes the finished file. Failed temporary-file cleanup can be retried at startup.

**Progress, speed and ETA**
- Per-download progress, speed, ETA and elapsed time, plus total speed; History page for completed downloads.

**Network monitoring**
- Networks page with per-adapter state, a throughput graph, and inline feedback for **Refresh** and **Test internet**. Connected, usable adapters appear by default. **Show all adapters** includes diagnostic interfaces.

**Appearance and settings**
- Dark (default), Light and System themes, accent colour, reduced motion; settings are saved in `settings.json`.

### Feature comparison

| Capability | Typical browser downloader | Nexus Downloader |
|---|---|---|
| Multi-connection byte-range transfer | Single stream | Up to 32 workers, shared range queue, zero-merge positional `.part` writes |
| Multi-network aggregation | Single OS default route | Optional per-adapter source-IP binding with adaptive scheduler |
| Crash & corrupt-DB recovery | Often loses state or restarts | `.partmap` atomic resume, SQLite corruption quarantine, startup temp cleanup |
| BitTorrent & magnet links | Not built in | Integrated `libtorrent` engine with magnet metadata preview & file priorities |
| Security & link hygiene | Varies by browser | TLS verified, HTTPS→HTTP downgrade refusal, filename & path-traversal guards |

## Visual product gallery

| | |
|---|---|
| <img src="docs/assets/downloads-active.png" alt="Downloads page with active downloads in the dark theme" width="420"><br>**Active downloads** | <img src="docs/assets/downloads-completed.png" alt="Downloads page after all downloads completed" width="420"><br>**Completed downloads** |
| <img src="docs/assets/add-download-dialog.png" alt="Add Download dialog with URL, file name, folder and connections" width="420"><br>**Add Download** | <img src="docs/assets/history.png" alt="History page listing completed downloads" width="420"><br>**History** |
| <img src="docs/assets/networks.png" alt="Networks page with multiple example adapters, complete status badges, the throughput diagram and Show all adapters" width="420"><br>**Networks** (simulated adapter fixture) | <img src="docs/assets/torrents.png" alt="Empty Torrents page with an Add Torrent button" width="420"><br>**Torrents** (empty state) |
| <img src="docs/assets/settings.png" alt="Settings dialog, General section" width="420"><br>**Settings** | <img src="docs/assets/downloads-light.png" alt="Downloads page in the light theme" width="420"><br>**Light theme** |

Short capture of three downloads running against a local test server (real application, not an edit): ![Animation of three downloads progressing and completing](docs/assets/download-demo.gif)

Higher-quality version: [`docs/assets/project-demo.mp4`](docs/assets/project-demo.mp4). An interactive step-through of the download lifecycle and the trust boundaries: [`docs/visual-workflow/index.html`](docs/visual-workflow/index.html) (open it in a browser; it is a static page).

Download screenshots use a throttled local test server. The Networks screenshots use adapter fixtures. In the [compact Arch Linux view](docs/assets/networks-compact.png), visible headings remain readable and the Network tooltip contains the values from hidden columns. Physical multi-uplink operation and a torrent capture with live peers remain unverified.

## How Nexus Downloader works

```mermaid
flowchart TD
  A[User pastes URL] --> B{validate_download_url<br/>http/https only, host present,<br/>no user:pass, no whitespace}
  B -- invalid --> X[Dialog shows reason]
  B -- ok --> C[Background HEAD / 1-byte GET<br/>to learn the real file name]
  C --> D[safe_filename<br/>strip separators, bidi, reserved names]
  D --> E{Destination taken?}
  E -- yes --> F[Conflict dialog: rename / overwrite / cancel]
  E -- no --> G[Row saved in SQLite, status QUEUED]
  F --> G
  G --> H[Downloader thread: probe size, ranges, ETag]
  H --> I{Ranges supported<br/>and file larger than 512 KiB?}
  I -- yes --> J[Split into 0.5-16 MiB ranges<br/>workers claim from one queue]
  I -- no --> K[One sequential stream to .part]
  J --> L[Write each range at its offset in .part]
  L --> N[Check the staged size and any available digests]
  K --> N
  N --> O{Checks pass?}
  O -- no --> P[Report error and keep final path unpublished]
  O -- yes --> Q[Publish atomically, mark COMPLETED]
```

Download workers send progress to the Qt interface. Pause suspends the transfer. Stop interrupts live HTTP responses and a queued restart waits for the old worker to exit. The default range engine stores resume state in `.partmap` alongside `.part`. The older `.parts` layout remains readable for compatible partial downloads.

![Architecture overview showing GUI, engines, local storage and internet](docs/assets/architecture.png)

## Multi-network architecture

1. **Discovery.** Nexus uses OS link state and addresses, supplements interface type with Qt metadata, and reads carrier and device data on Linux. By default it lists connected adapters with usable IPv4 addresses and includes adapters disabled in Nexus. Loopback, inactive and infrastructure-only interfaces are available under **Show all adapters**.
2. **Selection.** Source-bound TCP probes use two endpoints. A failed probe leaves link state intact and shows **Unverified**. A briefly unverified adapter stays eligible if it passed recently. Enabled, eligible adapters can participate in HTTP aggregation. Bluetooth remains excluded, and optional virtual paths start disabled.
3. **Binding.** Each worker's `httpx` client uses `local_address=<adapter IP>`. There is no silent fallback to the default route for a chosen adapter, and environment proxies are bypassed for these requests so they cannot collapse onto one route.
4. **Scheduling.** `core/scheduler.py` keeps one queue of ranges. A worker may claim a range unless it would finish far later than the whole job should; an adapter that fails twice in a row is suspended with a growing cool-down; a worker hands a range back if another adapter is more than twice as fast.
5. **Metrics.** The Combiner view shows HTTP throughput, torrent throughput and unattributed traffic separately; an adapter nobody measures shows "—", not 0.
6. **Failure handling.** Per-range retries are bounded (6 attempts); the whole download fails only after that.

**Limits to understand.** This is application-level aggregation, not a bonded network adapter. The Networks table's *Speed* is the **whole interface's receive traffic**, including other programs; the Downloads page shows **Nexus's** transfer speed. Two adapters help only if they are independent paths to the server (two uplinks, not two links to the same router), the server must allow ranges, and on Windows a source-IP bind does not strictly force which NIC is used. Multi-network behaviour was measured only on a loopback simulator, **not on real Wi-Fi + tethering hardware**.

### Testing multiple adapters

Use two independent uplinks on Windows and download the same large file with each adapter alone, then with both enabled. Compare completion times and the app’s per-adapter contribution. During a combined transfer, disconnect one adapter to check that the job can continue on the other. Compare the finished file’s SHA-256 with a trusted reference using `Get-FileHash`.

Run the loopback benchmark with `python tests/bench_multinet.py 3` or the scheduler tests with `python -m unittest tests.test_multinet`. The shared queue uses bounded retries with backoff and can admit eligible adapters discovered during a transfer. BitTorrent uses libtorrent’s own networking.

## Technology stack

| Technology | Role (from the source) |
|---|---|
| Python 3.12 and 3.13 | Language |
| PySide6 (Qt for Python) | Desktop GUI, timers, signals |
| httpx (with httpcore, h11, certifi) | HTTP/HTTPS client: TLS verification, redirects, ranges, source binding |
| psutil | Adapter list, addresses, interface counters |
| libtorrent (optional) | BitTorrent engine, magnet handling, resume data |
| SQLite (`sqlite3`) | History, queue and torrent records (`downloads.db`) |
| `unittest` | Test framework; local mock HTTP servers and simulated adapters |
| Ruff | Lint (syntax and undefined-name rules only) |
| GitHub Actions | Six OS/Python test combinations and Ruff |

## Architecture

```text
core/
  downloader.py      HTTP engine: probe, ranges, workers, merge, resume, integrity
  scheduler.py       Adaptive range queue for multi-adapter downloads
  network_monitor.py Adapter discovery, internet probe, rate attribution
  security.py        URL and file-name validation, HTTPS-downgrade guard
  links.py           Duplicate detection, non-overwriting paths, magnet hash
  cleanup.py         Removal of Nexus temp files only
  torrent.py         libtorrent session wrapper
database/db.py       SQLite access (parameterised)
gui/                 main window, tables, dialogs, theme, icons
tests/               unittest suites + local servers and adapter simulator
docs/                assets, diagrams, interactive workflow page
```

## Installation

For v10.7.0 packaging work and native build instructions, see [Cross-platform packaging](docs/PACKAGING.md). The published stable release continues to use the source installation steps below.

**v10.8.0 beta.2** is a locally verified source candidate — complete discovery green (368 tests) on the tested source commit and independent reviews clean — awaiting approval for GitHub/hosted CI. The published v10.7.0 assets are pinned to the older release commit `028b6a3`. The historical v10.7.0 packaging candidate `b561fb4` passed all four platform packaging jobs, including six package forms, packaged HTTPS and torrent checks, byte-changed QtCore replacement checks, and 330 regressions plus nine responsive-layout tests under the packaging lock; its candidate binaries are available to signed-in GitHub reviewers. Source correspondence, runtime redistribution and signing remain open in the [packaging review](docs/PACKAGING.md#optimization-and-distribution-review). [Candidate artifacts](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50240294605)

Install Python 3.12 or 3.13 and run the commands from the project directory. Torrent support requires a libtorrent wheel for your Python and OS.

**New users (download the latest version)**

Download a source archive from [GitHub Releases](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases) (when available) or clone the repository:

```bash
git clone https://github.com/byt3sh4d0w/Nexsus-Downloder.git
cd Nexsus-Downloder
```

**Existing users (update your local repository)**

```bash
git pull
```

Then rerun the `pip install -r requirements.txt` command below inside your existing virtual environment (`.venv`) to refresh dependencies.

**Windows (PowerShell)**

Run `.\run_nexus.bat` if `python --version` reports 3.12 or 3.13, or select the version explicitly with the manual setup.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**Linux and macOS**

Run `PYTHON=python3.13 bash run_nexus.sh` or set up the environment manually. Never reuse a Windows virtual environment directory on Linux or macOS; create a fresh Linux/macOS `.venv`.

- **Debian / Ubuntu:** `sudo apt install libxcb-cursor0 libegl1 libgl1 libxkbcommon0 libdbus-1-3` if Qt reports an `xcb` plugin error.
- **Arch Linux:** `sudo pacman -S xcb-util-cursor libxkbcommon` (or use `QT_QPA_PLATFORM=wayland` on Wayland, `QT_QPA_PLATFORM=offscreen` for headless tests).
- **Fedora:** `sudo dnf install xcb-util-cursor libxkbcommon`.

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Use `3.12` in the first command if that is the version you installed. After updating an existing checkout, rerun the `pip install -r requirements.txt` step inside its virtual environment to refresh dependencies. Source archives for tagged releases are published on the [GitHub Releases](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases) page. Nexus stores settings and history under `~/NexusDownloader`. See [troubleshooting](TROUBLESHOOTING.md) for installation and recovery help.

## Usage guide

### Quick start

1. **Start** with the launcher or the manual command for your platform (`python main.py` inside the activated `.venv`).
2. **Add a download:** click *Add Download* (`Ctrl+N`) or drop a link onto the window. The dialog suggests the real file name; choose a folder and the number of connections (e.g., `8` for multi-connection HTTP/HTTPS).
3. **Start, pause, resume, cancel:** use the row buttons or the **⋯** menu. Downloads start automatically unless you turn that off in Settings.
4. **Read the table:** *Progress* is completed bytes, *Speed* is Nexus's transfer rate, *ETA* is estimated from the recent rate.
5. **Networks:** press **Refresh** to re-scan or **Test internet** to probe enabled adapters. The table refreshes automatically, and **Disable** / **Enable** controls Nexus participation. Hover a shortened value for its full text. At narrow widths, the Network tooltip also shows compacted columns and the table scrolls when its minimum widths exceed the available space.
6. **Torrents:** *Add Torrent* accepts a magnet link or a `.torrent` file; choose files and priorities before it starts.
7. **Settings** (sidebar): General, Appearance, Downloads, Network, Torrents, Advanced.

### Download and torrent controls

- Adding a download clears filters that would hide it. Search matches the link as well as the name. The connection count is saved per download and reused when it resumes.
- **Add Torrent** accepts drag-and-drop and has separate pickers for the `.torrent` file and save folder. Once metadata is available, use the file tree to select files and set priorities. **Download later** adds the torrent paused.
- Torrent conflicts are checked per file. **Use existing file** asks libtorrent to verify the existing data. The torrent details view shows progress, files and connections, and lets you change file priorities during a transfer.
- The app caches resolved magnet metadata under `~/NexusDownloader/torrents/` and periodically saves resume data. Restored torrents follow the startup resume setting and respect a manual pause.

## Security and privacy

A review of an earlier snapshot is in [SECURITY_AUDIT.md](SECURITY_AUDIT.md). The current verification report records the dependency audit. [Threat model](SECURITY_MODEL.md) · [Security test results](SECURITY_TEST_RESULTS.md) · [Verification report](FINAL_VERIFICATION_REPORT.md)

- **Controls:** TLS verified, http/https only, HTTPS never followed to HTTP, safe file names, no overwrite without consent, complete files only under the final name, parameterised SQL, nothing executed automatically, no administrator rights.
- **What leaves your machine:** the URLs you download, a TCP connection to `www.gstatic.com:443` from each enabled adapter every few seconds (cannot be switched off), and torrent traffic. There is no telemetry or update check.
- **Limits:** the HTTP engine checks file size when known and verifies a digest when supplied by the caller (SHA-256) or server (`Content-MD5`). Torrent peers can see your IP, and a torrent hash only verifies the bytes match the metadata. Local history is stored unencrypted.

Report problems privately as described in [SECURITY.md](SECURITY.md).

## Testing and quality

- Framework: `unittest`, with local HTTP servers, a simulated adapter layer and Qt's offscreen platform.
- Stable v10.5.x verification recorded **274 tests**. See [Project achievements](#project-achievements) for the development count and the [verification report](FINAL_VERIFICATION_REPORT.md) for the evidence.
- Covers the HTTP engine, ranges and resume, the scheduler and simulated multi-adapter runs, torrent flows, integrity, database recovery, theming, responsive layout of every page and dialog, and the security regressions.
- Real display DPI scaling, multi-adapter hardware and torrent swarms remain unverified.

```bash
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```

PowerShell users can run `$env:QT_QPA_PLATFORM = 'offscreen'` before the test command. See [CONTRIBUTING.md](CONTRIBUTING.md) for lint and pull request instructions.

### Simulated network benchmark

![Development dashboard with utilization history, matched download speeds, six scenario results, test counts and resource overhead](docs/assets/benchmark-utilization.svg)

The dashboard separates milestone history from the matched Linux startup-read comparison. The [benchmark report](PERFORMANCE_BENCHMARK.md) preserves the earlier Windows results and records the workload, tradeoffs and measurement limits for each comparison.

## Project structure

```text
Nexus-Downloader/
├── main.py  run_nexus.bat  run_nexus.sh  requirements.txt  requirements-dev.txt  pyproject.toml
├── core/  database/  gui/  tests/  assets/
├── docs/assets/  docs/diagrams/  docs/visual-workflow/  docs/security-repro/
└── README.md  SECURITY.md  SECURITY_AUDIT.md  SECURITY_MODEL.md  SECURITY_TEST_RESULTS.md
    CONTRIBUTING.md  CODE_OF_CONDUCT.md  TROUBLESHOOTING.md  THIRD_PARTY_NOTICES.md  LICENSE
```

## Project documentation

| Area | Documents |
|---|---|
| Product and design | [Requirements](PRD.md), [design](DESIGN.md), [implementation plan](IMPLEMENTATION_PLAN.md) |
| Internals | [Architecture](ARCHITECTURE.md), [database](DATABASE.md), [API and protocol contracts](API.md), [metric sources](DATA_SOURCES.md) |
| Verification | [Security model](SECURITY_MODEL.md), [test plan](TEST_PLAN.md) |
| Contributor workflows | [Repository guidelines](AGENTS.md), [workflow prompts](AGENT_WORKFLOW_PROMPTS.md) |

## Roadmap

See the [roadmap](ROADMAP.md) for remaining work, including packaged builds, display and hardware verification, and per-adapter measurements for single-connection downloads.

## FAQ

**Does using two networks always make a download faster?** No. It helps when two independent paths reach the server and the server supports byte ranges.

**Does Nexus change my Windows network settings?** No. Enabling or disabling an adapter on the Networks page only decides whether Nexus uses it.

**Why does a finished download not appear until the end?** Data is written to `.part` / `.parts` and renamed only when complete and checked.

**Can I turn off the periodic network test?** Not in this version; you can lengthen the interval (1–15 s) in Settings → Network.

**Is a torrent that finishes "verified" safe?** No. Verification means the data matches what the publisher shared.

**What are `.part`, `.partmap` and `.parts`?** Nexus uses these temporary files or directories next to the destination to resume interrupted downloads.

**Where is my data?** `~/NexusDownloader` (settings, database, torrent cache).

## License and acknowledgements

The original Nexus Downloader application code is released under the [MIT License](LICENSE), copyright © 2026 Ayush Sharma. Dependencies retain their own licenses. Ayush Sharma created the project logo with ChatGPT assistance and permits redistribution and modification to the extent of the rights he holds. See [Third-Party Notices](THIRD_PARTY_NOTICES.md) for details.

Built with PySide6 / Qt, httpx, psutil and libtorrent.
