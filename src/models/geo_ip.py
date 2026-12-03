"""City + country from the public IP address (ipinfo.io), first choice.

Owner's order (2026-11-29): the country must come from the IP, not
only from Windows settings — the console showed "US" from his Region
setting while his real country differs. R63: one HTTPS GET to
https://ipinfo.io/json returns city AND country (no key, 3-second
timeout); the city is approximate (the ISP's city, never an exact
address). Any failure (offline, timeout, non-200, bad body) falls back
silently to the on-device country (models.geo_country) and city
"unknown". Only successful lookups are cached (per launch); a failure
is retried on the next send attempt, so a location learned after a
reconnection is picked up. Never raises. No network in tests — mock
urllib.request.urlopen."""
import json
import urllib.request

URL = "https://ipinfo.io/json"
_CACHE = None


def _reset_cache():
    """Tests only: forget the cached IP location."""
    global _CACHE
    _CACHE = None


def location_from_ip():
    """(city, country) from the public IP, or ("", "") on any failure."""
    global _CACHE
    if _CACHE:
        return _CACHE
    try:
        with urllib.request.urlopen(URL, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        city = str(data.get("city", "") or "").strip()
        code = str(data.get("country", "") or "").strip().upper()
    except Exception:
        return ("", "")
    if len(code) == 2 and code.isalpha():
        _CACHE = (city, code)
        return _CACHE
    return ("", "")


def country_from_ip():
    """2-letter country from the public IP, or "" on any failure."""
    return location_from_ip()[1]
