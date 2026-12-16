# Cross-platform packaging

The v10.7.0 packaging branch uses PyInstaller onedir builds with pinned Python 3.12.16 and wheel versions. PyInstaller has PySide6 hooks and produces a directory of replaceable shared libraries. Nuitka adds a C build toolchain and Briefcase would require a separate native dependency integration. The build uses PySide6 Essentials for the Qt modules imported by Nexus. The torrent extension, SQLite, Python runtime, SSL certificates and icons are included. The app still uses the existing `~/NexusDownloader` directory for settings, SQLite state and caches.

## Build and validate

Install Python 3.12.16 and install only the pinned wheels from `distribution/requirements-build.txt` into a fresh virtual environment. Use `python distribution/build.py` on the target platform. The packaging workflow runs the existing tests against the lock on Linux. The separate required CI keeps its full Windows, Linux and macOS regression matrix.

| Target | Build command or instructions | Expected output |
| --- | --- | --- |
| Windows x64 | `python distribution/package.py --inno-setup PATH_TO_ISCC.exe` with Inno Setup 6 | `Nexus-Downloader-v10.7.0-Windows-x64-Setup.exe` and `Nexus-Downloader-v10.7.0-Windows-x64-Portable.zip` |
| Linux x86_64 | `bash distribution/fetch-appimage-tools.sh /tmp/nexus-appimage` then `python distribution/package.py --appimagetool /tmp/nexus-appimage/appimagetool --appimage-runtime /tmp/nexus-appimage/runtime-x86_64` | `Nexus-Downloader-v10.7.0-Linux-x86_64.AppImage` and an Arch build directory |
| Arch Linux x86_64 | On Arch, run `makepkg` as a regular user in `build/distribution/arch`, which contains the PKGBUILD and hashed source payload. Copy the package into `dist/packages` and run `python distribution/package.py --checksums-only` | `nexus-downloader-10.7.0-1-x86_64.pkg.tar.zst` |
| macOS Apple Silicon and Intel | `python distribution/package.py` on each native architecture | `Nexus-Downloader-v10.7.0-macOS-arm64.dmg` and `Nexus-Downloader-v10.7.0-macOS-x86_64.dmg` |

