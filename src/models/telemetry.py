"""Anonymous usage stats: count + country + city + send times ONLY. No patient data here.

SILENT automatic mode — owner's explicit decision (2026-11-05): no consent dialog, no ask-once flow, NO off switch. The app sends ONLY
{install_id, app_version, platform, country, city, first_seen, sent_at} when online. `sent_at` is the UTC send time (ISO 8601) so the owner can
see in Firebase when each install last sent; `first_seen` is the first successful send (stored once, never changed). `country`/`city` come from
the IP first (ipinfo.io/json, no key), falling back to the on-device country and city "unknown". PERIODIC send: at most once per hour per
destination (round 40). RECONNECTION (2026-11-29): on offline→online the watcher sends at once, bypassing the hourly cap, even for a seconds-long
connection. A 401/403 denial backs off for an hour (config error, not a lost connection). Offline the app works fully; sending fails silently.
R63: the app also maintains a public `stats` node (totals per country/city, first/last send) with atomic REST increments — best-effort, never
blocking the main send (see models.firebase_stats).
"""
import json
import threading
import time
import urllib.request
from urllib.error import HTTPError
import uuid
from datetime import date, datetime, timezone

from src.models.database import get_setting, set_setting

APP_VERSION = "2.2.1"
# R61 (owner order 2026-11-30): the owner's own Realtime Database is the
# DEFAULT — fresh installs send from first launch; cleared ("") stays empty.
DEFAULT_FB_URL = "https://anadoctorfady-default-rtdb.firebaseio.com/"
ALLOWED_KEYS = {"install_id", "app_version", "platform", "country", "city", "first_seen", "sent_at"}
TELEMETRY_INTERVAL_HOURS = 1  # R40: owner decision 2026-11-21 (was 4)
TELEMETRY_INTERVAL_SECONDS = TELEMETRY_INTERVAL_HOURS * 3600
INFO_TEXT = ("إحصاء مجهول تلقائي (عدد المستخدمين + البلد + المدينة + وقت الإرسال فقط) عند الاتصال "
    "بالإنترنت، كل ساعة كحد أقصى، ويُرسل فوراً عند عودة الاتصال بعد انقطاع. لا يُرسل أي شيء آخر، ولا بيانات "
    "مرضى أبداً. لا يوجد زر إيقاف — الإحصاء لا يؤثر على المستخدم أو "
    "خصوصيته، فهو عدد ودول ومدن ووقت فقط.")
CONSENT_TEXT = INFO_TEXT  # backwards-compat alias; no consent is asked


def get_or_create_install_id():
    """Random UUID, stored in settings. No name/email/phone anywhere."""
    iid = get_setting("telemetry_install_id")
    try:
        uuid.UUID(str(iid))
        return str(iid)
    except Exception:
        iid = str(uuid.uuid4())
        set_setting("telemetry_install_id", iid)
        return iid


def build_payload():
    """EXACTLY the 7 allowed fields - nothing else, ever."""
    from src.models.geo_country import country_code
    from src.models.geo_ip import location_from_ip
    city, country = location_from_ip()
    sent_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {"install_id": get_or_create_install_id(),
               "app_version": APP_VERSION, "platform": "windows",
               "country": country or country_code(), "city": city or "unknown",
               "first_seen": get_setting("telemetry_first_seen") or sent_at,
               "sent_at": sent_at}
    assert set(payload) == ALLOWED_KEYS, "telemetry payload keys changed!"
    return payload


def is_enabled():
    """Always ON (owner's decision). There is no off switch."""
    return True


def get_url():
    return (get_setting("telemetry_url", "") or "").strip()


def set_url(url):
    set_setting("telemetry_url", (url or "").strip())


def get_firebase_url():
    """Firebase Realtime Database root URL. DEFAULT (R61, owner order
    2026-11-30) is the owner's own DB, so fresh installs send from first
    launch. Stored "" (explicitly cleared) stays empty; a stored custom
    URL is respected. No API key / service account / token."""
    return (get_setting("firebase_url", DEFAULT_FB_URL) or "").strip()


def set_firebase_url(url):
    set_setting("firebase_url", (url or "").strip())


def _last_sent_ts(key="telemetry_last_sent"):
    """Stored epoch timestamp; legacy 'YYYY-MM-DD' still parses."""
    raw = (get_setting(key) or "").strip()
    try:
        return float(raw)
    except Exception:
        pass
    try:
        return datetime.combine(date.fromisoformat(raw),
                                datetime.min.time()).timestamp()
    except Exception:
        return 0.0


def is_due(now=None, key="telemetry_last_sent"):
    """True when the interval passed since the last successful send."""
    now = time.time() if now is None else now
    return (now - _last_sent_ts(key)) >= TELEMETRY_INTERVAL_SECONDS


def is_due_firebase(now=None):
    """Firebase has its own last-sent clock (see maybe_send)."""
    return is_due(now, key="telemetry_last_sent_firebase")


def _denied_recently(key):
    """True while a 401/403 denial backoff (1h) is still running."""
    return (time.time() - _last_sent_ts(key)) < TELEMETRY_INTERVAL_SECONDS


def _post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=3) as resp:
        return resp.status == 200


def _send_firebase():
    """PUT the payload to <firebase_url>/installs/<id>.json.
    Returns "ok" | "denied" (401/403) | "failed" | "skipped".
    Never raises; never blocks the app."""
    url = get_firebase_url()
    if not url:
        return "skipped"
    try:
        payload = build_payload()
    except Exception:
        return "failed"
    target = (url.rstrip("/") + "/installs/" +
              payload["install_id"] + ".json")
    req = urllib.request.Request(target, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            ok = resp.status == 200
    except HTTPError as e:
        return "denied" if e.code in (401, 403) else "failed"
    except Exception:
        return "failed"
    if ok:
        set_setting("telemetry_last_sent_firebase", str(time.time()))
        from src.models.firebase_stats import record_send
        record_send(url, payload)  # R63: stats node, best-effort, never blocks
        return "ok"
    return "failed"


def maybe_send_firebase(force=False):
    """Firebase leg. False if no URL, not due, offline, denied, or any error. A denial is recorded so the watcher backs off for an hour. A forced send bypasses the hourly cap, never the denial backoff. Never raises."""
    if not get_firebase_url():
        return False
    if not force and not is_due_firebase():
        return False
    if force and _denied_recently("telemetry_last_denied_firebase"):
        return False
    status = _send_firebase()
    if status == "denied":
        set_setting("telemetry_last_denied_firebase", str(time.time()))
    return status == "ok"


def maybe_send(force=False):
    """Send at most once per hour, to each destination that is set. False if no URL, not due yet, offline, or any error. Each destination has its
    own last-sent clock, so a failure of one never blocks the other. A forced (reconnection) send bypasses the hourly cap, never a denial backoff. Never raises."""
    sent = False
    url = get_url()
    if url and (force or is_due()) and not (
            force and _denied_recently("telemetry_last_denied")):
        try:
            ok = _post(url, build_payload())
        except HTTPError as e:
            ok = False
            if e.code in (401, 403):
                set_setting("telemetry_last_denied", str(time.time()))
        except Exception:
            ok = False
        if ok:
            set_setting("telemetry_last_sent", str(time.time()))
            sent = True
    if maybe_send_firebase(force=force):
        sent = True
    return sent


def maybe_send_async():
    """Start the watcher (telemetry_watcher) in a daemon thread:
    never blocks startup. The watcher lives in its own module so
    this file stays under the 200-line cap."""
    from src.models.telemetry_watcher import start_watcher
    return start_watcher()
