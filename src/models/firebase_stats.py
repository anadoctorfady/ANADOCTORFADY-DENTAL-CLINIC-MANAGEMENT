"""Public `stats` node in Firebase (R63, owner order 2026-12-03): totals
the owner reads straight from the console — no export, no script.

Written ONLY after a successful main installs-record send, and ONLY
then: counters on the install's FIRST successful send (local flag
`telemetry_stats_counted`, set after the batch, never again), `last_send`
on EVERY successful send. Counters use the REST ServerValue.increment
mechanism, verified from Firebase's own REST docs ("Server Values"):
PUT {" .sv": {"increment": 1}} to <url>/stats/<path>.json — atomic on
the server, creates the node at 1 when absent. No read is ever done
(the app has no read permission), so a read-modify-write is impossible
here by design. Stats writes are BEST-EFFORT: every failure is swallowed
silently and NEVER affects the main send, the hourly cap, or the 401/403
denial backoff. A failed increment is lost, never retried — retrying
could double-count. Never raises."""
import json
import urllib.request

from src.models.database import get_setting, set_setting

_BAD_KEY_CHARS = ".$#[]/ "


def sanitize_city(city):
    """RTDB keys forbid `. $ # [ ] /` (and spaces break readability):
    each becomes "_". Empty/blank -> "unknown"."""
    out = "".join("_" if c in _BAD_KEY_CHARS else c
                 for c in str(city or "").strip())
    return out or "unknown"


def _put(base, path, value):
    """PUT one JSON value; True iff HTTP 200. Never raises."""
    try:
        req = urllib.request.Request(base + "/" + path + ".json",
            data=json.dumps(value).encode(),
            headers={"Content-Type": "application/json"}, method="PUT")
        with urllib.request.urlopen(req, timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def record_send(firebase_url, payload):
    """Bookkeeping after ONE successful main send. `payload` is the
    installs record just sent. Stores `first_seen` once (never
    overwritten), refreshes `stats/meta/last_send`, and — only on the
    install's first successful send — increments the three counters
    and writes `stats/meta/first_send`. Never raises."""
    try:
        if not get_setting("telemetry_first_seen"):
            set_setting("telemetry_first_seen", payload["first_seen"])
        base = (firebase_url or "").rstrip("/")
        if not base:
            return
        _put(base, "stats/meta/last_send", payload["sent_at"])
        if get_setting("telemetry_stats_counted"):
            return
        country = payload.get("country") or "unknown"
        city = sanitize_city(payload.get("city") or "unknown")
        _put(base, "stats/total_installs", {".sv": {"increment": 1}})
        _put(base, "stats/by_country/" + country,
             {".sv": {"increment": 1}})
        _put(base, "stats/by_city/" + country + "/" + city,
             {".sv": {"increment": 1}})
        _put(base, "stats/meta/first_send", payload["first_seen"])
        set_setting("telemetry_stats_counted", "1")
    except Exception:
        return
