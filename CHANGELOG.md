# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Version numbers are the app's `APP_VERSION`. Older entries are summarised from `docs/HISTORY.md`.

## [10.9.0] — 2026-12-29

### Security
- Reject unexpected or stacked `Content-Encoding` response headers before body consumption via a shared response hook (`reject_content_encoding` / `UnexpectedContentEncoding`) in `core/security.py`, mitigating reported unbounded decompression DoS issues in `httpx 0.29.0` tracked as `CVE-2026-142228` and `CVE-2026-142229`.
- Classify `UnexpectedContentEncoding` as non-retryable (`invalid`) in `core/downloader.py`.
- Switch all 5 streaming `iter_bytes()` calls in `core/downloader.py` and `gui/new_download.py` to `iter_raw()` and send `Accept-Encoding: identity` on filename probes in `gui/new_download.py`.
- Add 4 `ContentEncodingMitigation` regression tests in `tests/test_security_fixes.py` (including a streaming zero-body-read spy).

### Packaging & Documentation
- Bump `APP_VERSION` (`core/version.py`) and `distribution/PKGBUILD` `pkgver` to `10.9.0`.
- Add `Apache-2.0` (bundled OpenSSL) alongside `MPL-2.0` (`certifi`) in `distribution/PKGBUILD`.
- Add source-level CycloneDX 1.5 SBOM (`docs/audit/sbom-source.cdx.json`, 31 components covering all four `libtorrent 2.1.3` platform OpenSSL versions and the 10 Windows VC++ runtime DLLs bundled by `shiboken6 6.12.1`).
- Document the Linux `libtorrent 2.1.3` static `OpenSSL 3.5.0` / `CVE-2025-66199` residual DoS-only disclosure in `THIRD_PARTY_NOTICES.md` (Windows x64 `3.6.5`, macOS x86_64 `3.6.3`, and macOS arm64 `4.1.0` wheels are unaffected; `CVE-2026-84783` is unaffected on all four platforms).

## [Unreleased]

- Show unknown download totals explicitly and expose row actions through Menu and Shift+F10.
- Keep download, torrent and network animations responsive to reduced-motion settings. Run torrent progress animation only while it is visible and needed.
- Route Settings validation to the affected field and preserve both focus and selection on accent swatches.
- Fit NetworkCombiner labels and metrics at compact widths and reserve chart space only when it fits.
- Stop a closed window's timers so it cannot autostart queued downloads, and keep a never-shown New Download dialog from appearing modally and blocking the window's Delete shortcut.

## [10.7.0] — Release and packaging verification

The published tag points to `028b6a3`. The packaging notes below include later candidate verification.

- Add native packaging recipes for Windows installer and portable builds, Linux AppImage and Arch builds, and separate Apple Silicon and Intel disk images.
- Pin the build environment and wheel hashes. Add packaged trusted and untrusted HTTPS checks, SHA-256 manifests and native dependency inventories.
- Reduce Linux package size with targeted symbol cleanup and AppImage compression settings. In the final candidate comparison against the draft assets, the Linux AppImage fell from 71,268,856 to 67,435,000 bytes and the Arch package from 73,734,881 to 72,329,961 bytes.
- Record SPDX license expressions and dependency links in the CycloneDX SBOM. Include the wheel notices and upstream Qt and AppImage license records. Attribute the pinned Windows and macOS OpenSSL binaries to Apache-2.0.
- Ship identified CPython native dependency notices, record the Python build identifier when present and distinguish CPython wrapper licensing from the licenses of its native dependencies.
- Exclude runner-collected Windows system UCRT and API-set DLLs from packages targeting Windows 10 and later. Check the origin of any bundled Visual C++ runtime before packaging.
- Exercise loading a byte-changed QtCore in disposable package copies, locally re-signing the macOS copies. Track exact source correspondence, Microsoft distribution terms and trusted signing in the packaging review.
- Use one torrent status snapshot for the table and database during each refresh so Seeding and saved completion agree.

## [10.6.1] — 2026-12-15

Published from commit `67985f6`. [Release notes and source downloads](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.6.1)

- Cap the Networks name column, reserve space for badges and action buttons, and update existing rows in place during periodic refreshes.
- Use spare space in compact Networks columns to show complete headings while keeping the action buttons visible.
- Filter adapter discovery using OS interface types, link state and IPv4 addresses. Keep connected adapters disabled in Nexus visible, and add **Show all adapters** for diagnostics.
- Keep link state separate from the source-bound internet probes. Display **Unverified** for inconclusive results and briefly retain eligibility after a successful probe.
- Verified the Networks layout and live Wi-Fi on Arch Linux Wayland. USB tethering and reconnection were exercised with fixtures. Physical USB tethering remains unverified.

## [10.6.0] — 2026-12-13

Published from commit `0f6b88d`. [Release notes and source downloads](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.6.0)

- Rebalance HTTP workers across eligible adapters within the configured connection budget.
- Reassign slow tails to spare workers, split active ranges without overlapping writes, and size pending ranges before issuing requests.
- Sample short multipath responses earlier to improve startup estimates and reduce idle time.
- Preserve zero-merge positional writes and recover split layouts from checkpoints after interruption. Retain support for older part files.
- Report possible shared transfer ceilings from sustained passive observations. Discard the solo reference when its adapter leaves the plan. Reports stay advisory and may be inconclusive.
- Add a reproducible performance dashboard. The best matched Linux loopback milestone reached 95.00% mean utilization. The final stabilization repeat averaged 94.72%, and all 82 stabilization transfers passed SHA-256.

