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

GitHub lists v10.7.0 as a published release with 13 assets, published on
19 December 2026 at 12:03:22 IST. Its tag points to `028b6a3`. The packaging
branch subsequently merged at `6df3ed6`. The later candidate verification
below refers to separate builds. [v10.7.0 release](https://github.com/byt3sh4d0w/Nexsus-Downloder/releases/tag/v10.7.0) ·
[PR #14](https://github.com/byt3sh4d0w/Nexsus-Downloder/pull/14)

Later candidates were built per platform with hash-locked wheels. Linux removes
nonessential symbol tables from CPython and libtorrent after comparing dynamic
exports, and uses zstd level 19 with 256 KiB SquashFS blocks. The [paired measurements](../PERFORMANCE_BENCHMARK.md#v1070-linux-packaging-optimization)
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
and LGPL code, keeps other unmatched files marked `toolchain-or-unresolved` with
their recorded source path for review, and rejects any Microsoft runtime file
that does not resolve to exactly one verified collection origin. The Linux
AppImage runtime's statically
linked notices are shipped as `AppImage-runtime-LICENSE.txt` and
`AppImage-runtime-third-party-LICENSE.txt`; those static components are not
separate entries in the bundle file inventory.

The intermediate `0b212a8` candidate passed all four platform packaging jobs in
run [49691069989](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/49691069989).
Its historical sizes and smoke samples remain in the
[intermediate measurements](../PERFORMANCE_BENCHMARK.md#v1070-ci-candidate-packages-0b212a8).

The measured candidate `43db1d1` passed all four platform packaging jobs in run
[50065328338](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50065328338).
The Windows Setup and Portable ZIP were 34,490,036 and 47,289,902 bytes; the
Linux AppImage and Arch package were 67,422,712 and 72,329,223 bytes; and the
macOS x86_64 and arm64 DMGs were 49,988,794 and 47,650,189 bytes. Every package
SHA-256 manifest and packaged smoke report passed, including HTTPS loopback
trust and rejection plus torrent loopback verification. The Linux ELF
compatibility report recorded glibc 2.35. Smoke timing, CPU and RSS samples are
in the [packaging measurements](../PERFORMANCE_BENCHMARK.md#v1070-measured-candidate-packages-43db1d1).
The notices archives each carry 11 Python components with SPDX license
expressions, the application dependency graph, `SOURCE_OFFER.md`, and three
upstream Qt/PySide6 CycloneDX SBOMs; Linux archives additionally carry the Debian
common license texts and AppImage runtime notices (including the mimalloc text);
Windows and macOS archives carry the OpenSSL Apache-2.0 text (Windows: PBS CPython
DLLs; macOS: libtorrent-wheel dylibs, attributed to Apache-2.0 in the inventory
rather than the wheel license), and the other platforms omit those files. Linux (234 native records: 88 Debian packages, 50 Python runtime
files, 77 wheel files, 18 symlinks and 1 application executable), both macOS
(149 records each: 39 wheel files, 50 Python runtime files, 59 symlinks and 1
application executable) and Windows (110 records: 35 wheel files, 21 Python
runtime files, 53 Microsoft platform-runtime files and 1 application executable)
inventories have no unresolved native files. Windows OpenSSL DLLs are collected
from the pinned PBS CPython `DLLs\` directory and classify as
`python-runtime-distribution`; of the 53 platform-runtime files, the 43 collected
from the runner toolchain record their collection `source_path` under
`bundled_by`. The macOS BOM annotates the upstream SBOM architecture label
(`nexus:upstream-sbom-build-label`, `nexus:target`). The corresponding-source and
Microsoft runtime-terms gaps below remain publication blockers.

The next verified build, [`e3543f7` / run 50223429915](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50223429915),
passed all four platform jobs. It attributes both PBS OpenSSL DLLs and the
macOS libtorrent-wheel OpenSSL dylibs to Apache-2.0 and carries the license
text and attribution. The packaging lock ran 327 regression tests and nine
responsive-layout tests. The macOS Intel package was verified as x86_64 by
the runner, executable slice check and packaged smoke. Its upstream SBOMs
are byte-identical to those on Apple Silicon, from the same universal2
wheel. Keep the upstream Darwin (arm64) description and read the Nexus
`nexus:target` field for the package architecture.

The build now excludes the system UCRT and API-set DLLs on Windows 10 and
later. The 43 copies retained in earlier inventories came from the runner's
Temurin JDK, so their basenames did not establish Microsoft redistributable
provenance. Windows packaging exercises both the installed and portable
payloads and rejects any remaining Microsoft DLL collected from an unresolved
location. The Qt replacement smoke loads a byte-changed QtCore from disposable
Windows, AppImage and macOS copies. The macOS copy uses local ad-hoc signatures.
[Microsoft UCRT deployment](https://learn.microsoft.com/cpp/windows/universal-crt-deployment)

The final candidate [`b561fb4` / run 50240294605](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50240294605)
passed all four platform jobs (330 packaging-lock regressions plus 9 responsive-layout
tests). Sizes against the draft: Windows Setup 33,928,396 bytes (-2.22%), Portable
46,303,552 (-2.46%), Linux AppImage 67,435,000 (-5.38%), Arch 72,329,961 (-1.91%),
macOS x86_64 49,995,346 (+2.16%) and arm64 47,664,170 (+2.27%). Byte-changed QtCore
replacement smokes passed on disposable Windows portable and installed trees, the
extracted AppImage and locally re-signed macOS bundles. The Windows inventory has
67 records (10 Visual C++ platform-runtime files; system CRT copies excluded) with
zero unresolved files on every platform.

**Public distribution review remains open.** The following gates still need
evidence for the published assets and for future publication.

- Match the exact Qt/PySide6 wheel build configuration and patches to the
  source archive or use a controlled compatible build with recorded inputs.
  Provide verified corresponding source beside the binary downloads.
- Match the AppImage launcher to exact static dependency sources and build
  inputs. The hash-verified runtime and debug artifact identify several
  versions, including mimalloc 2.1.7. Exact Alpine package revisions and
  patches remain unresolved.
  Provide patched libfuse source and material sufficient to relink the
  launcher. See [the source ledger](SOURCE_OFFER.md).
- Confirm the publisher's redistribution rights for the remaining bundled
  Visual C++ runtime DLLs from the pinned wheels and CPython. An inventory
  match establishes their origin. Check that the file bytes and the
  publisher's terms permit their redistribution.
  [Visual Studio redistribution terms](https://learn.microsoft.com/visualstudio/releases/2022/redistribution)
- Verify a compatible, modified source-built Qt library on the release
  platforms. The byte-change smoke checks loader and signing behavior.
- Complete the CPython embedded dependency audit. The build records the PBS
  build identifier when present and ships the identified upstream third-party
  texts, including OpenSSL on Linux. The inventory treats PSF-2.0 as the
  wrapper license where extensions also embed third-party code. CPython
  3.12.16 ships Expat 2.9.0 on Windows. Review the 3.12 backport status for
  newer fixes before distribution.
  [CPython Expat backport tracking](https://github.com/python/cpython/issues/162493)
- Update the macOS libtorrent wheels or rebuild them with patched OpenSSL.
  The pinned Intel wheel contains OpenSSL 3.6.3 and Apple Silicon contains
  4.1.0. Both versions predate fixes covered by upstream advisories.
  Applicability to libtorrent's actual call paths remains unverified.
  [OpenSSL 3.6 advisories](https://www.openssl-library.org/news/vulnerabilities-3.6/) · [OpenSSL 4.1 advisories](https://www.openssl-library.org/news/vulnerabilities-4.1/)
- macOS binaries are ad-hoc signed and unnotarized. Windows packages are
  unsigned. Trusted publisher verification requires publisher-controlled
  signing credentials and validation of the signed artifacts.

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
