# Troubleshooting

## Install
- **`pip install libtorrent` fails**: use Python 3.12 or 3.13 and check that a wheel is available for your OS and architecture. For HTTP-only use, install the other packages into the same virtual environment with `python -m pip install PySide6 'httpx>=0.25,<1.0' 'httpcore>=1.0,<2.0' 'certifi>=2026.10.19' 'psutil>=5.9'`.
- **Qt: "could not load the Qt platform plugin xcb"** (Linux):
  - **Debian/Ubuntu:** `sudo apt install libxcb-cursor0`
  - **Arch Linux:** `sudo pacman -S xcb-util-cursor` (or run with `QT_QPA_PLATFORM=wayland` under Wayland)
  - **Fedora:** `sudo dnf install xcb-util-cursor`
  - **Headless / CI:** set `QT_QPA_PLATFORM=offscreen`.
- **Virtual environment copied from Windows fails on Linux/macOS**: do not reuse a Windows `.venv` (which has `Scripts/` instead of `bin/`). Create a new virtual environment on Linux/macOS and install `requirements.txt`.
- **`run_nexus.bat` says Python not found**: install Python 3.12 or 3.13, enable the PATH option in the installer, then open a new terminal. See the [manual setup](README.md#installation) for platform-specific commands.
- **An existing launch environment has old dependencies**: rerun its `python -m pip install -r requirements.txt` command using the interpreter in `.venv`.

## Downloads
- **Same-size file gets downloaded again**: reusing an existing file requires a matching digest. A matching size alone does not establish integrity.
- **"Not enough free disk space"**: new multi-connection downloads use one staging file. A resumed legacy download with a `.parts` directory can require space for both those parts and the merged file. Keep the existing staging files if you want to resume.
- **"Invalid or unreachable link" / redirect refused**: an HTTPS link redirecting to plain HTTP is refused on purpose.
- **Speed limit looks low**: the limit is shared by all connections of one download (and is per download, not global).

## Torrents
- **A torrent finds no peers**: confirm the torrent has active seeders. Magnet metadata also needs a reachable peer. Include the state and peer count in a bug report and remove any tracker credentials or private magnet links from the log.
- **Existing torrent files are incomplete**: use Force Recheck to verify the pieces and Resume to fetch the missing pieces from peers.

## Network
- **Combined speed is no faster**: both adapters must be independent paths. Behind one router/uplink there is nothing to add. On Windows a source IP may still leave through the default route.
- **An adapter is missing or greyed**: virtual adapters (VPN, VM, Docker) are off by default; Bluetooth is excluded. Re-scan on the Networks page.
- **A virtual adapter (e.g. "Ethernet 7", 192.168.56.1) is still listed**: hiding uses the adapter's MAC prefix. If yours has an unusual MAC it is kept visible on purpose. Check with `Get-NetAdapter | ft Name,InterfaceDescription,MacAddress` (Windows) or `ip -brief link` (Linux) and open an issue with those details.
- **Combiner shows "—" for an adapter**: nothing measures it right now (idle, or only single-connection jobs). It is not a fault.

## Database
- **History looks empty after a crash**: a corrupt `downloads.db` is renamed to `downloads.db.corrupt-<time>` in `~/NexusDownloader/` and a new one is created. Keep the renamed file if you want to recover rows with `sqlite3`.

## GUI
- **Light/System theme wrong after changing OS theme**: System mode follows the OS live; if it doesn't, choose Light or Dark in Settings → Appearance and report the OS/Qt version.
- **Animations feel heavy**: Settings → Appearance → Reduced motion.

Still stuck? Open a bug report (sanitised logs, no tokens or signed URLs).

## Packaged application troubleshooting

Keep the complete portable directory together. For AppImage execution without FUSE, use `APPIMAGE_EXTRACT_AND_RUN=1` as described in the [packaging guide](docs/PACKAGING.md). macOS build artifacts use ad-hoc signing for testing. Check the published release notes for trusted signing and compatible versions before installation.
