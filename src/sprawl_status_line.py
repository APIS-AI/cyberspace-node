"""A short status line people in the same parcel can see.

The words are free. One line, at most 32 Unicode characters. A node may turn
the lines off. Nothing here is stored, and nothing here holds SOL.
"""

from __future__ import annotations

import unicodedata
from typing import Any


MAX_CHARS = 32


class StatusLineError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _broken(text: str) -> bool:
    for char in text:
        code = ord(char)
        if char in "\u2028\u2029" or code < 32 or code == 127 or 128 <= code <= 159:
            return True
    return False


def normalize(value: Any) -> str:
    """One visible line. Empty means clear. A line break is refused."""
    if not isinstance(value, str):
        raise StatusLineError("status_line_invalid")
    text = unicodedata.normalize("NFC", value)
    if _broken(text):
        raise StatusLineError("status_line_invalid")
    text = text.strip()
    if len(text) > MAX_CHARS:
        raise StatusLineError("status_line_too_long")
    return text


def read_enabled(stored: Any) -> bool:
    """Absent means the lines are on. Only a real boolean turns them off."""
    if isinstance(stored, bool):
        return stored
    return True


def same_parcel(viewer_parcel: Any, subject_parcel: Any) -> bool:
    viewer = str(viewer_parcel or "").strip()
    subject = str(subject_parcel or "").strip()
    return bool(viewer) and viewer == subject


def visible_text(*, enabled: bool, viewer_parcel: Any, subject_parcel: Any, text: Any) -> str:
    """The line, or empty when this viewer is not standing in that parcel."""
    if enabled is not True:
        return ""
    if not same_parcel(viewer_parcel, subject_parcel):
        return ""
    if not isinstance(text, str) or text == "":
        return ""
    return text
