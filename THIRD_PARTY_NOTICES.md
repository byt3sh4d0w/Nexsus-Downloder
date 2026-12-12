# Third-Party Notices — Nexus Downloader v10.5

Ayush Sharma's original Nexus Downloader application code is released under the MIT License
(see `LICENSE`). Each dependency retains its own license and copyright. The bundled logo
has the separate permission documented below.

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
| `assets/logo.png`, `assets/logo_source.png`, `assets/logo_64.png`, `assets/nexus.ico` | Created by Ayush Sharma for Nexus Downloader using ChatGPT-generated artwork | Ayush Sharma permits redistribution and modification to the extent of the rights he holds |

The [OpenAI Terms of Use](https://openai.com/policies/row-terms-of-use/#content) describe the
assignment of OpenAI’s interest, if any, in generated output to the user, as between the
parties and subject to applicable law. The assignment excludes other users’ output and
third-party output. This notice makes no claim of exclusive copyright in the logo.

## What this means for distribution

- The Nexus application source is MIT-licensed and may be copied, modified and redistributed
  freely under the MIT terms.
- Any distributed binary must include or offer the LGPL-3.0 Qt libraries (or let the user
  install them), and must include the notices for httpx, psutil and libtorrent.
- This document is a best-effort inventory based on the declared dependencies at the time
  of writing. If a dependency's license changes, or a transitive dependency is added,
  this file must be updated before release.
