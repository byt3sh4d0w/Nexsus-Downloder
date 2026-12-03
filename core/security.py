from urllib.parse import urlparse
import re

ALLOWED_SCHEMES = {"http", "https"}
MAX_REDIRECTS = 10

def validate_download_url(url: str) -> tuple[bool, str]:
    """Validate a user-supplied download URL without attempting a network request."""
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
    # Reject credentials embedded in the URL; they can leak through logs/history.
    if p.username is not None or p.password is not None:
        return False, "URLs containing embedded usernames/passwords are not allowed."
    if len(value) > 8192:
        return False, "URL is too long."
    return True, "OK"

def safe_filename(name: str) -> str:
    """Prevent path traversal and invalid Windows filename characters."""
    name = (name or "download").replace('\\', '_').replace('/', '_')
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip().rstrip('.')
    if not name:
        name = "download"
    reserved = {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}
    stem = name.split('.',1)[0].upper()
    if stem in reserved:
        name = '_' + name
    return name[:240]

def transport_label(url: str) -> str:
    return "HTTPS / TLS" if urlparse(url).scheme.lower() == "https" else "HTTP (unencrypted)"
