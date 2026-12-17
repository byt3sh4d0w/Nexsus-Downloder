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
and available provenance. The CycloneDX SBOM records SPDX license expressions
from wheel metadata, stable `bom-ref` identifiers and the application dependency
graph. Upstream wheel CycloneDX SBOMs, including the Qt/PySide6 documents, are
copied into the notices tree alongside the wheel license files. The Linux CI
inventory matches bundled ELF files to Debian package versions, source package
names and versions, and saved copyright files. It also copies common Debian
license texts. Wheel digests come from PyPI and are enforced during CI
installation. The native manifest records actual packaged files, identifies
Windows UCRT/API-set and Visual C++ runtime components separately from PSF-2.0
and LGPL code, and keeps unmatched files marked `toolchain-or-unresolved` with
their recorded source path for review. The Linux AppImage runtime's statically
linked notices are shipped as `AppImage-runtime-LICENSE.txt` and
`AppImage-runtime-third-party-LICENSE.txt`; those static components are not
separate entries in the bundle file inventory.

The intermediate `0b212a8` candidate passed all four platform packaging jobs in
run [49691069989](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49691069989).
Its historical sizes and smoke samples remain in the
[intermediate measurements](../PERFORMANCE_BENCHMARK.md#v1070-ci-candidate-packages-0b212a8).

The final candidate `8af8b8b` passed all four platform packaging jobs in run
[50019977149](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50019977149).
The Windows Setup and Portable ZIP were 34,710,748 and 47,485,257 bytes; the
Linux AppImage and Arch package were 67,418,616 and 72,322,815 bytes; and the
macOS x86_64 and arm64 DMGs were 50,181,401 and 47,645,303 bytes. Every package
SHA-256 manifest and packaged smoke report passed, including HTTPS loopback
trust and rejection plus torrent loopback verification. The Linux ELF
compatibility report recorded glibc 2.35. Smoke timing, CPU and RSS samples are
in the [packaging measurements](../PERFORMANCE_BENCHMARK.md#v1070-final-candidate-packages-8af8b8b).
The notices archives each carry 11 Python components with SPDX license
expressions, the application dependency graph and three upstream Qt/PySide6
CycloneDX SBOMs; Linux archives additionally carry the Debian common license
texts and AppImage runtime notices, while macOS and Windows archives omit the
Linux-only AppImage files. Linux (234 native records: 88 Debian packages, 50
Python runtime files, 77 wheel files, 18 symlinks and 1 application executable)
and both macOS (149 records each: 39 wheel files, 50 Python runtime files, 59
symlinks and 1 application executable) inventories had no unresolved native
files. The Windows inventory has 110 records: 35 wheel files, 19 Python runtime
files, 53 Microsoft platform-runtime files, 1 application executable and 2
`toolchain-or-unresolved` OpenSSL DLLs. Of the 53 platform-runtime files, the 43
collected from the runner toolchain record their collection `source_path` under
`bundled_by`. PyInstaller's Windows PATH fallback
resolved `_ssl.pyd`'s imports to
`C:\Program Files\MySQL\MySQL Server 8.4\bin\libcrypto-3-x64.dll` and
`C:\Program Files\MySQL\MySQL Server 8.4\bin\libssl-3-x64.dll`, which the
inventory records with their `source_path`. Those entries and the
corresponding-source and runtime-terms gaps below remain publication blockers.

**Public distribution review remains open.** These are explicit publication
blockers:

- Verify the exact correspondence between the Qt/PySide6 wheel build configuration
  and patch set and the official 6.12.1 release archives. `SOURCE_OFFER.md` (shipped
  in every notices archive) lists those archives with SHA-256 hashes, the
  `pyside-setup v6.12.1` tag, and a written offer; equivalence of the wheel build to
  those archives is not yet proven, so this gate remains open.
- Confirm corresponding source for the exact AppImage type2 runtime build
  (`20251108`, commit `dd6cebe…`), including statically linked LGPL-2.1-only libfuse
  3.15.0 with its local `mount.c.diff` patch. `SOURCE_OFFER.md` lists the runtime
  commit, the libfuse/squashfuse archives and hashes, and the written offer; the
  floating Alpine 3.21 musl/zstd/zlib/mimalloc versions at runtime-build time remain
  unpinned upstream, so this gate remains open.
- Verify Microsoft runtime redistribution terms for the bundled UCRT/API-set and
  Visual C++ runtime files (unmodified redistributable files only, per Microsoft's
  REDIST list). The Windows OpenSSL DLLs are pinned by the build to the OpenSSL
  3.5.10 copies shipped with the pinned PBS CPython 3.12.16 (`DLLs\` prepended to
  PyInstaller's PATH, `MySQL Server` PATH entries excluded, build fails if absent;
  Apache-2.0 text shipped as `OpenSSL-Apache-2.0.txt`) — confirm in the next CI
  inventory that both DLLs classify as `python-runtime-distribution`. API-set/UCRT
  files are classified by filename as platform runtime; the 43 toolchain-collected
  files record their collection `source_path` in the inventory, and their
  redistribution terms remain to be verified.
- Upstream Qt/PySide6 macOS SBOMs mislabel their generation host: the single
  universal2 wheel's SBOMs self-describe as Darwin (arm64) even in the Intel notices
  archive. They are copied verbatim (hash-faithful to the pinned wheel) with the
  discrepancy annotated on our BOM components; seek an upstream correction or
  explicitly accept the annotated verbatim copy before publication.
- Confirm users can replace LGPL libraries and run compatible modified builds on
  each platform, including the documented local-signing procedure for modified
  macOS bundles. The per-platform replacement/testing protocol is documented in
  `SOURCE_OFFER.md`; no modified-library replacement run has been evidenced yet.
- Complete trusted code signing and notarization: macOS remains ad-hoc signed
  and unnotarized, and Windows packages have no trusted publisher signature.

Upstream references for [Qt licensing](https://doc.qt.io/qt-6.12/licensing.html),
[LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations),
and the [pinned AppImage runtime](https://github.com/AppImage/type2-runtime/tree/20251108)
support this review. Build inputs are pinned where practical. Runner images and
native toolchains can vary, and byte-for-byte reproducibility has not been
established.

The package smoke uses a build-generated loopback certificate to exercise
trusted HTTPS and verify that the safe HTTP client rejects the same
certificate without trust. The temporary private key is outside the bundles
and artifacts.
