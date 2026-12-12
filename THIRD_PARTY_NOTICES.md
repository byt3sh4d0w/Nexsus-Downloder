# Third-Party Notices — Nexus Downloader v10.5

Nexus Downloader is distributed under the MIT License (see `LICENSE`). This file lists the
third-party packages it depends on and their licenses. The Nexus source itself is MIT-licensed;
the dependencies below are **not** relicensed — each keeps its own license and copyright.

## Direct dependencies (`requirements.txt`)

| Package | Version (minimum) | License | Copyright |
|---|---|---|---|
| PySide6 | >=6.5 | LGPL-3.0 (with Qt Company licensing options for commercial use) | The Qt Company / PySide6 Contributors |
| httpx | >=0.25 | Apache-2.0 | Encode / httpx contributors |
| psutil | >=5.9 | BSD-3-Clause | Giampaolo Rodolà |
| libtorrent | >=2.0.9 | Boost Software License-1.0 | Arvid Norberg / libtorrent contributors |

### Notes

- **PySide6 / Qt**: PyQt/PySide are LGPL-3.0. The application links against the Qt
  libraries at runtime. Under LGPL-3.0 the user has the right to replace the library with
  a different build of the same version, and the application must allow the user to do so.
  Packaged binaries must therefore make it possible to swap the Qt shared libraries.
- **httpx**: Apache-2.0. Includes the Apache License text; see the package's `LICENSE` file
  when installed.
- **psutil**: BSD-3-Clause. See the package's `LICENSE` file when installed.
- **libtorrent**: Boost Software License-1.0. See the package's `LICENSE` file when
  installed. If libtorrent cannot be installed (e.g. on a Python version without a wheel)
  the app starts without it and the Torrents tab explains why — no data is lost.

## Bundled assets

| Asset | Origin | License |
|---|---|---|
| `assets/logo.png`, `assets/logo_source.png`, `assets/logo_64.png`, `assets/nexus.ico` | Present in the initial repository import; original source and creator unverified | License and redistribution permission unverified |

## What this means for distribution

- The Nexus application source is MIT-licensed and may be copied, modified and redistributed
  freely under the MIT terms.
- Any distributed binary must include or offer the LGPL-3.0 Qt libraries (or let the user
  install them), and must include the notices for httpx, psutil and libtorrent.
- This document is a best-effort inventory based on the declared dependencies at the time
  of writing. If a dependency's license changes, or a transitive dependency is added,
  this file must be updated before release.

## Open questions

- The exact copyright holder(s) of the original Nexus source code should be confirmed
  before publishing under the MIT license. `LICENSE` currently uses a placeholder
  ("Nexus Downloader Contributors"). See `docs/RELEASE_CHECKLIST.md`.