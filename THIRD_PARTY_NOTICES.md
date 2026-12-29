# Third-Party Notices — Nexus Downloader v10.7.0

Ayush Sharma's original Nexus Downloader application code is released under the MIT License
(see `LICENSE`). Each dependency retains its own license and copyright. The bundled logo
has the separate permission documented below.

## Packaged runtime components

The v10.7.0 native packages use the hash-locked Python 3.12.16 wheels in
`distribution/requirements-build.txt`. Source installations may use newer compatible
versions allowed by `requirements.txt`. Package notices archives include the license
files shipped in each wheel where upstream provides them (the build fails if a
non-Qt, non-libtorrent wheel has none; libtorrent uses the pinned
`libtorrent-COPYING.txt` and Qt wheels must ship their CycloneDX SBOMs), upstream
CycloneDX SBOMs for Qt/PySide6, and the pinned texts under `distribution/licenses`.

| Component | Pinned version | License | Upstream / source | Copyright notice |
|---|---:|---|---|---|
| PySide6-Essentials (Qt 6 libraries, plugins and QML modules) | 6.12.1 | LGPL-3.0-only (also offered upstream under GPL-2.0-only, GPL-3.0-only or commercial terms) | https://pypi.org/project/PySide6-Essentials/6.12.1/ · https://download.qt.io/official_releases/qt/6.12/6.12.1/ | The Qt Company and PySide6 contributors |
| shiboken6 (PySide6 bindings) | 6.12.1 | LGPL-3.0-only (also offered upstream under GPL-2.0-only, GPL-3.0-only or commercial terms) | https://pypi.org/project/shiboken6/6.12.1/ · https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1 | The Qt Company and PySide6 contributors |
| httpx | 0.29.0 | BSD-3-Clause | https://pypi.org/project/httpx/0.29.0/ | Encode and httpx contributors |
| httpcore | 1.0.9 | BSD-3-Clause | https://pypi.org/project/httpcore/1.0.9/ | Encode and httpcore contributors |
| anyio | 4.16.0 | MIT | https://pypi.org/project/anyio/4.16.0/ | Alex Grönholm and anyio contributors |
| certifi | 2026.11.20 | MPL-2.0 | https://pypi.org/project/certifi/2026.11.20/ | Kenneth Reitz and certifi contributors |
| h11 | 0.16.0 | MIT | https://pypi.org/project/h11/0.16.0/ | Nathaniel J. Smith and h11 contributors |
| idna | 3.22 | BSD-3-Clause | https://pypi.org/project/idna/3.22/ | Kim Davies and idna contributors |
| psutil | 7.2.2 | BSD-3-Clause | https://pypi.org/project/psutil/7.2.2/ | Giampaolo Rodolà and psutil contributors |
| libtorrent (Python bindings and libtorrent-rasterbar) | 2.1.3 | BSD-3-Clause | https://github.com/arvidn/libtorrent/tree/v2.1.3 | Arvid Norberg and libtorrent contributors |
| typing-extensions | 4.16.0 | PSF-2.0 | https://pypi.org/project/typing-extensions/4.16.0/ | Python Software Foundation and typing-extensions contributors |

Bundled runtime and packaging components:

| Component | Pinned version | License | Upstream / source | Notes |
|---|---:|---|---|---|
| CPython runtime and bundled extension modules | 3.12.16 | PSF-2.0 plus bundled library licenses | https://www.python.org/downloads/release/python-31216/ | Includes OpenSSL, SQLite, libffi, expat, bzip2, xz, zlib and other native dependencies listed in the native inventory. |
| PyInstaller bootloader | 6.22.3 | GPL-2.0-or-later with the PyInstaller Bootloader Exception | https://pyinstaller.org/ · https://github.com/pyinstaller/pyinstaller/tree/v6.22.3 | Notice in `PyInstaller-COPYING.txt`; the exception permits distributing bundled applications under their own license. |
| AppImage type2 runtime (Linux AppImage only) | 20251108 (commit `dd6cebedcbddde9c82f89b011e8e1d40b6e43868`) | MIT, plus statically linked third-party code | https://github.com/AppImage/type2-runtime/tree/20251108 | Contains musl libc (MIT), libfuse 3.15.0 (LGPL-2.1-only, statically linked with local patch `mount.c.diff`), squashfuse 0.5.2 (BSD-2-Clause), libzstd (BSD-3-Clause), zlib (zlib license) and mimalloc (MIT; linked but absent from the runtime's own list — text included here). Notices in `AppImage-runtime-LICENSE.txt` and `AppImage-runtime-third-party-LICENSE.txt`. Source archives and hashes are listed in `SOURCE_OFFER.md`; musl/zstd/zlib/mimalloc versions float with Alpine 3.21 packages and are not pinned by the upstream tag. |

### Notes

- **PySide6 / Qt**: PySide6 Essentials and shiboken6 are distributed under LGPL-3.0-only.
  The packaged application uses the dynamically linked Qt shared libraries from the wheel.
  Under LGPL-3.0 users have the right to replace the library with a compatible modified
  build and to reverse-engineer for that purpose. Keep the Qt shared libraries and plugins
  in their original replaceable files in the portable directory, extracted AppImage or
  copied macOS app bundle; `Qt-open-source.md` documents the replacement procedure and
  upstream source references. The upstream Qt/PySide6 CycloneDX SBOMs are included with
  the packaged notices. Note: upstream PySide6-Essentials/shiboken6 6.12.1 publish a
  single `macosx_14_0_universal2` wheel for both Mac architectures. Its bundled
  CycloneDX SBOMs (copied verbatim into these notices) self-describe as "Darwin (arm64)"
  builds in `metadata.component.description`. The wheel's Mach-O binaries are
  universal (x86_64 + arm64). Our `bom.cdx.json` records the package target on the
  PySide6-Essentials/shiboken6 components (`nexus:upstream-sbom-build-label`,
  `nexus:target`).
