"""manual "Check for updates" (About tab button).

The automatic check (models.updater.check_for_update) is
throttled to once per 24h and stays silent. A manual check is
the user asking, so it bypasses the 24h limit AND the dismissed
tag, and it always answers with one of three plain results:

  ("available", info) newer release + installer asset found;
                        info is updater.pick_release's dict, the
                        same shape the notice dialog consumes.
  ("up_to_date", ver) the latest release is not newer than
                        the running APP_VERSION.
  ("error", None) offline / HTTP error / bad JSON / a
                        newer release with no installer asset.

Never raises. The attempt time is recorded (it was a real
check), so the automatic check does not repeat it within 24h.
Nothing downloads here — that still happens only from the
update dialog's button after the user's click."""
import time

from src.models import updater
from src.models.database import set_setting
from src.models.telemetry import APP_VERSION


def manual_check(now=None):
    """One on-demand check -> (kind, payload) as above."""
    try:
        now = time.time() if now is None else now
        set_setting(updater.KEY_LAST_CHECK, str(now))
        release = updater.fetch_latest()
        if not isinstance(release, dict):
            return ("error", None)
        tag = release.get("tag_name") or ""
        if not updater.parse_version(tag):
            return ("error", None)
        if not updater.is_newer(tag):
            return ("up_to_date", APP_VERSION)
        info = updater.pick_release(release)
        if not info:
            return ("error", None)
        return ("available", info)
    except Exception:
        return ("error", None)
