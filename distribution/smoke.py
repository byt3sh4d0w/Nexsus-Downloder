"""Exercise the frozen GUI and bundled libraries with disposable data."""
import hashlib
import json
import ssl
import tempfile
import time
import traceback
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import certifi
import psutil
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QPixmap

from core.downloader import Downloader
from core.security import DestinationPolicy
from core.version import APP_VERSION


class SilentHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def cpu_seconds(process: psutil.Process) -> float:
    usage = process.cpu_times()
    return usage.user + usage.system


def verify_transfer(profile: Path) -> None:
    source = profile / "served"
    source.mkdir()
    payload = bytes(range(256)) * 4096
    (source / "smoke.bin").write_bytes(payload)
    destination = profile / "received.bin"
    handler = partial(SilentHandler, directory=str(source))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            job = Downloader(
                f"http://127.0.0.1:{server.server_port}/smoke.bin", str(destination),
                connections=1, destination_policy=DestinationPolicy(allow_loopback=True),
                expected_sha256=hashlib.sha256(payload).hexdigest(),
            )
            job.start()
            job.wait(20)
            if not destination.is_file() or destination.read_bytes() != payload:
                job.stop()
                job.wait(5)
                raise RuntimeError("Packaged HTTP transfer did not produce the verified payload")
        finally:
            server.shutdown()
            thread.join(5)


def run_smoke(report: str, started: float) -> None:
    report_path = Path(report).resolve()
    with tempfile.TemporaryDirectory(prefix="nexus-package-smoke-") as folder:
        profile = Path(folder).resolve()
        with patch.object(Path, "home", return_value=profile):
            # Import after isolating the existing home-relative application paths.
            from gui import main_window
            from database.db import Database

            def inspect(app, window):
                try:
                    shown = time.perf_counter()
                    if not window.isVisible() or window.windowIcon().isNull():
                        raise RuntimeError("GUI window or application icon failed to load")
                    if window.torrent_manager is None:
                        raise RuntimeError("Bundled libtorrent failed to initialize")
                    if QPixmap(str(main_window.ASSETS / "logo.png")).isNull():
                        raise RuntimeError("Bundled image could not be decoded")
                    if ssl.create_default_context(cafile=certifi.where()).cert_store_stats()["x509_ca"] < 1:
                        raise RuntimeError("Bundled trust store is empty")
                    if not psutil.net_if_addrs():
                        raise RuntimeError("Adapter enumeration returned no interfaces")
                    window.nav_buttons["networks"].click()
                    if not window.net_table.isVisible():
                        raise RuntimeError("Networks page failed to render")
                    main_window.apply_theme(app, {**window.settings, "theme": "light"})
                    app.processEvents()
                    main_window.save_settings(window.settings)
                    if not main_window.SETTINGS_PATH.is_file():
                        raise RuntimeError("Settings were not persisted")
                    path = profile / "history-file"
                    identifier = window.db.add("https://example.test/fixture", path.name, str(path))
                    reopened = Database()
                    try:
                        if reopened.get(identifier)["path"] != str(path):
                            raise RuntimeError("SQLite history did not survive reconnection")
                    finally:
                        reopened.conn.close()
                    process = psutil.Process()
                    loop = QEventLoop()
                    idle_start = time.perf_counter()
                    idle_cpu = cpu_seconds(process)
                    QTimer.singleShot(1000, loop.quit)
                    loop.exec()
                    idle_elapsed = time.perf_counter() - idle_start
                    idle_cpu_percent = (cpu_seconds(process) - idle_cpu) / idle_elapsed * 100
                    memory = process.memory_info().rss
                    transfer_cpu = cpu_seconds(process)
                    transfer_start = time.perf_counter()
                    verify_transfer(profile)
                    result = {
                        "status": "passed", "version": APP_VERSION, "qt_platform": app.platformName(),
                        "python_to_window_seconds": round(shown - started, 4),
                        "idle_sample_seconds": round(idle_elapsed, 3),
                        "idle_cpu_percent_one_core": round(idle_cpu_percent, 2), "idle_rss_bytes": memory,
                        "fixture_elapsed_seconds": round(time.perf_counter() - transfer_start, 4),
                        "fixture_cpu_seconds": round(cpu_seconds(process) - transfer_cpu, 4),
                        "fixture_end_rss_bytes": process.memory_info().rss,
                    }
                except Exception:
                    result = {"status": "failed", "traceback": traceback.format_exc()}
                report_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
                window.close()
                window.db.conn.close()
                app.exit(0 if result["status"] == "passed" else 1)

            main_window.run(on_ready=inspect)