- **httpx / httpcore / idna / psutil**: BSD-3-Clause. The wheel license texts are included.
- **anyio / h11**: MIT. The wheel license texts are included.
- **certifi**: MPL-2.0. The wheel license text is included and the upstream source archive
  is available from the pinned PyPI release.
- **typing-extensions**: PSF-2.0. The wheel license text is included.
- **libtorrent**: BSD-3-Clause; `libtorrent-COPYING.txt` is included in every notices
  archive. On macOS the libtorrent wheel also bundles OpenSSL `libssl`/`libcrypto`
  dylibs, OpenSSL 3.6.3 for Intel and 4.1.0 for Apple Silicon. The license text is
  shipped as `OpenSSL-Apache-2.0.txt` and the inventory attributes the files to
  Apache-2.0.
  If libtorrent cannot be installed from source on a platform without a wheel,
  the app starts without it and the Torrents tab explains why — no user data is lost.
- **CPython and transitive native libraries**: The native inventory records every bundled
  binary file with its SHA-256 digest and available origin. Linux CI matches bundled ELF
  files to the Ubuntu package database, package versions and saved Debian copyright files;
  macOS matches files to the pinned wheels and CPython runtime. Windows matches files
  to the pinned wheels, CPython runtime and PyInstaller bootloader, and classifies
  Microsoft runtime DLLs by filename; their collection source is recorded per file.
  Windows 10 and later supply the system UCRT. The build removes app-local
  copies of the UCRT and API-set DLLs. Bundled Visual C++ runtime files are
  recorded as Microsoft platform components. Confirm publisher redistribution
  rights separately. The PBS CPython dependency notices are included as
  `PBS-*.txt`, sourced from the [upstream 20261211 build](https://github.com/astral-sh/python-build-standalone/tree/20261211).
  The exact build identifier is recorded when present. The remaining origin,
  corresponding-source and license review is tracked in `docs/PACKAGING.md`.
- **Windows OpenSSL DLLs**: Windows packages include `libcrypto-3-x64.dll` and
  `libssl-3-x64.dll` needed by CPython's `_ssl` module. The build pins collection to
  the OpenSSL 3.5.10 DLLs shipped in `DLLs\` with the hash-pinned PBS CPython 3.12.16
  build (`distribution/build.py` prepends that directory to the PATH given to
  PyInstaller, excludes `MySQL Server` PATH entries, and fails the build if the DLLs
  are absent); the Apache-2.0 text is shipped as `OpenSSL-Apache-2.0.txt`. Earlier
  candidates (e.g. `8af8b8b`) predated this pinning and collected both DLLs from the
  CI runner's MySQL 8.4 `bin` directory, where the inventory recorded them as
  `toolchain-or-unresolved` with that source path.

## Bundled assets

| Asset | Origin | License |
|---|---|---|
| `assets/logo.png`, `assets/logo_source.png`, `assets/logo_64.png`, `assets/nexus.ico` | Created by Ayush Sharma for Nexus Downloader using ChatGPT-generated artwork | Ayush Sharma permits redistribution and modification to the extent of the rights he holds |

The [OpenAI Terms of Use](https://openai.com/policies/row-terms-of-use/#content) describe the
assignment of OpenAI’s interest, if any, in generated output to the user, as between the
parties and subject to applicable law. The assignment excludes other users’ output and
third-party output. This notice makes no claim of exclusive copyright in the logo.

## What this means for distribution

- The Nexus application source is MIT-licensed and may be copied, modified and redistributed
  freely under the MIT terms.
- Any distributed binary must include the notices for its bundled dependencies, keep the
  LGPL Qt libraries replaceable, and provide the corresponding source or a compliant
  written offer where required. The notices archive accompanies each CI package artifact.
- This inventory covers the pinned build inputs. It does not by itself prove the exact
  build configuration or patch set of third-party wheels; public distribution remains
  blocked until the corresponding-source review in `docs/PACKAGING.md` is closed.
- The AppImage type2 runtime is statically linked into the Linux AppImage launcher, so its
  musl, libfuse, squashfuse, zstd, zlib and mimalloc components are not listed as separate
  files in the bundle native inventory. The pinned runtime MIT notice and the bundled
  third-party license texts are included in Linux notices archives.

## v10.9.0 upstream wheel security disclosure

- `libtorrent 2.1.3` Linux x86_64 wheel statically embeds `OpenSSL 3.5.0` (Apache-2.0),
  which is `POTENTIALLY AFFECTED` by `CVE-2025-66199` (TLS 1.3 `CompressedCertificate` DoS-only,
  up to ~22 MiB per connection from a malicious HTTPS tracker or web seed; no RCE, memory
  corruption, or info disclosure; fixed in OpenSSL `3.5.5`). Windows x64 (`OpenSSL 3.6.5`),
  macOS x86_64 (`OpenSSL 3.6.3`), and macOS arm64 (`OpenSSL 4.1.0`) wheels are `NOT AFFECTED`.
  `CVE-2026-84783` affects OpenSSL 4.0.0–4.0.2 only and does not affect any of the four wheels.
