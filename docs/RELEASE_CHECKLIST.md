# Release Checklist — Nexus Downloader v10.7.0

This checklist tracks the v10.7.0 packaging review. The historical v10.5 checklist
is preserved in the repository history.

## 1. License and notices

- [x] `LICENSE` contains the complete MIT text for Ayush Sharma's application code.
- [x] Logo provenance and redistribution permission are recorded in `THIRD_PARTY_NOTICES.md`.
- [x] `THIRD_PARTY_NOTICES.md` lists the pinned PySide6/shiboken6, HTTP, torrent and
  typing dependencies with accurate SPDX licenses, upstream sources and copyright notices.
- [x] Notices archives include wheel license texts where upstream ships them (build
  fails otherwise), upstream Qt/PySide6 CycloneDX SBOMs, `SOURCE_OFFER.md`, PBS
  CPython dependency texts and the OpenSSL Apache-2.0 text, Debian common license
  texts on Linux, and the AppImage runtime MIT and third-party license texts
  (`AppImage-runtime-LICENSE.txt`, `AppImage-runtime-third-party-LICENSE.txt`).
- [x] `bom.cdx.json` records SPDX license expressions, `bom-ref` identifiers and the
  application dependency graph.
- [x] `native-inventory.json` records per-file SHA-256 digests and provenance, including
  Debian package/source details on Linux, wheel/CPython matches on macOS, Microsoft
  platform runtime classification on Windows, and zero unresolved entries on every
  platform (Windows OpenSSL pinned to the PBS CPython build; system CRT copies excluded).

## 2. Packaging

- [x] PyInstaller onedir recipes exist for Windows installer/portable, Linux AppImage,
  Arch package and macOS Intel/Apple Silicon DMGs.
- [x] Build inputs and wheel hashes are pinned in `distribution/requirements-build.txt`.
- [x] Qt and PySide6 shared libraries remain replaceable; `distribution/licenses/Qt-open-source.md`
  documents the replacement procedure for each package format.
- [x] CI smoke checks cover packaged HTTPS trust/rejection, torrent loopback transfer,
  SQLite/settings/icon behavior, CPU, RSS and startup timing.
- [x] `1b9d7e5` packaging run [50231995173](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50231995173)
  verified all four platforms and the final notices/SBOM/provenance artifacts; the 43
  runner-collected system CRT copies are excluded from the Windows packages.

## 3. Publication blockers (must close before public binary release)

- [ ] Verify exact Qt/PySide6 wheel-build correspondence to the official 6.12.1
  release archives. `SOURCE_OFFER.md` lists the archives/hashes and a written offer;
  wheel build-configuration equivalence is not yet proven.
- [ ] Confirm corresponding source for the exact AppImage type2 runtime build
  (`20251108`), including statically linked LGPL-2.1-only libfuse 3.15.0 and its
  local patch. Floating Alpine 3.21 component versions remain unpinned upstream.
- [ ] Verify Microsoft runtime redistribution terms for bundled Visual C++ files
  (unmodified redistributable files only; system UCRT/API-set copies are no longer
  bundled). Windows OpenSSL DLLs are pinned by the build to the OpenSSL 3.5.10
  copies in the pinned PBS CPython `DLLs\` (build fails if absent; Apache-2.0 text
  shipped) and classify as `python-runtime-distribution` (Apache-2.0) in the
  `1b9d7e5` inventory.
- [ ] Seek an upstream correction (or explicitly accept the annotated verbatim copy)
  for the Qt/PySide6 macOS SBOMs: the single universal2 wheel's SBOMs self-describe
  as Darwin (arm64) builds, including in the Intel archive.
- [ ] Verify users can run compatible modified builds on each platform, including
  local signing for modified macOS bundles. Byte-changed QtCore replacement smokes
  passed on disposable Windows, Linux and macOS copies in the `1b9d7e5` packaging run;
  a source-built modified Qt has not yet been evidenced.
- [ ] Complete trusted code signing/notarization (macOS is ad-hoc signed; Windows
  packages have no trusted publisher signature).

## 4. Tests and documentation

- [x] Final required CI checks passed on `1b9d7e5`: 330 tests plus 9 responsive-layout
  tests on Linux, Windows and macOS for Python 3.12 and 3.13; lint and ruff passed.
  `tests.test_distribution` covers SPDX metadata and platform runtime classification.
- [x] README, CHANGELOG, DEVELOPMENT_PROGRESS, PERFORMANCE_BENCHMARK and docs/PACKAGING
  record verified final package sizes, smoke metrics, notices/SBOM evidence and publication blockers.
- [x] Local `compileall`, `git diff --check`, focused distribution tests and the
  performance dashboard check pass.
- [x] Working branch committed and pushed to PR #14; draft release assets preserved.

## Verdict

**Not ready for public release.** Packages pass build, integrity and smoke verification,
but the licensing/corresponding-source, Windows OpenSSL/runtime and code-signing gates
above remain open publication blockers.
