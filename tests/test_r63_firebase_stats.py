"""Round 63 item D: Firebase-visible stats — city + first_seen (5 -> 7
fields) and a public `stats` node (totals per country/city, first/last
send). Counters use REST ServerValue.increment; writes are best-effort."""
import json
import urllib.error
from pathlib import Path
from unittest.mock import patch
from src.models import firebase_stats as S
from src.models import telemetry as T
from src.models.database import get_connection, get_setting, set_setting

ROOT = Path(__file__).resolve().parent.parent
FAKE_FB = "https://example.firebaseio.com"


def _clear(key):
    c = get_connection()
    c.execute("DELETE FROM settings WHERE key=?", (key,))
    c.commit()
    c.close()


def _reset():
    for k in ("telemetry_url", "firebase_url", "telemetry_last_sent",
              "telemetry_last_sent_firebase", "telemetry_last_denied",
              "telemetry_last_denied_firebase", "telemetry_first_seen",
              "telemetry_stats_counted"):
        _clear(k)
    # R64: raw DELETEs bypass set_setting(), so the module-level settings
    # cache can stay stale (WAL mode: the delete lands in -wal and the
    # main-file fingerprint may not move while another connection is
    # open). Drop the cache, or a cleared flag still reads as set and
    # record_send skips the counters (mirror run 2: 1 PUT, not 5).
    from src.models import database
    database._SETTINGS_CACHE = None
    set_setting("telemetry_last_sent", "0")
    set_setting("telemetry_last_sent_firebase", "0")


class _Resp:
    def __init__(self, status=200): self.status = status
    def __enter__(self): return self
    def __exit__(self, *a): return False


def _capture(calls):
    def fake(req, timeout=None): calls.append(req); return _Resp(200)
    return fake


def test_payload_has_city_and_first_seen():
    _reset()
    from src.models import geo_ip
    geo_ip._reset_cache()
    with patch("src.models.geo_ip.location_from_ip", lambda: ("Damascus", "SY")):
        p = T.build_payload()
    assert set(p) == {"install_id", "app_version", "platform", "country",
                      "city", "first_seen", "sent_at"}
    assert p["country"] == "SY" and p["city"] == "Damascus"
    assert p["first_seen"] == p["sent_at"]
    geo_ip._reset_cache()
    _reset()


def test_city_fallback_unknown():
    _reset()
    from src.models import geo_ip
    geo_ip._reset_cache()
    with patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        p = T.build_payload()
    assert p["city"] == "unknown"
    geo_ip._reset_cache()
    _reset()


def test_first_seen_stored_once_and_stable():
    _reset()
    T.set_firebase_url(FAKE_FB)
    calls = []
    with patch("urllib.request.urlopen", _capture(calls)), \
         patch("src.models.geo_ip.location_from_ip", lambda: ("Damascus", "SY")):
        assert T.maybe_send_firebase() is True
        first = get_setting("telemetry_first_seen")
        assert first and first.endswith("Z")
        p2 = T.build_payload()
    assert p2["first_seen"] == first  # stored once, stable across sends
    assert p2["city"] == "Damascus"
    _reset()


def test_stats_written_only_on_first_send():
    _reset()
    T.set_firebase_url(FAKE_FB)
    calls = []
    with patch("urllib.request.urlopen", _capture(calls)), \
         patch("src.models.geo_ip.location_from_ip", lambda: ("New York", "US")):
        assert T.maybe_send_firebase() is True
        first_calls = list(calls)
        set_setting("telemetry_last_sent_firebase", "0")  # due again
        assert T.maybe_send_firebase() is True
        second_calls = calls[len(first_calls):]
    assert len(first_calls) == 6  # installs PUT + 5 stats PUTs
    assert [c.full_url for c in first_calls[1:]] == [
        FAKE_FB + "/stats/meta/last_send.json", FAKE_FB + "/stats/total_installs.json",
        FAKE_FB + "/stats/by_country/US.json", FAKE_FB + "/stats/by_city/US/New_York.json",
        FAKE_FB + "/stats/meta/first_send.json"]
    body = json.loads(first_calls[0].data.decode())
    assert json.loads(first_calls[1].data.decode()) == body["sent_at"]
    for c in first_calls[2:5]:
        assert json.loads(c.data.decode()) == {".sv": {"increment": 1}}
    assert json.loads(first_calls[5].data.decode()) == body["first_seen"]
    assert len(second_calls) == 2  # installs PUT + last_send only
    assert second_calls[1].full_url == FAKE_FB + "/stats/meta/last_send.json"
    _reset()


