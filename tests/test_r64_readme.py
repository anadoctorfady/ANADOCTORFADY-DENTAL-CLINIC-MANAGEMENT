"""Round 64, Section A: README Download links are version-agnostic.

Both the EN and the AR Download links must point at
.../releases/latest -- the same URL the in-app updater already
uses -- never at a versioned tag: v2.1.0 was never published as a
release (the only published release is v2.2.0) and v2.2.1 is built
but not published yet, so any versioned link goes stale. The
medicine count must be the round-63 count: 781 drugs, 315 of them
fixed-dose combinations.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LATEST = ("https://github.com/anadoctorfady/"
          "ANADOCTORFADY-DENTAL-CLINIC-MANAGEMENT/releases/latest")


def _readme():
    return (ROOT / "README.md").read_text(encoding="utf-8")


def test_download_links_point_at_latest():
    text = _readme()
    assert text.count(LATEST) == 2, (
        "EN + AR Download links must both be /releases/latest")
    assert "releases/tag/v2.1.0" not in text
    assert "v2.1.0" not in text


def test_download_text_is_version_agnostic():
    text = _readme()
    assert "the latest ANADOCTORFADY" in text
    assert "أحدث إصدار من ANADOCTORFADY" in text


def test_medicine_count_is_781():
    text = _readme()
    assert "781 medicines" in text
    assert "781 دواءً" in text
    assert "315" in text
    assert "463" not in text
