# Third-Party Notices — Nexus Downloader v10.9.0

Ayush Sharma's original Nexus Downloader application code is released under the MIT License
(see `LICENSE`). Each dependency retains its own license and copyright. The bundled logo
has the separate permission documented below.

## Direct runtime dependencies (`requirements.txt`)

| Package | Version (minimum / lock) | License | Notes |
|---|---|---|---|
| PySide6 / PySide6-Essentials | >=6.5 / 6.12.1 | LGPL-3.0-only (commercial option available) | Dynamically linked in PyInstaller `--onedir` builds so users can replace Qt libraries. Copyright: The Qt Company / contributors. |
| httpx | >=0.25,<1.0 / 0.29.0 | BSD-3-Clause | Verified from `httpx-0.29.0.dist-info/METADATA`. Previously mislisted as Apache-2.0 in v10.5 notices. |
| httpcore | >=1.0,<2.0 / 1.0.9 | BSD-3-Clause | Verified from `httpcore-1.0.9.dist-info/METADATA`. |
| certifi | >=2026.10.19 / 2026.11.20 | MPL-2.0 | Verified from `certifi-2026.11.20.dist-info/METADATA`. Unmodified CA bundle; source available via PyPI/GitHub (`certifi/python-certifi`). |
| psutil | >=5.9 / 7.2.2 | BSD-3-Clause | Copyright: Giampaolo Rodolà. |
| libtorrent | >=2.0.9 / 2.1.3 | BSD-3-Clause | Optional BitTorrent engine. Copyright: Arvid Norberg / libtorrent contributors (`distribution/licenses/libtorrent-COPYING.txt`). |

## Transitive runtime dependencies (`distribution/requirements-build.txt`)

| Package | Lock Version | License | Notes |
|---|---|---|---|
| shiboken6 | 6.12.1 | LGPL-3.0-only | Qt for Python bindings runtime. |
| anyio | 4.16.0 | MIT | Verified from `anyio-4.16.0.dist-info/METADATA`. |
| h11 | 0.16.0 | MIT | Verified from `h11-0.16.0.dist-info/METADATA`. |
| idna | 3.22 | BSD-3-Clause | Verified from `idna-3.22.dist-info/METADATA`. |
| typing-extensions | 4.16.0 | PSF-2.0 | Conditional runtime dependency. |

## Build, packaging and runtime-wrapper components

| Component | Version | License | Notes |
|---|---|---|---|
| CPython | 3.12.16 | PSF-2.0 | `distribution/licenses/Python-LICENSE.txt`. Bundles OpenSSL, SQLite, zlib, Expat, etc. |
| PyInstaller | 6.22.3 | GPL-2.0-or-later WITH Bootloader Exception | Unmodified bootloader permitted in non-GPL bundles; `PyInstaller-COPYING.txt` copied by `distribution/build.py`. |
| pyinstaller-hooks-contrib | 2026.11 | GPL-2.0-or-later / Apache-2.0 | Build-time hooks. |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | Verified from `packaging-26.4.dist-info/METADATA`. |
| altgraph | 0.17.5 | MIT | Build-time dependency. |
| setuptools | 84.2.1 | MIT | Build-time dependency. |
| macholib (macOS) | 1.16.4 | MIT | Build-time dependency. |
| pefile (Windows) | 2024.8.26 | MIT | Build-time dependency. |
| pywin32-ctypes (Windows) | 0.2.3 | BSD-3-Clause | Build-time dependency. |
| AppImage `type2-runtime` | 20251108 | MIT (+ bundled squashfuse/libfuse) | Embedded in Linux AppImage binary. |
| `appimagetool` | 1.9.1 | MIT (verify asset for GPL-3.0 `mkdwarfs`) | Build-time Linux packager; not shipped inside AppDir payload. |
| Inno Setup | 6.x | Inno Setup License | Build-time Windows installer compiler. |

## Bundled assets

| Asset | Origin | License |
|---|---|---|
| `assets/logo.png`, `assets/logo_source.png`, `assets/logo_64.png`, `assets/nexus.ico` | Created by Ayush Sharma for Nexus Downloader using ChatGPT-generated artwork | Ayush Sharma permits redistribution and modification to the extent of the rights he holds |

The [OpenAI Terms of Use](https://openai.com/policies/row-terms-of-use/#content) describe the
assignment of OpenAI’s interest, if any, in generated output to the user, as between the
parties and subject to applicable law. The assignment excludes other users’ output and
third-party output. This notice makes no claim of exclusive copyright in the logo.

## Distribution obligations

- Nexus application source is MIT-licensed.
- Packaged binaries must keep LGPL-3.0 Qt shared libraries replaceable, include `distribution/licenses/` texts and `bom.cdx.json`, and preserve notices for BSD-3-Clause, MIT, MPL-2.0, PSF-2.0 and PyInstaller bootloader exception components.
- Exact embedded native library versions inside final packaged artifacts (CPython Win/macOS DLLs/dylibs and PyInstaller `_internal/` subsets) must be audited during CI artifact verification before public binary release.
- **Known upstream wheel disclosures (v10.9.0):**
  - `libtorrent 2.1.3` Linux x86_64 wheel statically embeds **`OpenSSL 3.5.0`** (Apache-2.0), which is `POTENTIALLY AFFECTED` by **`CVE-2025-66199`** (TLS 1.3 `CompressedCertificate` DoS-only, up to ~22 MiB per connection if a user connects to a malicious HTTPS tracker or web seed; no RCE, memory corruption, or info disclosure; fixed in OpenSSL `3.5.5`). Windows x64 (`OpenSSL 3.6.5`), macOS x86_64 (`OpenSSL 3.6.3`), and macOS arm64 (`OpenSSL 4.1.0`) wheels are `NOT AFFECTED`. `CVE-2026-84783` is `NOT AFFECTED` on all four platforms. Core HTTP/HTTPS downloads use CPython `3.12.16`'s `OpenSSL 3.5.10`.
  - `shiboken6 6.12.1` Windows x64 wheel bundles 10 Microsoft VC++ 2015–2022 runtime DLLs (`vcruntime140.dll`, `vcruntime140_1.dll`, `msvcp140.dll`, `msvcp140_1.dll`, `msvcp140_2.dll`, `msvcp140_codecvt_ids.dll`, `concrt140.dll`, `vcamp140.dll`, `vccorlib140.dll`, `vcomp140.dll`).
- This document is a best-effort engineering inventory, not legal advice.
