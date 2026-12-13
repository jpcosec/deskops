"""Shared slug helpers for ids deskops derives from a title."""

from __future__ import annotations

import re
import unicodedata


def ascii_slug(text: str) -> str:
    """Lowercase ``text``, fold accents to ASCII (a-acute -> a, n-tilde -> n) and join [a-z0-9] runs with '-'.

    May return an empty string; callers apply their own default and maximum length.
    """
    folded = "".join(ch for ch in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def slug_form(text: str) -> str:
    """The slug convention an existing id is checked against: alphanumeric runs (accented
    letters included) joined by '-'. New ids derived from a title use ``slugify`` (ASCII);
    ids committed before that keep their accents and must still validate and resolve."""
    lowered = "".join(ch.lower() if ch.isalnum() else "-" for ch in text)
    parts = [part for part in lowered.split("-") if part]
    slug = "-".join(parts) or "item"
    return slug[:100].rstrip("-")
