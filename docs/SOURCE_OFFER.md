# Corresponding-source verification — Nexus Downloader v10.7.0

This document accompanies the v10.7.0 candidate packages. It records upstream
source references and the work needed to establish correspondence to the
bundled binaries before public distribution.

The Nexus Downloader application source itself is in this repository (MIT, see
`LICENSE`). Build inputs are pinned in `distribution/requirements-build.txt` and
`distribution/fetch-appimage-tools.sh`.

## Source delivery

Before publishing the binary downloads, provide clear directions beside them
to equivalent download access for verified corresponding source and any
necessary build and relinking materials. The references below identify upstream
materials while the wheel build and static AppImage runtime gaps remain open.

## Qt 6.12.1 and PySide6/shiboken6 6.12.1 (LGPL-3.0-only)

Binaries come from the hash-pinned PyPI wheels in `distribution/requirements-build.txt`
(PySide6-Essentials and shiboken6 6.12.1). Corresponding upstream source archives:

| Material | Location | SHA-256 |
|---|---|---|
| Qt 6.12.1 (all modules, single archive) | <https://download.qt.io/official_releases/qt/6.12/6.12.1/single/qt-everywhere-src-6.12.1.tar.xz> | `cedb7a6dd4aec5d1c9d03df46028a523c9a274869528a6f3041667f47d14966f` |
| qtbase 6.12.1 | <https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtbase-everywhere-src-6.12.1.tar.xz> | `cd837bb9fd631e20439a04eaa0c2f252f19ad92fdf5adf10229d0fbc2fab2d53` |
| qtdeclarative 6.12.1 | <https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtdeclarative-everywhere-src-6.12.1.tar.xz> | `91853e52d7ba958bfd85ea46b5efcf4a3b28b02e7bcd0e7c97a7b797ed6d1ecc` |
| qtsvg 6.12.1 | <https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtsvg-everywhere-src-6.12.1.tar.xz> | `6a7157a9a0556a129ae6582c7fbe57a0d6c0b83083cfcbd38d5d4a93b30c46e1` |
| qttools 6.12.1 | <https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qttools-everywhere-src-6.12.1.tar.xz> | `0d3d1a7eba32d1477f36211fb527c2c75f60cb10f3ddc41fdb804fd94147b640` |
| qtremoteobjects 6.12.1 | <https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtremoteobjects-everywhere-src-6.12.1.tar.xz> | `be13ec1de1b9362a1112913871f390abb0bc85a61ff239eea3929264ace10ad8` |
| PySide/shiboken bindings 6.12.1 | <https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz> | `0aa1cc6fccad1a3d326c01a793597d2c7cc9c81a9da2c2dd37e5d0bab04f2300` |

Hashes are from the official `.sha256` sidecars published next to each archive.
Third-party code embedded in Qt (under `src/3rdparty/` in those archives) keeps its own
licenses inside the archives.

**Open gap:** the PyPI wheels were built by the Qt-for-Python project from
`pyside-setup v6.12.1` with its own submodule pins and build configuration. Equivalence
between that wheel build configuration/patch set and the download.qt.io release
archives above has not been independently verified. See the publication gates in
`docs/PACKAGING.md`.

## AppImage type2 runtime (Linux AppImage only)

The AppImage launcher prepends the pinned type2 runtime build `20251108`
(SHA-256 `2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d`, see
`distribution/fetch-appimage-tools.sh`), which statically links third-party code.
Notices: `AppImage-runtime-LICENSE.txt` and `AppImage-runtime-third-party-LICENSE.txt`.

| Material | Location | SHA-256 |
|---|---|---|
| type2-runtime tag `20251108` (commit `dd6cebedcbddde9c82f89b011e8e1d40b6e43868`) | <https://codeload.github.com/AppImage/type2-runtime/tar.gz/dd6cebedcbddde9c82f89b011e8e1d40b6e43868> | `f5fec23be76e50e2445ed2d018bac49b367490fc483c62c4637e99ec705d27ba` |
| libfuse 3.15.0 (LGPL-2.1-only, statically linked) | <https://github.com/libfuse/libfuse/releases/download/fuse-3.15.0/fuse-3.15.0.tar.xz> | `70589cfd5e1cff7ccd6ac91c86c01be340b227285c5e200baa284e401eea2ca0` |
| libfuse local patch | `patches/libfuse/mount.c.diff` in the type2-runtime tree above | — |
| squashfuse 0.5.2 (BSD-2-Clause) | <https://github.com/vasi/squashfuse/archive/0.5.2.tar.gz> | `db0238c5981dabbd80ee09ae15387f390091668ca060a7bc38047912491443d3` |
| mimalloc 2.1.7 (MIT) | <https://github.com/microsoft/mimalloc/tree/v2.1.7> | — (upstream version reference) |

The hash-verified upstream debug build identifies musl 1.2.5 and libfuse 3.15.0.
The launcher identifies squashfuse 0.5.2, zstd 1.5.6 and zlib 1.3.1. Its
`mi_version` implementation returns 217, the upstream version code for
mimalloc 2.1.7. Exact Alpine package revisions and patches remain unverified. Before
distribution, recover the exact materials or rebuild the runtime with pinned
inputs and verify that the patched libfuse can be relinked and the launcher still
runs the AppImage.

## Replacing LGPL libraries

The packages keep LGPL libraries as separate dynamic files (PyInstaller onedir layout;
see `Qt-open-source.md` in the notices archive for per-platform replacement steps).
The candidate smoke can verify that a changed QtCore file loads from a disposable
portable tree, extracted AppImage or locally re-signed macOS app. This exercises
loader and signing behavior. The remaining verification uses a source-built replacement.
Record SHA-256 of a library before and after replacing
it with a compatible modified 6.12.1 build, launch the replaced tree (for AppImage:
run the extracted tree or a repacked AppImage — `APPIMAGE_EXTRACT_AND_RUN=1` runs the
embedded tree, so it does not prove a modified extracted tree works), and run the
packaged smoke check. On macOS a locally modified bundle must be re-signed locally as
documented there; this must be retested if a Developer ID hardened-runtime signature is
ever adopted. Per-platform replacement evidence is recorded with each release
candidate; see the publication gate in `docs/PACKAGING.md`.
