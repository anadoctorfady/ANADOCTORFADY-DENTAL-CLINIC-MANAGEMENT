"""External-system integration hooks (round 88), e.g. sending a
patient Bundle to another system such as Curasyr.

OFF BY DEFAULT: nothing is sent anywhere until the centre
turns integration on AND sets a webhook URL in Settings, and
even then sending is MANUAL (the Send button) -- there is no
automatic/background sending and no telemetry change. The
file hooks (FHIR export/import in Settings) work offline.
The optional API key is sent as a Bearer header; it is stored
in the local settings table, so treat the clinic PC/database
as the secret boundary. <200 lines."""
import json
import urllib.request

from src.models.database import get_setting, set_setting

KEYS = ("integration_enabled", "integration_webhook_url",
        "integration_api_key")


def integration_config():
    """{'enabled': bool, 'webhook_url': str, 'api_key': str}.
    Defaults: disabled, empty URL/key."""
    return {
        "enabled": (get_setting("integration_enabled", "") or "")
                   in ("1", "true", "True"),
        "webhook_url": (get_setting("integration_webhook_url", "")
                        or "").strip(),
        "api_key": (get_setting("integration_api_key", "")
                    or "").strip(),
    }


def save_integration_config(enabled, webhook_url, api_key=""):
    url = (webhook_url or "").strip()
    if enabled and url and not url.lower().startswith(
            ("http://", "https://")):
        raise ValueError("webhook URL must start with http(s)://")
    set_setting("integration_enabled", "1" if enabled else "")
    set_setting("integration_webhook_url", url)
    set_setting("integration_api_key", (api_key or "").strip())


def send_webhook(event, payload, timeout=10):
    """POST {"event": event, "data": payload} as JSON to the
    configured webhook. Returns the HTTP status code.
    PermissionError: integration off or no URL (nothing sent).
    URLError/HTTPError propagate to the caller to display."""
    cfg = integration_config()
    if not cfg["enabled"] or not cfg["webhook_url"]:
        raise PermissionError(
            "integration is off or no webhook URL is set; "
            "nothing was sent")
    body = json.dumps({"event": event, "data": payload},
                      ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        cfg["webhook_url"], data=body, method="POST",
        headers={"Content-Type": "application/json"})
    if cfg["api_key"]:
        req.add_header("Authorization", "Bearer " + cfg["api_key"])
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status
