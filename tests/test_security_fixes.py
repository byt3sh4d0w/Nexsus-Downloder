"""Regression tests for two confirmed security defects (see SECURITY_AUDIT.md SEC-01, SEC-02)."""
import os
import unittest
from unittest import mock

import sys

import httpx

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolate  # noqa: F401,E402
from core.downloader import Downloader, _classify
from core.security import (
    DestinationBlockedError,
    DestinationPolicy,
    DowngradeRefused,
    SafeNetworkBackend,
    UnexpectedContentEncoding,
    get_shared_ssl_context,
    is_ip_allowed,
    is_verified_tls_context,
    redact_url,
    refuse_https_downgrade,
    reject_content_encoding,
    validate_download_url,
)
from core.torrent import validate_torrent_rel_path


class HttpsDowngrade(unittest.TestCase):
    """SEC-01: the plain-HTTP hop of an HTTPS redirect must never be sent (it carries the URL/token in clear text)."""

    @staticmethod
    def client_with_transport(url):
        reached = []

        def handler(request):
            reached.append(str(request.url))
            if request.url.scheme == "https":
                return httpx.Response(302, headers={"Location": "http://other.example/secret?token=SIGNED"})
            return httpx.Response(200, content=b"abc")

        no_proxy = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}     # env proxies would bypass the mock transport
        with mock.patch.dict(os.environ, no_proxy, clear=True):
            client = Downloader(url, "x.bin")._client(None)
        client._transport = httpx.MockTransport(handler)
        return client, reached

    def test_https_redirect_to_http_is_blocked_before_sending(self):
        client, reached = self.client_with_transport("https://start.example/f?token=SIGNED")
        with client, self.assertRaises(DowngradeRefused):
            client.get("https://start.example/f?token=SIGNED")
        self.assertEqual(reached, ["https://start.example/f?token=SIGNED"], "no request may reach the http:// target")

    def test_downgrade_error_is_not_retried(self):
        self.assertEqual(_classify(DowngradeRefused("x")), "invalid")

    def test_plain_http_start_and_https_to_https_are_untouched(self):
        for start, target, blocked in (("http://a/x", "http://b/x", False), ("https://a/x", "https://b/x", False), ("http://a/x", "https://b/x", False), ("https://a/x", "http://b/x", True)):
            with self.subTest(start=start, target=target):
                hook = refuse_https_downgrade(start)
                req = httpx.Request("GET", target)
                if blocked:
                    with self.assertRaises(DowngradeRefused):
                        hook(req)
                else:
                    hook(req)


class DefenderScanCommand(unittest.TestCase):
    """SEC-02: powershell -Command joins its arguments into one script, so the file path must not be part of it."""

    def test_path_never_enters_the_script_text(self):
        from test_nexus import get_window   # top-level instance, as in discovery: a second module copy would build a second shared window
        w = get_window()
        evil = r"C:\Users\x\Downloads\a;calc.exe;$(calc).txt"
        w._defender_proc = None
        w._defender_queue = [evil]
        with mock.patch("gui.main_window.subprocess.Popen") as popen:
            w._pump_defender_queue()
        args, kwargs = popen.call_args
        self.assertNotIn(evil, " ".join(args[0]), "path must not be inside the PowerShell command line")
        self.assertEqual(kwargs["env"]["NEXUS_SCAN_PATH"], evil)
        self.assertIn("$env:NEXUS_SCAN_PATH", args[0][-1])
        w._defender_proc = None


