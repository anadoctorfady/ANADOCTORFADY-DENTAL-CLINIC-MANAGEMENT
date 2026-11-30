"""Country from the public IP address (ipinfo.io), first choice.

Owner's order (2026-11-29): the country must come from the IP, not
only from Windows settings — the console showed "US" from his Region
setting while his real country differs. HTTPS GET, no key, 3-second
timeout; the reply is the 2-letter code as plain text. Any failure
(offline, timeout, non-200, bad body) falls back silently to the
on-device country (models.geo_country). Only successful lookups are
cached (per launch); a failure is retried on the next send attempt,
so a country learned after a reconnection is picked up. Never
raises. No network in tests — mock urllib.request.urlopen."""
import urllib.request

URL = "https://ipinfo.io/country"
_CACHE = None


def _reset_cache():
    """Tests only: forget the cached IP country."""
    global _CACHE
    _CACHE = None


def country_from_ip():
    """2-letter country from the public IP, or "" on any failure."""
    global _CACHE
    if _CACHE:
        return _CACHE
    try:
        with urllib.request.urlopen(URL, timeout=3) as resp:
            code = resp.read().decode("utf-8", "replace").strip().upper()
    except Exception:
        return ""
    if len(code) == 2 and code.isalpha():
        _CACHE = code
        return code
    return ""
