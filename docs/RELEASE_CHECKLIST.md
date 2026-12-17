# Release Checklist — Nexus Downloader v10.7.0

This checklist tracks the v10.7.0 packaging review. The historical v10.5 checklist
is preserved in the repository history.

## 1. License and notices

- [x] `LICENSE` contains the complete MIT text for Ayush Sharma's application code.
- [x] Logo provenance and redistribution permission are recorded in `THIRD_PARTY_NOTICES.md`.
- [x] `THIRD_PARTY_NOTICES.md` lists the pinned PySide6/shiboken6, HTTP, torrent and
  typing dependencies with accurate SPDX licenses, upstream sources and copyright notices.
- [x] Notices archives include wheel license texts where upstream ships them (build
  fails otherwise), upstream Qt/PySide6 CycloneDX SBOMs, Debian common license texts
  on Linux, and the AppImage runtime MIT and third-party license texts
  (`AppImage-runtime-LICENSE.txt`, `AppImage-runtime-third-party-LICENSE.txt`).
- [x] `bom.cdx.json` records SPDX license expressions, `bom-ref` identifiers and the
  application dependency graph.
- [x] `native-inventory.json` records per-file SHA-256 digests and provenance, including
  Debian package/source details on Linux, wheel/CPython matches on macOS, Microsoft
  platform runtime classification on Windows, and two remaining Windows OpenSSL entries
  recorded as `toolchain-or-unresolved` with source paths.

## 2. Packaging

- [x] PyInstaller onedir recipes exist for Windows installer/portable, Linux AppImage,
  Arch package and macOS Intel/Apple Silicon DMGs.
- [x] Build inputs and wheel hashes are pinned in `distribution/requirements-build.txt`.
- [x] Qt and PySide6 shared libraries remain replaceable; `distribution/licenses/Qt-open-source.md`
  documents the replacement procedure for each package format.
- [x] CI smoke checks cover packaged HTTPS trust/rejection, torrent loopback transfer,
  SQLite/settings/icon behavior, CPU, RSS and startup timing.
- [x] `8af8b8b` packaging run [50019977149](https://github.com/byt3sh4d0w/Nexsus-Downloder/actions/runs/50019977149)
  verified all four platforms and the final notices/SBOM/provenance artifacts; the 43
  toolchain-collected Windows platform-runtime files now record collection source paths.

## 3. Publication blockers (must close before public binary release)

- [ ] Match exact Qt/PySide6 wheel-bundled modules and statically linked third-party
  code to corresponding source or a compliant written offer.
- [ ] Provide corresponding source or a compliant written offer for the exact AppImage
  type2 runtime build, including statically linked LGPL-2.1 libfuse.
- [ ] Resolve the exact origin and pinned build of the Windows OpenSSL DLLs and verify
  Microsoft runtime redistribution terms for bundled UCRT/API-set and Visual C++ files.
  The `8af8b8b` Windows inventory records two unresolved OpenSSL DLLs collected from
  `C:\Program Files\MySQL\MySQL Server 8.4\bin\`; Linux and both macOS inventories have
  no unresolved native files.
- [ ] Correct or replace the upstream Qt/PySide6 SBOMs in the macOS Intel archive;
  the Intel wheel ships arm64-self-describing SBOMs byte-identical to Apple Silicon's.
- [ ] Verify users can replace LGPL libraries and run compatible modified builds on
  each platform, including local signing for modified macOS bundles.
- [ ] Complete trusted code signing/notarization (macOS is ad-hoc signed; Windows
  packages have no trusted publisher signature).

## 4. Tests and documentation

- [x] Final required CI checks passed on `8af8b8b`: 319 tests plus 9 responsive-layout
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
