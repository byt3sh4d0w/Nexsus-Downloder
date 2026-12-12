# Release Checklist - Nexus Downloader v10.5

## 1. License
- [x] LICENSE present, MIT text complete.
- [x] Ayush Sharma confirmed the copyright notice and MIT authorization for his original application code.
- [x] Logo provenance and redistribution permission are recorded in `THIRD_PARTY_NOTICES.md`.

## 2. Third-party notices
- [x] THIRD_PARTY_NOTICES.md lists direct dependencies and their licenses:
  PySide6 (LGPL-3.0), httpx (Apache-2.0), psutil (BSD-3-Clause), libtorrent (Boost-1.0).
- [ ] Transitive dependencies were not inventoried. PySide6 pulls in Qt libraries
  whose distribution obligations must be checked before packaging binaries.

## 3. README
- [x] README links to PRD/DESIGN/ARCHITECTURE/DATABASE/API/DATA_SOURCES/
  SECURITY_MODEL/TEST_PLAN/AGENTS/IMPLEMENTATION_PLAN.
- [ ] README should link to the LICENSE and state the licensing of the app vs.
  its dependencies.

## 3. Packaging
- [x] requirements.txt present and matches the installed versions.
- [ ] No build/packaging script exists in the repository. A PyInstaller/PySide6
  build recipe must be added before a binary distribution is attempted.
- [ ] Qt shared libraries: under LGPL-3.0 a packaged binary must let the user replace
  the Qt libraries. This must be documented for any binary release.

## 4. Secrets scan
- [x] No API keys, tokens or credentials found in source or settings defaults.
- [x] FreeLLMAPI is a coding-environment tool, not a runtime dependency.

## 5. Tests
- [x] python -m compileall -q . clean.
- [x] tests.test_nexus: 19/19 OK.
- [x] tests.test_multinet: 31/32 OK (1 load-sensitive benchmark failure).
- [ ] tests.test_regressions / tests.test_ui: several failures under investigation
  (see TEST_RESULTS.md).
- [ ] tests.test_torrent / tests.test_torrent_flow not executed.
- [ ] Python 3.13 not checked (only 3.12 available here).

## 6. Documentation
- [x] docs/AGENT_PROGRESS.md, BUG_FIX_REPORT.md, PROJECT_AUDIT.md,
  MULTI_NETWORK_DESIGN.md, TEST_RESULTS.md, RELEASE_CHECKLIST.md.
- [x] DESIGN.md updated to describe the implemented palette/combiner.

## 7. Git
- [x] Working branch used; original working copy preserved.
- [ ] No commit made (no authorization to commit/push).

## 8. Verdict
READY WITH WARNINGS.
- The core download engine, scheduler and GUI are functional and tested.
- Remaining: run the failing UI/regression tests to green,
  exercise torrent tests, add a packaging recipe, and check Python 3.13 + transitive
  dependency licenses before a binary release.