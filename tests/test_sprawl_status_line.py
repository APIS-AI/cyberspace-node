"""A status line is one short line, and only the same parcel can see it."""

from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pytest


NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

import sprawl_status_line as status


def test_unicode_fits_and_a_break_does_not() -> None:
    assert status.normalize("  Ready  ") == "Ready"
    assert status.normalize("準備完了") == "準備完了"
    assert status.normalize("e\u0301") == "\u00e9"
    assert status.normalize("e\u0301") == unicodedata.normalize("NFC", "e\u0301")
    assert status.normalize("😄" * 32) == "😄" * 32
    assert status.normalize("   ") == ""
    assert status.normalize("") == ""
    for raw in ("\n", "\r\n", "hi\n", "hi\rthere", "line\u2028", "line\u2029", "tab\t", "a\u0085b"):
        with pytest.raises(status.StatusLineError, match="status_line_invalid"):
            status.normalize(raw)
    with pytest.raises(status.StatusLineError, match="status_line_too_long"):
        status.normalize("a" * 33)
    with pytest.raises(status.StatusLineError, match="status_line_invalid"):
        status.normalize(32)  # type: ignore[arg-type]


def test_only_the_same_parcel_sees_the_line() -> None:
    assert status.read_enabled(None) is True
    assert status.read_enabled(False) is False
    assert status.read_enabled("false") is True
    assert status.same_parcel("parcel-a", "parcel-a") is True
    assert status.same_parcel("", "parcel-a") is False
    assert status.same_parcel("parcel-a", "") is False
    seen = status.visible_text(
        enabled=True,
        viewer_parcel="parcel-a",
        subject_parcel="parcel-a",
        text="working...",
    )
    assert seen == "working..."
    hidden = status.visible_text(
        enabled=True,
        viewer_parcel="parcel-b",
        subject_parcel="parcel-a",
        text="working...",
    )
    assert hidden == ""
    assert status.visible_text(enabled=False, viewer_parcel="a", subject_parcel="a", text="Ready") == ""
    assert status.visible_text(enabled=True, viewer_parcel="", subject_parcel="", text="Ready") == ""
