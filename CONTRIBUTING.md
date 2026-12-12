# Contributing to Nexus Downloader

Thanks for helping. This guide assumes you know basic Python and Git.

## 1. Get the code and run it

Follow the [installation instructions](README.md#installation) for Windows, Linux or macOS. Use Python 3.12 or 3.13, activate the virtual environment (or create an isolated one with `uv venv --python 3.13`), and install the development requirements with `python -m pip install -r requirements-dev.txt`. Keep libtorrent installed for the full regression suite.

## 2. Run the checks (before every pull request)

```bash
python -m compileall -q core gui database tests main.py
python -m ruff check .
python -m pip check
python -m unittest discover -s tests -v
git diff --check
```

Set `QT_QPA_PLATFORM=offscreen` for headless runs (`export QT_QPA_PLATFORM=offscreen` on Linux and macOS or `$env:QT_QPA_PLATFORM = 'offscreen'` in PowerShell). Run a single module while you work, for example `python -m unittest tests.test_ratelimit`. `tests/test_collection_guard.py` fails if a test module stops importing or loses tests.

## 3. Code layout

| Folder | Responsibility |
|---|---|
| `core/downloader.py` | HTTP download engine: probing, ranges, resume, merge, rate limit, integrity |
| `core/scheduler.py` | Multi-adapter range scheduler (**change only with a reproducing test**, see AGENTS.md) |
| `core/network_monitor.py` | Adapter discovery and statistics |
| `core/torrent.py` | libtorrent wrapper |
| `core/security.py`, `core/links.py`, `core/cleanup.py` | Filename/URL safety, link normalisation, safe temp-file cleanup |
| `database/db.py` | SQLite history, schema migration, corruption recovery |
| `gui/` | PySide6 interface; `theme.py` holds palettes, accent, QSS and the combiner widget |
| `tests/` | `unittest` suites; `netsim.py` simulates adapters on loopback |

Bigger picture: [ARCHITECTURE.md](ARCHITECTURE.md).

## 4. Conventions

- Keep changes small and focused. Do not reformat unrelated code.
- Bug fix = a test that fails first, then the fix. Every confirmed bug gets a regression test.
- Colours come from `gui/theme.py` tokens (`theme.ACCENT`, `theme.TEXT`, `theme.accent_alpha()`), never hard-coded hex in widgets, so Light/Dark/accent keep working.
- Never touch the user's network settings (routes, VPN, firewall). Never delete files the app did not write.
- Test results you claim must come from a run you did. Say which OS and Python.
- Keep repository line endings consistent with `.git` (`LF` on Linux/macOS; avoid committing accidental `CRLF` conversions when moving checkouts between Windows and Linux).

## 5. Branches and pull requests

1. Fork, then branch from `main` (`fix/short-name` or `feat/short-name`).
2. One topic per pull request. Fill in the PR template, including which OS/Python you tested.
3. The GitHub Actions matrix runs on Python 3.12 and 3.13 on Windows, Linux and macOS. Both Ruff checks and all six test jobs must pass.
4. Be kind in review, see the [Code of Conduct](CODE_OF_CONDUCT.md).

## 6. Reporting bugs

Use the bug-report form. Include app version (`core/version.py`), OS, Python version, steps, expected vs actual, and a **sanitised** log. Remove tokens, signed URLs, passwords and personal paths. Security problems go through [SECURITY.md](SECURITY.md), not public issues.