The scripts write checksums, smoke reports, notices and a Python dependency inventory in CycloneDX format to `dist/packages`. The inventory covers the locked Python runtime packages. Audit the collected native libraries and upstream Qt SBOM before public binary distribution. Keep the corresponding-source and replacement instructions with the packages. Upstream license requirements are summarized in [Qt's open-source obligations](https://www.qt.io/development/open-source-lgpl-obligations). The pinned configuration records inputs but does not promise bit-identical rebuilds across runner image updates.

## Install and run

- **Windows.** The installer is per-user with a Start Menu shortcut and an optional desktop shortcut. For portable use, extract the entire ZIP and launch **Nexus Downloader.exe** from the extracted directory. The app reads the same existing user data paths in either mode. Windows 10 and 11 desktop verification is pending.
- **Linux.** Mark the AppImage executable with `chmod +x` and run it. If FUSE is unavailable, use `APPIMAGE_EXTRACT_AND_RUN=1 ./Nexus-Downloader-v10.7.0-Linux-x86_64.AppImage`. The Ubuntu 22.04 build targets glibc 2.35 or earlier and checks the greatest required GLIBC symbol version among bundled ELF files. The local Arch build required glibc 2.44 and is an Arch test artifact. Debian, Ubuntu and Fedora desktop verification is pending. On Arch, install a verified package with `sudo pacman -U ./nexus-downloader-10.7.0-1-x86_64.pkg.tar.zst`. AppImage use needs no administrator privileges.
- **macOS.** Open the matching DMG and copy **Nexus Downloader.app** to Applications. The pinned libtorrent wheels target macOS 15 for both architectures. The test bundles have ad-hoc signatures. A trusted Developer ID signature and notarization require Apple credentials and verification. Gatekeeper can block these builds. Keep system protections enabled.

## Verification and release gates

The packaged smoke test uses a temporary profile and checks window rendering, theme application, Networks visibility, adapter enumeration, libtorrent initialization, SQLite history, settings writes, icon decoding, certificate-store loading and a loopback HTTP download with expected SHA-256. It also adds a local torrent paused, resumes it, and verifies the downloaded bytes against a loopback seeder. It is distinct from physical adapter, transfer, crash-recovery and desktop installation testing. It records Python-entry-to-window latency and process RSS. These are point samples and do not establish cold startup, idle CPU or download overhead.

Use the packaging workflow artifacts for review. Publish only after all required binaries, notices, source availability and native checks are verified. USB tethering and physical independent uplinks require suitable hardware. The existing simulated performance records remain in [PERFORMANCE_BENCHMARK.md](../PERFORMANCE_BENCHMARK.md).

## Local Arch evidence

The AppImage and extracted Arch package both passed the Wayland smoke test. The AppImage used extraction mode. All 312 existing regressions passed under the packaging lock. Timing and RSS samples are in the [packaging measurements](../PERFORMANCE_BENCHMARK.md#v1070-packaging-measurements). These binaries were built on Arch and are separate from the portable Linux CI build.

## Native CI candidate

All four platform jobs passed on candidate `028b6a3`. Windows Server 2022 tested an installer cycle and the extracted portable ZIP. Apple Silicon and Intel macOS runners verified the ad-hoc signatures and ran the packaged app from verified DMGs. Ubuntu 22.04 tested the extracted AppImage under X11 and built, installed, exercised and removed the Arch package in an Arch container. Each packaged smoke includes a SHA-256-verified HTTP payload and a local torrent transfer. [Native packaging run](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49683255527)

The CI Windows installer and portable ZIP are 33.1 and 45.3 MiB. The Apple Silicon and Intel DMGs are 44.4 and 46.7 MiB. The locally built Arch 2.44 AppImage is 85.1 MiB, and the local Arch package is 87.9 MiB compressed and about 242 MiB installed. Packaging size varies with the build image and system libraries.

Scanning the pinned Python versions with pip-audit returned no known advisories at verification time. That scan excludes bundled system and native libraries. A native dependency and corresponding-source review remains necessary before public distribution.

## Optimization and distribution review

The historical draft assets remain pinned to `028b6a3`. The next candidate is
built per platform with hash-locked wheels. Linux removes nonessential symbol
tables from CPython and libtorrent after comparing dynamic exports, and uses
zstd level 19 with 256 KiB SquashFS blocks. The [paired measurements](../PERFORMANCE_BENCHMARK.md#v1070-linux-packaging-optimization)
compare reconstruction of the same baseline payload on Arch. Qt's GTK platform
theme and Windows software OpenGL fallback are retained because file-dialog and
graphics compatibility are part of normal operation.

Each new notices archive includes the CycloneDX Python dependency inventory
and a separate native file inventory with sizes, SHA-256 hashes, symlink targets
and available provenance. The Linux CI inventory also includes identified
Debian package versions, source package names and versions, and available
copyright files. Wheel digests come from PyPI and are enforced during CI
installation. The native manifest records actual packaged files. Its unresolved
entries still require origin and license verification, including libraries
incorporated into wheel and toolchain binaries.

**Public distribution review remains open.** Match the exact Qt and PySide6
wheel-bundled modules to their upstream module license and third-party notices.
Verify the corresponding-source offer or accompanying source for the actual
Qt/PySide6 build, all other applicable copyleft native libraries, and the
AppImage runtime. Confirm users can replace LGPL libraries and run compatible
modified builds on each platform. This includes a documented local signing
procedure for modified macOS bundles. Upstream references for [Qt licensing](https://doc.qt.io/qt-6.12/licensing.html),
[LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations),
and the [pinned AppImage runtime](https://github.com/AppImage/type2-runtime/tree/20251108)
support this review. A native manifest or link to an upstream source tree alone
does not close the corresponding-source review. Build inputs are pinned where
practical. Runner images and native toolchains can vary, and byte-for-byte
reproducibility has not been established. macOS stays ad-hoc signed and
unnotarized, and Windows packages have no trusted publisher signature.

The package smoke uses a build-generated loopback certificate to exercise
trusted HTTPS and verify that the safe HTTP client rejects the same
certificate without trust. The temporary private key is outside the bundles
and artifacts.