def test_stats_sanitize_city():
    assert S.sanitize_city("New York") == "New_York"
    assert S.sanitize_city("a.b$c#d[e]f/g") == "a_b_c_d_e_f_g"
    assert S.sanitize_city("") == "unknown" and S.sanitize_city("   ") == "unknown"
    assert S.sanitize_city("Damascus") == "Damascus"


def test_stats_failure_never_blocks_main_send():
    _reset()
    T.set_firebase_url(FAKE_FB)
    calls = []

    def fake(req, timeout=None):
        calls.append(req)
        if len(calls) == 1:
            return _Resp(200)  # main installs PUT succeeds
        raise urllib.error.URLError("stats down")

    with patch("urllib.request.urlopen", fake), \
         patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        assert T.maybe_send_firebase() is True  # main send still counts
    assert T._last_sent_ts("telemetry_last_sent_firebase") > 0
    _reset()


def test_stats_not_written_on_denied_main_send():
    _reset()
    T.set_firebase_url(FAKE_FB)
    err = urllib.error.HTTPError(FAKE_FB, 403, "Denied", {}, None)
    calls = []

    def fake(req, timeout=None):
        calls.append(req)
        raise err

    with patch("urllib.request.urlopen", fake), \
         patch("src.models.geo_ip.location_from_ip", lambda: ("", "")):
        assert T._send_firebase() == "denied"
    assert len(calls) == 1  # only the installs PUT attempt; no stats PUTs
    assert not get_setting("telemetry_stats_counted")
    _reset()


def test_rules_file_parses_and_matches_contract():
    rules = json.loads((ROOT / "firebase_rules_r63.json").read_text(encoding="utf-8"))["rules"]
    assert rules[".read"] is False and rules[".write"] is False
    assert rules["installs"]["$install_id"] == {".read": False, ".write": True}
    stats = rules["stats"]
    assert stats["total_installs"][".validate"] == "newData.isNumber()"
    assert stats["by_country"]["$cc"][".validate"] == "newData.isNumber()" and stats["by_city"]["$cc"]["$city"][".validate"] == "newData.isNumber()"
    assert stats["meta"]["first_send"][".write"] == "!data.exists()"
    assert stats["meta"]["last_send"][".validate"] == "newData.isString()"


def test_guard_blocks_stats_writes():
    """The gate network guard (same Firebase host) blocks stats PUTs
    exactly like the main send: under a gate runner urlopen is the
    guard wrapper, so every stats PUT raises URLError and nothing is
    sent. Skipped when run outside a gate (no guard installed)."""
    import urllib.request
    if urllib.request.urlopen.__name__ != "_gate_urlopen":
        print("SKIP guard test (no gate guard installed)")
        return
    _reset()
    payload = {"install_id": T.get_or_create_install_id(),
               "app_version": T.APP_VERSION, "platform": "windows",
               "country": "US", "city": "Test City",
               "first_seen": "2026-12-03T00:00:00Z",
               "sent_at": "2026-12-03T10:00:00Z"}
    calls = []
    real = urllib.request.urlopen

    def counting(url, *a, **k):
        calls.append(url.full_url if hasattr(url, "full_url") else str(url))
        return real(url, *a, **k)

    with patch("urllib.request.urlopen", counting):
        S.record_send(T.DEFAULT_FB_URL, payload)  # must not raise
    # R64: count stats PUTs only -- a live watcher thread from an earlier
    # module may fire its own installs PUT through the same patched urlopen.
    stats_calls = [u for u in calls if "/stats/" in u]
    assert len(stats_calls) == 5
    assert all(u.startswith(T.DEFAULT_FB_URL.rstrip("/") + "/stats/") for u in stats_calls)
    _reset()