## [10.5.1] — Licensing update

- Record the maintainer-confirmed MIT notice and the bundled artwork's provenance and permissions.

## [10.5.0] — 2026-12-12 (Stable Release Baseline)

Stabilization, zero-merge positional-write engine, security hardening, cross-platform CI (Windows, Linux, macOS on Python 3.12 & 3.13), and documentation updates on top of v10.5.

### Added
- Combiner shows HTTP throughput, torrent throughput and unattributed traffic separately; adapters nobody measures show "—" instead of 0.
- Light and System themes, persisted appearance settings, live OS-theme following.
- `Content-MD5` verification of an existing same-size file; HTTPS→HTTP redirect refusal; corrupt-database recovery.
- Tests: `test_ratelimit`, `test_integrity`, `test_appearance`, `test_combiner`, `test_collection_guard`, a simultaneous-downloads multinet test.
- README, CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, ROADMAP, TROUBLESHOOTING, GitHub issue/PR templates, CI workflows, `pyproject.toml` (lint config), `requirements-dev.txt`.

### Fixed
- Tests no longer write into the real `~/NexusDownloader`: under `unittest discover` the database/settings path was fixed before the temp HOME was set, so test rows (`PAUSED.bin`, `DOWNLOADING.bin`, ...) landed in the user's own list. `tests/_isolate.py` is now imported first; a guard test fails if any test would touch the real profile.
- Row "⋯" menu opens after the click event finishes and reports an error instead of failing silently (could not be reproduced on Linux; Windows unverified).
- Security: an HTTPS link redirected to `http://` no longer sends the plain-HTTP request before being refused (request hook; also covers the file-name probe).
- Security: the optional Defender scan passes the file path through an environment variable instead of the PowerShell `-Command` text, so a crafted file name cannot run commands.
- The security regression suite now contains 11 tests.
- Networks page: Refresh and Test internet show an immediate loading state, an inline result line (success, per-adapter failures, errors), cannot overlap, and always restore their buttons (30 s watchdog).
- Networks/History tables fit at the 980 px minimum without horizontal scrolling: low-priority columns shrink or hide first, Action buttons stay fully visible.
- Manual scans requested during an automatic scan are queued (one coalesced re-scan), never dropped; scan exceptions reach the GUI thread.
- Settings dialog folder button was 2 px under its minimum width.
- Tests: `test_network_buttons` (10), `test_responsive` (6), `test_layout` (4).
- Hypervisor adapters (VirtualBox Host-Only, VMware, Hyper-V/WSL, Parallels, QEMU) that Windows names like "Ethernet 7" were listed, enabled and probed as "No Internet". They are now recognised by MAC prefix and hidden from the Networks page (`tests/test_adapters.py`). VPN/tunnel adapters with no VM MAC stay listed but off by default.
- Speed limit was enforced per connection; it is now one limit per download (100 KB/s with 8 connections measured 96 KB/s, was 1281).
- Theme re-apply stacked a new dialog fader each time (40 applies: 11.1 s → 1.07 s); `test_regressions` ~687 s → ~110 s.
- Accent swatch click raised `AttributeError`; status colours did not follow accent/theme; appearance settings were not saved across restarts.
- Combiner reported only the first job's rate per adapter and ran its 25 FPS timer while hidden or idle.
- Primary-button hover, selected-row and action-button tints were fixed cyan; file-type icon colours were unreadable in Light.
- Disk-space check ignored the merge copy; `.parts` cleanup could remove files the app did not write; filename edge cases (bidi controls, `CONIN$`, trailing dots).
- Restored the original 32 tests in `tests/test_torrent.py` after a truncated copy was found. The module now contains 33 tests.
- Start requests wait for an in-flight HTTP cancellation to release its resources; stalled reads and response closure are covered by regression tests.
- Torrent completion waits for a libtorrent disk flush before reporting the files ready. Offline restore and recheck cover session shutdown, missing files and repaired file integrity.
- Responsive layouts use Qt style metrics, with headless regressions exercised on Windows, Linux and macOS.

### Changed
- Primary-button hover gradient is now derived from the accent colour (slightly different from the old fixed blue/cyan on Dark).
- A same-size destination file without a server `Content-MD5` is re-downloaded instead of trusted.
- Per-release notes moved from README to `docs/HISTORY.md`.
- GitHub Actions runs the six OS/Python test combinations and Ruff using Node 24 actions.
- Existing virtual environments should reinstall from `requirements.txt` to get Certifi 2026.10.19 or later. [Certificate bundle advisory](https://github.com/advisories/GHSA-6q48-6c7w-9gw2)

## [10.5]
Adaptive shared-queue multi-network scheduler, per-adapter statistics, Networks page.
## [10.4] / [10.4.1]
Torrent dialog with file tree and priorities, conflict dialog, details panel, resume data; multi-network regression fix.
## [10.3] / [10.2]
Add-Torrent dialog and page, torrent engine fixes (libtorrent declared as a dependency).
## [10.1]
Bug-fix round (disappearing rows, duplicates, per-download connections, cleanup, range integrity) and UI redesign.
