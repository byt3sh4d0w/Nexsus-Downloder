"""Security policies: URL validation, SSRF/DNS-rebinding defense, TLS & redirect checks, URL redaction."""
import ipaddress
import re
import socket
import ssl
import threading
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpcore
import httpx

ALLOWED_SCHEMES = {"http", "https"}
MAX_REDIRECTS = 10

_SSL_CTX_LOCK = threading.Lock()
_SHARED_SSL_CTX = None

_TEST_LOOPBACK_LOCK = threading.Lock()
_TEST_LOOPBACK_PORTS: set[tuple[str, int]] = set()

_SENSITIVE_QUERY_KEYS = {
    "token", "access_token", "refresh_token", "id_token", "auth", "authorization",
    "sig", "signature", "x-amz-signature", "x-amz-security-token", "x-amz-credential",
    "x-goog-signature", "x-goog-credential", "key", "apikey", "api_key",
    "secret", "client_secret", "password", "passwd", "pwd", "session", "sid", "jwt",
    "sas", "sv", "sr", "sp", "se", "st", "skoid", "sktid",
}


@dataclass(frozen=True)
class DestinationPolicy:
    allow_private: bool = False
    allow_loopback: bool = False


class DestinationBlockedError(ValueError):
    """A download or redirect target violates the network destination security policy."""


class DowngradeRefused(RuntimeError):
    """A redirect tried to move an HTTPS download onto plain HTTP."""


class UnexpectedContentEncoding(RuntimeError):
    """A server sent a non-identity Content-Encoding header when identity was requested."""


def reject_content_encoding(response) -> None:
    """Reject unexpected or stacked Content-Encoding headers (mitigates httpx CVE-2026-142228/142229)."""
    values = [
        v.strip().lower()
        for raw in response.headers.get_list("content-encoding")
        for v in raw.split(",")
        if v.strip()
    ]
    if any(v != "identity" for v in values):
        raise UnexpectedContentEncoding(
            f"Refused: server sent unexpected Content-Encoding ({', '.join(values[:3])})."
        )


def authorize_test_loopback(host: str, port: int) -> None:
    """Register an ephemeral local test server (host, port) for isolated test suites."""
    h = (host or "").strip().lower()
    if h in ("localhost", "127.0.0.1", "::1") or h.startswith("127."):
        with _TEST_LOOPBACK_LOCK:
            _TEST_LOOPBACK_PORTS.add((h, int(port)))


def revoke_test_loopback(host: str, port: int) -> None:
    h = (host or "").strip().lower()
    with _TEST_LOOPBACK_LOCK:
        _TEST_LOOPBACK_PORTS.discard((h, int(port)))


def authorized_loopback(host: str, port: int | None) -> bool:
    if port is None:
        return False
    h = (host or "").strip().lower()
    p = int(port)
    with _TEST_LOOPBACK_LOCK:
        if (h, p) in _TEST_LOOPBACK_PORTS:
            return True
        if h in ("127.0.0.1", "::1", "localhost"):
            return any((cand, p) in _TEST_LOOPBACK_PORTS for cand in ("127.0.0.1", "::1", "localhost"))
    return False


def _unwrap_ip(ip_obj):
    """Unwrap IPv4-mapped IPv6 and 6to4 addresses to their underlying IPv4 where applicable."""
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            return ip_obj.ipv4_mapped
        if ip_obj.sixtofour is not None:
            return ip_obj.sixtofour
    return ip_obj


def is_ip_allowed(ip_str: str, policy: DestinationPolicy | None = None, port: int | None = None, host: str = "") -> tuple[bool, str]:
    policy = policy or DestinationPolicy()
    try:
        raw = ipaddress.ip_address(str(ip_str).split("%", 1)[0])
    except ValueError:
        return False, f"Invalid IP address: {ip_str}"

    for ip in (raw, _unwrap_ip(raw)):
        if ip.is_unspecified:
            return False, "Blocked destination: unspecified IP address."
        if ip.is_multicast:
            return False, "Blocked destination: multicast IP address."
        if ip.is_link_local or (isinstance(ip, ipaddress.IPv6Address) and str(ip).lower().startswith("fd00:ec2:")):
            return False, "Blocked destination: link-local or cloud metadata address."
        if isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"):
            return False, "Blocked destination: carrier-grade NAT address."
        if ip.is_loopback:
            if policy.allow_loopback or authorized_loopback(host or str(ip), port):
                continue
            return False, "Blocked destination: loopback address is not permitted."
        if ip.is_private:
            if not policy.allow_private:
                return False, "Blocked destination: private/LAN address is disabled in Settings."
        elif ip.is_reserved:
            return False, "Blocked destination: reserved IP address."
    return True, "OK"


