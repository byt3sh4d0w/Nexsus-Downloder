import os
import hashlib
import re
import sys
import warnings

from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import downloader as D
from core import scheduler as S
from core.network_monitor import NetworkMonitor, is_virtual
from core.links import magnet_info_hash
from core.security import safe_filename, validate_download_url

MB = 1_000_000
A, B, C, E, F, G = [chr(65 + i) for i in range(6)]  # IPS aliases

norm = str(os.path.normpath).replace(os.sep, "/")

M = MockV


class MockV:
    def __init__(self):
        self.blob = None
        self.etag = "v1"
        self.mtime = "Mon, 01 Jan 2024 00:00:00 GMT"
        self.rates = {}
        self.cap = None
        self.lock = threading.Lock()
        self.nxt = {}
        self.served = {}
        self.requests = 0
        self.range_requests = 0
        self.dead = set()
        self.ignore_range = self.bad_range = self.no_etag = False
        self.truncate_every = self.flaky_pct = 0
        self.change_after = None
        self.new_blob = None
        self.stall_ip = None
        self.rng = random.Random(7)

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def do_HEAD(self): self.serve(True)
            def do_GET(self): self.serve(False)

            def serve(self, head):
                ip = self.client_address[0]
                if self.path.startswith("/r"):
                    self.send_response(302); self.send_header("Location", "/f"); self.send_header("Content-Length", "0"); self.end_headers(); return
                with sys.lock:
                    sys.requests += 1
                    rng = self.headers.get("Range")
                    if rng and not head: sys.range_requests += 1
                    if sys.change_after is not None and sys.range_requests > sys.change_after and sys.new_blob is not None:
                        sys.blob, sys.new_blob, sys.etag = sys.new_blob, None, '"v2"'
                    blob, etag = sys.blob, sys.etag
                    flaky = sys.flaky_pct and sys.rng.randrange(100) < sys.flaky_pct and not head
                    trunc = bool(sys.truncate_every and rng and sys.range_requests % sys.truncate_every == 0)
                if ip in sys.dead:
                    self.connection.close(); self.close_connection = True; return
                if flaky:
                    self.send_response(503); self.send_header("Content-Length", "0"); self.end_headers(); return
                size = len(blob); a, b, code = 0, size - 1, 200
                if rng and not sys.ignore_range:
                    s, e = rng.split("=")[1].split("-"); a = int(s); b = int(e) if e else size - 1; code = 206
                    if a >= size:
                        self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.send_header("Content-Length", "0"); self.end_headers(); return
                self.send_response(code); self.send_header("Content-Length", str(b - a + 1)); self.send_header("Accept-Ranges", "bytes")
                if not sys.no_etag: self.send_header("ETag", etag)
                self.send_header("Last-Modified", sys.mtime)
                if code == 206:
                    self.send_header("Content-Range", f"bytes {a + (1 if sys.bad_range else 0)}-{b}/{size}")
                self.end_headers()
                if head: return
                limit = a + (b - a + 1) // 2 if trunc else b + 1
                try:
                    pos = a
                    while pos < limit:
                        if ip in sys.dead:
                            self.connection.close(); self.close_connection = True; return
                        n = min(32768, limit - pos); sys.pace(ip, n)
                        self.wfile.write(blob[pos:pos + n]); pos += n
                        with sys.lock: sys.served[ip] = sys.served.get(ip, 0) + n
                    if trunc: self.connection.close(); self.close_connection = True
                except OSError:
                    pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H); self.srv.daemon_threads = True
        self.srv_srv = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.srv_srv.start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/f"

    def pace(self, ip, n):
        buckets = [(ip, self.rates.get(ip))] + ([("*", self.cap)] if self.cap else [])
        delay = 0.0
        with self.lock:
            now = time.time()
            for k, r in buckets:
                if not r: continue
                t = max(now, self.nxt.get(k, 0.0)); self.nxt[k] = t + n / r; delay = max(delay, t - now)
        if delay > 0: time.sleep(delay)

    def close(self): self.srv.shutdown(); self.srv.server_close()


def make_downloader(D, sim, ips, connections=8, **kw):
    """Downloader whose 'local adapters' are the simulated source IPs."""
    out = os.path.join(tempfile.mkdtemp(), "f.bin")
    j = D.Downloader(sim.url, out, connections, network_ips=ips, **kw)
    j._local_ipv4s = lambda: set([f"127.0.0.{i}" for i in range(2, 12)]) | {"127.0.0.1"}
    return j, out


def run(D, sim, ips, connections=8, timeout=120, expect_sha=None, **kw):
    """-> (job, seconds, intact)"""
    j, out = make_downloader(D, sim, ips, connections, **kw)
    t = time.time(); j.start(); j.wait(timeout); dt = time.time() - t
    ok = os.path.exists(out) and hashlib.sha256(open(out, "rb").read()).hexdigest() == (expect_sha or sim.sha())
    return j, dt, ok