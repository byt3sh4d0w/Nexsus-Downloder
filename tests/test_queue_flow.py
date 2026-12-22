"""GUI queue-cap regression: real MainWindow + loopback HTTP fixture at simul=2."""
import hashlib, os, shutil, sys, tempfile, threading, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolate  # noqa: F401  (HOME/XDG isolation must precede database/gui imports)
import test_nexus as TN
from test_nexus import BLOB, BLOB_SHA, Srv, reset
from test_ui import wait_for

from PySide6.QtWidgets import QMessageBox

HELD_PRELUDE = 256 * 1024
RELEASE_TIMEOUT = 60


class QueueFixture:
    KEYS = ("finish", "hold", "queued")

    def __init__(self):
        self.started = {key: threading.Event() for key in self.KEYS}
        self.release = {key: threading.Event() for key in self.KEYS}
        self.release_timed_out = threading.Event()

    def release_all(self):
        for event in self.release.values():
            event.set()


class QueueFlowHandler(TN.H):
    def do_GET(self):
        fixture = getattr(self.server, "fixture", None)
        if fixture is None:
            return super().do_GET()
        key = self.path.lstrip("/").split("/", 1)[0]
        if key in QueueFixture.KEYS:
            return self._held_get(fixture, key)
        return super().do_GET()

    def _held_get(self, fixture, key):
        size = len(BLOB)
        a, b, code = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng:
            start, end = rng.split("=")[1].split("-")
            a = int(start)
            b = int(end) if end else size - 1
            code = 206
            if a >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        self.send_response(code)
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Accept-Ranges", "bytes")
        if code == 206:
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.end_headers()

        body = BLOB[a:b + 1]
        try:
            self.wfile.write(body[:HELD_PRELUDE])
            self.wfile.flush()
        except OSError:
            return
        fixture.started[key].set()
        if not fixture.release[key].wait(timeout=RELEASE_TIMEOUT):
            fixture.release_timed_out.set()
            self.close_connection = True
            return
        try:
            for pos in range(HELD_PRELUDE, len(body), 65536):
                self.wfile.write(body[pos:pos + 65536])
        except OSError:
            pass


class QueueFixtureTests(unittest.TestCase):
    def test_expired_release_wait_is_bounded_and_reported(self):
        fixture = QueueFixture()
        release = mock.Mock(spec=threading.Event)
        release.wait.return_value = False
        fixture.release["hold"] = release
        handler = mock.Mock(spec=QueueFlowHandler)
        handler.headers = {}
        handler.wfile = mock.Mock()
        QueueFlowHandler._held_get(handler, fixture, "hold")
        self.assertTrue(release.wait.call_args.kwargs.get("timeout"))
        self.assertTrue(fixture.release_timed_out.is_set())
        self.assertTrue(handler.close_connection)

    def test_job_stop_failure_still_releases_held_handlers(self):
        test = QueueFlowTests()
        test.fixture = QueueFixture()
        job = mock.Mock()
        job.stop.side_effect = RuntimeError("fixture stop failed")
        test.win = mock.Mock(jobs={1: job})
        test._old_simul = 2
        with self.assertRaisesRegex(RuntimeError, "fixture stop failed"):
            test.tearDown()
        self.assertTrue(all(event.is_set() for event in test.fixture.release.values()))


class QueueFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._patches = [mock.patch.object(QMessageBox, name, lambda *a, **k: None)
                        for name in ("warning", "information", "critical")]
        for patch in cls._patches:
            patch.start()
        cls.win = TN.get_window()

    @classmethod
    def tearDownClass(cls):
        for patch in cls._patches:
            patch.stop()

    def setUp(self):
        self.fixture = QueueFixture()
        self.addCleanup(self._assert_release_did_not_time_out)
        self.srv = Srv(QueueFlowHandler).__enter__()
        self.addCleanup(self.srv.__exit__, None, None, None)
        self.addCleanup(self.fixture.release_all)
        self.srv.s.fixture = self.fixture
        reset()
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        w = self.win
        for job in list(w.jobs.values()):
            job.stop()
            job.wait(5)
        for row in list(w.db.all()):
            w.db.delete_download(row["id"])
        w.db.conn.execute("DELETE FROM pending_cleanup")
        w.db.conn.commit()
        TN.clear_rows(w)
        w.search.setText("")
        w.chips["all"].click()
        w.nav_buttons["downloads"].click()
        self._old_simul = w.simul.value()
        w.simul.setValue(2)

    def tearDown(self):
        w = self.win
        self.fixture.release_all()
        try:
            for job in list(w.jobs.values()):
                job.stop()
                job.wait(5)
            for row in list(w.db.all()):
                w.db.delete_download(row["id"])
            TN.clear_rows(w)
            w.refresh_history()
        finally:
            w.simul.setValue(self._old_simul)

    def _assert_release_did_not_time_out(self):
        self.assertFalse(self.fixture.release_timed_out.is_set(),
                         f"loopback handler waited {RELEASE_TIMEOUT} seconds for a fixture release")

    def status(self, rid):
        return self.win.table.status_of(rid)

    @staticmethod
    def file_sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    def add_queued(self, name, key):
        path = os.path.join(self.d, name)
        rid = self.win.db.add(self.srv.url("/" + key), name, path, size=len(BLOB), connections=1)
        self.win.add_row(rid, dict(self.win.db.get(rid)), restored=True)
        return rid, path

    def test_queue_cap_holds_third_row_and_promotes_after_completion(self):
        w = self.win
        self.assertTrue(wait_for(lambda: w._network_ready_for_autostart(), 5), "network readiness gate never opened")
        self.assertEqual((w.simul.value(), int(w.settings["simultaneous_files"])), (2, 2))

        rid_finish, finish_path = self.add_queued("finish.bin", "finish")
        rid_hold, _ = self.add_queued("hold.bin", "hold")
        self.assertTrue(wait_for(lambda: self.fixture.started["finish"].is_set() and self.fixture.started["hold"].is_set(), 20),
                        "both admitted downloads did not reach the loopback fixture")
        self.assertTrue(wait_for(lambda: self.status(rid_finish) == "DOWNLOADING" and self.status(rid_hold) == "DOWNLOADING", 10))
        self.assertTrue(wait_for(lambda: (w.jobs.get(rid_finish) and w.jobs[rid_finish].info.done > 0)
                                           and (w.jobs.get(rid_hold) and w.jobs[rid_hold].info.done > 0), 10),
                        "admitted downloads did not transfer fixture bytes")

        rid_wait, _ = self.add_queued("wait.bin", "queued")
        w._ui_tick()
        self.assertEqual(self.status(rid_wait), "QUEUED")
        self.assertEqual(w.db.get(rid_wait)["status"], "QUEUED")
        self.assertNotIn(rid_wait, w.jobs)
        self.assertEqual(w._active_download_count(), 2)
        self.assertEqual(w.db.counts().get("QUEUED", 0), 1)
        self.assertTrue(w.chips["queued"].text().endswith("1"), w.chips["queued"].text())

        self.fixture.release["finish"].set()
        self.assertTrue(wait_for(lambda: self.status(rid_finish) == "COMPLETED" and self.file_sha(finish_path) == BLOB_SHA, 30),
                        "released fixture download did not complete with the expected SHA-256")
        self.assertTrue(wait_for(lambda: self.fixture.started["queued"].is_set() and self.status(rid_wait) == "DOWNLOADING", 15),
                        "queued download was not promoted after a slot freed")
        self.assertIn(rid_wait, w.jobs)
        self.assertEqual(self.status(rid_hold), "DOWNLOADING")
        self.assertEqual(w._active_download_count(), 2)
        self.assertEqual(w.db.counts().get("QUEUED", 0), 0)
        self.assertTrue(wait_for(lambda: w.jobs.get(rid_wait) and w.jobs[rid_wait].info.done > 0, 10),
                        "promoted download did not transfer fixture bytes")
        self.assertEqual(self.status(rid_wait), "DOWNLOADING")