def validate_and_resolve_destination(
    hostname: str,
    port: int,
    policy: DestinationPolicy | None = None,
) -> list[tuple]:
    """Resolve `hostname` once and reject if ANY returned IP violates `policy`."""
    policy = policy or DestinationPolicy()
    host = (hostname or "").strip()
    if not host:
        raise DestinationBlockedError("URL has no hostname.")

    # Direct IP literal check first
    try:
        ip_lit = ipaddress.ip_address(host.strip("[]").split("%", 1)[0])
        ok, reason = is_ip_allowed(str(ip_lit), policy=policy, port=port, host=host)
        if not ok:
            raise DestinationBlockedError(reason)
        family = socket.AF_INET6 if isinstance(ip_lit, ipaddress.IPv6Address) else socket.AF_INET
        return [(family, socket.SOCK_STREAM, 0, "", (str(ip_lit), int(port)))]
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, int(port), type=socket.SOCK_STREAM)
    except OSError as exc:
        raise DestinationBlockedError(f"DNS resolution failed for {host}: {exc}") from exc
    if not infos:
        raise DestinationBlockedError(f"DNS resolution returned no addresses for {host}.")

    for info in infos:
        addr = info[4][0]
        ok, reason = is_ip_allowed(addr, policy=policy, port=port, host=host)
        if not ok:
            raise DestinationBlockedError(reason)
    return infos


class SafeNetworkBackend(httpcore.SyncBackend):
    """Connects directly to the validated pinned IP at TCP time to prevent DNS rebinding."""

    def __init__(self, policy: DestinationPolicy | None = None, bind_ip: str | None = None):
        super().__init__()
        self.policy = policy or DestinationPolicy()
        self.bind_ip = bind_ip

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        infos = validate_and_resolve_destination(host, int(port), policy=self.policy)
        bind = local_address or self.bind_ip
        last_exc = None
        for _fam, _stype, _proto, _canon, sockaddr in infos:
            try:
                return super().connect_tcp(
                    sockaddr[0],
                    int(sockaddr[1]),
                    timeout=timeout,
                    local_address=bind,
                    socket_options=socket_options,
                )
            except Exception as exc:
                last_exc = exc
        raise last_exc


def get_shared_ssl_context() -> ssl.SSLContext:
    """Return a shared, certificate-verifying SSLContext reused across probes and streams."""
    global _SHARED_SSL_CTX
    if _SHARED_SSL_CTX is None:
        with _SSL_CTX_LOCK:
            if _SHARED_SSL_CTX is None:
                ctx = ssl.create_default_context()
                ctx.verify_mode = ssl.CERT_REQUIRED
                ctx.check_hostname = True
                _SHARED_SSL_CTX = ctx
    return _SHARED_SSL_CTX


def is_verified_tls_context(ctx: ssl.SSLContext | None) -> bool:
    return bool(ctx is not None and ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname)


def validate_download_url(url: str, policy: DestinationPolicy | None = None, resolve_dns: bool = False) -> tuple[bool, str]:
    """Validate a user-supplied download URL and its destination policy."""
    value = (url or "").strip()
    if not value:
        return False, "URL is empty."
    if any(ch.isspace() for ch in value):
        return False, "URL contains whitespace."
    try:
        p = urlparse(value)
    except ValueError as exc:
        return False, f"Invalid URL: {exc}"
    if p.scheme.lower() not in ALLOWED_SCHEMES:
        return False, "Only HTTP and HTTPS download URLs are supported."
    if not p.hostname:
        return False, "URL has no hostname."
    if p.username is not None or p.password is not None:
        return False, "URLs containing embedded usernames/passwords are not allowed."
    if len(value) > 8192:
        return False, "URL is too long."

    port = p.port or (443 if p.scheme.lower() == "https" else 80)
    pol = policy or DestinationPolicy()
    try:
        ip_lit = ipaddress.ip_address(p.hostname.strip("[]").split("%", 1)[0])
        ok, reason = is_ip_allowed(str(ip_lit), policy=pol, port=port, host=p.hostname)
        if not ok:
            return False, reason
    except ValueError:
        if p.hostname.lower() == "localhost" and not (pol.allow_loopback or authorized_loopback("localhost", port)):
            return False, "Blocked destination: localhost is not permitted."
        if resolve_dns:
            try:
                validate_and_resolve_destination(p.hostname, port, policy=pol)
            except DestinationBlockedError as exc:
                return False, str(exc)
    return True, "OK"