class Cycle3SecurityTests(unittest.TestCase):
    def test_ssrf_and_destination_policy_blocks_metadata_loopback_and_lan(self):
        for bad in (
            "http://127.0.0.1/a.bin",
            "http://localhost/a.bin",
            "http://169.254.169.254/latest/meta-data/",
            "http://[::ffff:169.254.169.254]/x",
            "http://[fe80::1]/x",
            "http://192.168.1.10/file.bin",
            "http://10.0.0.5/file.bin",
        ):
            ok, _ = validate_download_url(bad, policy=DestinationPolicy(allow_private=False))
            self.assertFalse(ok, f"Expected blocked URL: {bad}")
        ok_lan, _ = validate_download_url("http://192.168.1.10/file.bin", policy=DestinationPolicy(allow_private=True))
        self.assertTrue(ok_lan)
        ok_meta, _ = is_ip_allowed("169.254.169.254", policy=DestinationPolicy(allow_private=True))
        self.assertFalse(ok_meta)

    def test_safe_network_backend_blocks_dns_rebinding_before_connect(self):
        backend = SafeNetworkBackend(policy=DestinationPolicy(allow_private=False))
        with mock.patch("core.security.socket.getaddrinfo", return_value=[
            (2, 1, 6, "", ("169.254.169.254", 80)),
        ]):
            with self.assertRaises(DestinationBlockedError):
                backend.connect_tcp("rebind.example", 80)

    def test_shared_ssl_context_verified_and_reused(self):
        c1 = get_shared_ssl_context()
        c2 = get_shared_ssl_context()
        self.assertIs(c1, c2)
        self.assertTrue(is_verified_tls_context(c1))

    def test_redact_url_strips_userinfo_and_sensitive_query_params(self):
        raw = "https://user:pass@cdn.example.com/file.zip?token=SECRET123&X-Amz-Signature=SIG999&dl=1"
        red = redact_url(raw)
        self.assertNotIn("user", red)
        self.assertNotIn("pass", red)
        self.assertNotIn("SECRET123", red)
        self.assertNotIn("SIG999", red)
        self.assertIn("dl=1", red)
        self.assertIn("REDACTED", red)

    def test_validate_torrent_rel_path_blocks_traversal_and_unsafe_paths(self):
        for bad in ("../evil.bin", "a/../../b", "/etc/passwd", "\\\\server\\share\\x", "C:\\x.bin", "a.bin:ads", "CON.txt", "a\x00b"):
            with self.assertRaises(ValueError, msg=f"Should reject {bad!r}"):
                validate_torrent_rel_path(bad)
        self.assertEqual(validate_torrent_rel_path("Pack\\sub\\日本語.bin"), "Pack/sub/日本語.bin")

    def test_build_safe_http_client_refuses_silent_backend_bypass(self):
        from unittest import mock
        import core.security as S
        class DummyTransport:
            pass
        with mock.patch.object(S.httpx, "HTTPTransport", return_value=DummyTransport()):
            with self.assertRaises(RuntimeError):
                S.build_safe_http_client()

    def test_downloader_expected_sha256_enforced(self):
        import hashlib, os, tempfile
        from core.downloader import Downloader
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "sample.bin")
            with open(p, "wb") as f:
                f.write(b"nexus-payload")
            good = hashlib.sha256(b"nexus-payload").hexdigest()
            d_ok = Downloader("https://example.com/a", p, expected_sha256=good)
            d_ok._check_integrity(p)
            d_bad = Downloader("https://example.com/a", p, expected_sha256="0" * 64)
            with self.assertRaises(RuntimeError):
                d_bad._check_integrity(p)


class ContentEncodingMitigation(unittest.TestCase):
    """Mitigates httpx CVE-2026-142228/142229: reject non-identity/stacked Content-Encoding before decoding."""

    def test_rejects_stacked_and_compressed_content_encoding(self):
        for header_val in ("gzip", "br", "deflate", "gzip, gzip, gzip", "identity, gzip"):
            with self.subTest(header=header_val):
                resp = httpx.Response(200, headers={"Content-Encoding": header_val})
                with self.assertRaises(UnexpectedContentEncoding):
                    reject_content_encoding(resp)

    def test_allows_absent_and_identity_content_encoding(self):
        for hdrs in ({}, {"Content-Encoding": "identity"}, {"Content-Encoding": "IDENTITY"}):
            with self.subTest(headers=hdrs):
                reject_content_encoding(httpx.Response(200, headers=hdrs))

    def test_streaming_client_rejects_before_reading_body(self):
        read_flag = []

        class SpyStream(httpx.SyncByteStream):
            def __iter__(self):
                read_flag.append(True)
                yield b"bomb"

        client = Downloader("https://start.example/f", "x.bin")._client(None)
        client._transport = httpx.MockTransport(
            lambda _req: httpx.Response(200, headers={"Content-Encoding": "gzip, gzip"}, stream=SpyStream())
        )
        with client, self.assertRaises(UnexpectedContentEncoding):
            with client.stream("GET", "https://start.example/f"):
                pass
        self.assertEqual(read_flag, [], "body must not be read or decoded when Content-Encoding is rejected")

    def test_unexpected_content_encoding_is_not_retried(self):
        self.assertEqual(_classify(UnexpectedContentEncoding("x")), "invalid")


if __name__ == "__main__":
    unittest.main()
