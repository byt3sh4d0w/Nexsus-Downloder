"""Exercise the frozen GUI and bundled libraries with disposable data."""
import ctypes
import hashlib
import json
import os
import ssl
import sys
import tempfile
import time
import traceback
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import certifi
import httpx
import psutil
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QPixmap

from core.downloader import Downloader
from core import security
from core.security import DestinationPolicy
from core.version import APP_VERSION


class SilentHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def cpu_seconds(process: psutil.Process) -> float:
    usage = process.cpu_times()
    return usage.user + usage.system


def verify_qt_replacement(path: str, expected_digest: str) -> None:
    library = Path(path).resolve(strict=True)
    with library.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_digest:
            raise RuntimeError("QtCore replacement hash does not match")
    if sys.platform == "win32":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
        kernel.GetModuleHandleW.restype = ctypes.c_void_p
        kernel.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
        kernel.GetModuleFileNameW.restype = ctypes.c_uint32
        handle = kernel.GetModuleHandleW(library.name)
        buffer = ctypes.create_unicode_buffer(32768)
        length = kernel.GetModuleFileNameW(handle, buffer, len(buffer)) if handle else 0
        loaded = [buffer.value] if 0 < length < len(buffer) else []
    elif sys.platform == "darwin":
        images = ctypes.CDLL(None)
        images._dyld_image_count.restype = ctypes.c_uint32
        images._dyld_get_image_name.argtypes = [ctypes.c_uint32]
        images._dyld_get_image_name.restype = ctypes.c_char_p
        loaded = [os.fsdecode(name) for idx in range(images._dyld_image_count())
                  if (name := images._dyld_get_image_name(idx))]
    else:
        loaded = [entry.path for entry in psutil.Process().memory_maps()]
    if library not in {Path(name).resolve() for name in loaded if Path(name).is_absolute()}:
        raise RuntimeError(f"The loader did not map the replacement QtCore: {library}")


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


def verify_https(profile: Path, fixture: Path) -> None:
    cert = fixture / "cert.pem"
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, fixture / "key.pem")
    handler = partial(SilentHandler, directory=str(profile / "served"))
    payload = (profile / "served/smoke.bin").read_bytes()
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"https://127.0.0.1:{server.server_port}/smoke.bin"
            policy = DestinationPolicy(allow_loopback=True)
            untrusted = ssl.create_default_context(cafile=certifi.where())
            with patch.object(security, "_SHARED_SSL_CTX", untrusted), security.build_safe_http_client(policy=policy) as client:
                try:
                    client.get(url)
                except httpx.ConnectError as error:
                    if "certificate" not in str(error).lower():
                        raise
                else:
                    raise RuntimeError("Packaged TLS client accepted an untrusted certificate")
            trusted = ssl.create_default_context(cafile=str(cert))
            destination = profile / "https.bin"
            with patch.object(security, "_SHARED_SSL_CTX", trusted):
                job = Downloader(url, str(destination), connections=1, destination_policy=policy,
                                 expected_sha256=hashlib.sha256(payload).hexdigest())
                job.start()
                job.wait(20)
                if job.is_alive():
                    job.stop()
                    job.wait(5)
                    raise RuntimeError("Packaged HTTPS check timed out")
                if not destination.is_file() or destination.read_bytes() != payload or not job.info.tls_verified:
                    raise RuntimeError(f"Packaged HTTPS payload failed verification: {job.info.error}")
        finally:
            server.shutdown()
            thread.join(5)


def verify_torrent(profile: Path) -> None:
    import libtorrent as lt
    from core.torrent import TorrentManager

    seed_path = profile / "seed"
    seed_path.mkdir()
    name = "fixture.bin"
    payload = bytes(range(256)) * 4096
    (seed_path / name).write_bytes(payload)
    storage = lt.file_storage()
    lt.add_files(storage, str(seed_path / name))
    torrent = lt.create_torrent(storage, piece_size=65536, flags=lt.create_torrent.v1_only)
    lt.set_piece_hashes(torrent, str(seed_path))
    metadata = profile / "fixture.torrent"
    metadata.write_bytes(lt.bencode(torrent.generate()))

    seed = lt.session({"listen_interfaces": "127.0.0.1:0", "enable_dht": False,
                       "enable_lsd": False, "enable_upnp": False, "enable_natpmp": False})
    params = lt.add_torrent_params()
    params.ti = lt.torrent_info(str(metadata))
    params.save_path = str(seed_path)
    seed_handle = seed.add_torrent(params)
    deadline = time.monotonic() + 10
    while not (seed.listen_port() and seed_handle.status().is_seeding):
        if time.monotonic() >= deadline:
            raise RuntimeError("Bundled libtorrent seeder did not become ready")
        time.sleep(0.05)

    destination = profile / "torrent-download"
    manager = TorrentManager(0, cache_dir=profile / "resume", enable_discovery=False)
    try:
        key, handle = manager.add(str(metadata), str(destination), paused=True)
        if not manager.is_paused(key):
            raise RuntimeError("Bundled torrent failed to start paused")
        manager.resume(key)
        handle.connect_peer(("127.0.0.1", seed.listen_port()))
        deadline = time.monotonic() + 20
        while manager.status(key).state != "SEEDING":
            if time.monotonic() >= deadline:
                raise RuntimeError("Bundled torrent download timed out")
            time.sleep(0.05)
        if (destination / name).read_bytes() != payload:
            raise RuntimeError("Bundled torrent payload did not match")
    finally:
        manager.shutdown()
        seed.pause()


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
                    verify_torrent(profile)
                    result["torrent_loopback"] = "passed"
                    fixture = os.environ.get("NEXUS_SMOKE_TLS_DIR")
                    if fixture:
                        verify_https(profile, Path(fixture))
                        result["https_loopback"] = "passed"
                    replacement = os.environ.get("NEXUS_SMOKE_QT_REPLACEMENT")
                    if replacement:
                        verify_qt_replacement(replacement, os.environ["NEXUS_SMOKE_QT_REPLACEMENT_SHA256"])
                        result["qt_replacement"] = "passed"
                except Exception:
                    result = {"status": "failed", "traceback": traceback.format_exc()}
                report_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
                window.close()
                window.db.conn.close()
                app.exit(0 if result["status"] == "passed" else 1)

            main_window.run(on_ready=inspect)