def safe_filename(name: str) -> str:
    """Prevent path traversal and invalid Windows filename characters."""
    name = (name or "download").replace("\\", "_").replace("/", "_")
    name = re.sub(r"[\u202a-\u202e\u2066-\u2069]", "", name)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip().rstrip(".")
    if not name:
        name = "download"
    reserved = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
    stem = name.split(".", 1)[0].rstrip().upper()
    if stem in reserved:
        name = "_" + name
    return name[:240].rstrip(". ") or "download"


def refuse_https_downgrade(start_url: str):
    """httpx request hook: an HTTPS link must never be followed onto plain HTTP."""
    start_https = urlparse(start_url).scheme.lower() == "https"

    def hook(request):
        if start_https and request.url.scheme.lower() == "http":
            raise DowngradeRefused("Refused: the server redirected this HTTPS link to an unencrypted HTTP address.")
    return hook


def build_safe_http_client(
    *,
    policy: DestinationPolicy | None = None,
    bind_ip: str | None = None,
    timeout: httpx.Timeout | None = None,
    headers: dict | None = None,
    follow_redirects: bool = True,
    max_redirects: int = MAX_REDIRECTS,
    allow_downgrade: bool = False,
    start_url: str | None = None,
    trust_env: bool = False,
) -> httpx.Client:
    """Create an httpx.Client with shared verified TLS, SafeNetworkBackend, and redirect validation."""
    pol = policy or DestinationPolicy()
    ssl_ctx = get_shared_ssl_context()
    transport = httpx.HTTPTransport(verify=ssl_ctx, local_address=bind_ip or None, retries=0)
    pool = getattr(transport, "_pool", None)
    if pool is None or not hasattr(pool, "_network_backend"):
        raise RuntimeError("Incompatible httpx/httpcore transport: cannot enforce SafeNetworkBackend")
    pool._network_backend = SafeNetworkBackend(policy=pol, bind_ip=bind_ip or None)

    hooks = []
    if start_url and not allow_downgrade:
        hooks.append(refuse_https_downgrade(start_url))

    def _validate_target(request):
        ok, reason = validate_download_url(str(request.url), policy=pol, resolve_dns=False)
        if not ok:
            raise DestinationBlockedError(reason)

    hooks.append(_validate_target)

    return httpx.Client(
        follow_redirects=follow_redirects,
        max_redirects=max_redirects,
        verify=ssl_ctx,
        timeout=timeout or httpx.Timeout(connect=6.0, read=30.0, write=60.0, pool=15.0),
        headers=headers or {},
        event_hooks={"request": hooks, "response": [reject_content_encoding]},
        transport=transport,
        trust_env=trust_env,
    )


def redact_url(url: str) -> str:
    """Return URL with embedded credentials stripped and sensitive query parameters redacted."""
    value = str(url or "").strip()
    if not value:
        return value
    try:
        p = urlparse(value)
    except Exception:
        return value
    if not p.scheme or not p.netloc:
        return value
    host = p.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = f"{host}:{p.port}" if p.port else host
    query = p.query
    if query:
        pairs = parse_qsl(query, keep_blank_values=True)
        redacted = [(k, "REDACTED" if k.lower() in _SENSITIVE_QUERY_KEYS else v) for k, v in pairs]
        query = urlencode(redacted)
    return urlunparse((p.scheme, netloc, p.path, p.params, query, ""))


def transport_label(url: str) -> str:
    return "HTTPS / TLS" if urlparse(url).scheme.lower() == "https" else "HTTP (unencrypted)"
