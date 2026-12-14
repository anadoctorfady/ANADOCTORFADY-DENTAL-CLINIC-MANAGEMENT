"""one-time gentle GitHub-star prompt after an update.

user-approved: after a successful update (first launch on a
newer version than last seen) ask ONCE for a star, with Star /
Later / Don't ask again. Shown once ever per install — any
choice, including closing the dialog, marks it done — and it
never blocks a feature. A fresh install is never prompted on
its first launch.

State (settings table, local only, never synced):
  star_last_seen_version version at the previous decision
  star_prompt_done "1" once the prompt has been shown

decide must run EARLY at startup, before the telemetry /
automatic-update hooks: an install that predates this feature
has no last-seen key, and is told apart from a fresh install
by markers only a previous version could have left
(telemetry_first_seen / update_last_check). A fresh install
has neither at that moment, so it just records the version.
The dialog itself is shown after login (ui.star_dialog)."""
from src.models.database import get_setting, set_setting
from src.models.telemetry import APP_VERSION
from src.models.updater import is_newer

REPO_URL = ("https://github.com/anadoctorfady/"
            "ANADOCTORFADY-DENTAL-CLINIC-MANAGEMENT")
KEY_LAST_SEEN = "star_last_seen_version"
KEY_DONE = "star_prompt_done"
_OLD_INSTALL_MARKERS = ("telemetry_first_seen", "update_last_check")


def _done():
    return (get_setting(KEY_DONE, "") or "").strip() == "1"


def decide(current=APP_VERSION):
    """True when the prompt should be shown this launch.
    Records the current version either way; never raises."""
    try:
        if _done():
            set_setting(KEY_LAST_SEEN, current)
            return False
        last = (get_setting(KEY_LAST_SEEN, "") or "").strip()
        set_setting(KEY_LAST_SEEN, current)
        if last:
            # Upgrade since last launch -> ask; same version or
            # a downgrade -> stay quiet.
            return is_newer(current, last)
        # No last-seen key: first launch of a star-aware build.
        # Prompt only when a previous version clearly ran here
        # (this launch is itself the update); a fresh install
        # has no markers yet and is never asked.
        return any((get_setting(k, "") or "").strip()
                   for k in _OLD_INSTALL_MARKERS)
    except Exception:
        return False


def mark_done():
    """The prompt has been shown; never show it again."""
    try:
        set_setting(KEY_DONE, "1")
        set_setting(KEY_LAST_SEEN, APP_VERSION)
    except Exception:
        pass
