"""Rough size checks for things Power BI draws badly when they do not fit.

These are estimates from metadata only (no rendering). They exist to catch the common mistakes:
a text box shorter than its font (Power BI shows a scroll bar and cuts the text) and a card that
shows both a title and its own label (the value is pushed out of the box).
"""
from __future__ import annotations

import re

from .expr import literal_value

DEFAULT_FONT_PT = 10.0
LINE_HEIGHT = 1.4     # line height as a multiple of the font size
TEXTBOX_PAD_Y = 16.0  # inner padding of a text box, top + bottom, in px
TEXTBOX_PAD_X = 12.0  # inner padding, left + right, in px
CHAR_WIDTH = 0.5      # average character width as a multiple of the font size
DYNAMIC_CHARS = 12    # a field value inside a text box (a date, a number) counts as this many characters


def font_px(size) -> float:
    """'9pt' / '12px' / 9 -> pixels."""
    if isinstance(size, (int, float)):
        return float(size) * 4 / 3
    m = re.match(r"\s*([\d.]+)\s*(pt|px)?\s*$", str(size or ""))
    if not m:
        return DEFAULT_FONT_PT * 4 / 3
    value = float(m.group(1))
    return value if m.group(2) == "px" else value * 4 / 3


def textbox_needed_height(v: dict) -> float | None:
    """Estimated height a text box needs to show its text without a scroll bar, or None if not a text box."""
    vis = v.get("visual", {})
    if vis.get("visualType") != "textbox":
        return None
    width = float(v.get("position", {}).get("width", 0)) - TEXTBOX_PAD_X
    paras = [para for e in vis.get("objects", {}).get("general", [])
             for para in e.get("properties", {}).get("paragraphs", []) or []]
    while paras and not any(_chars(r) for r in paras[-1].get("textRuns", []) or []):
        paras.pop()                                 # a trailing empty paragraph is not a visible line
    total = 0.0
    for para in paras:
        runs = para.get("textRuns", []) or [{}]
        sizes = [r.get("textStyle", {}).get("fontSize") for r in runs]
        base = next((x for x in sizes if x), f"{DEFAULT_FONT_PT}pt")   # unsized runs follow the paragraph
        px = max(font_px(x or base) for x in sizes)
        chars = sum(_chars(r) for r in runs)
        lines = max(1, -(-int(chars * px * CHAR_WIDTH) // int(width))) if width > 0 else 1
        total += lines * px * LINE_HEIGHT
    return round(total + TEXTBOX_PAD_Y) if total else None


def _chars(run: dict) -> int:
    value = run.get("value", "")
    return len(value) if isinstance(value, str) else DYNAMIC_CHARS     # a field value shown in the text


def textbox_too_short(v: dict, slack: float = 1.0) -> tuple[float, float] | None:
    """(needed, current) when the text box is shorter than its text needs, else None.
    slack < 1 only reports boxes clearly too short (the estimate is rough)."""
    need = textbox_needed_height(v)
    have = float(v.get("position", {}).get("height", 0))
    return (need, have) if need and have < need * slack else None


def card_shows_title_and_label(v: dict) -> bool:
    """A new card (cardVisual) with the visual title on and its own label not turned off."""
    vis = v.get("visual", {})
    if vis.get("visualType") != "cardVisual":
        return False
    projs = vis.get("query", {}).get("queryState", {}).get("Data", {}).get("projections", [])
    if len(projs) > 1:
        return False        # several values: the title names the panel, each label names its value
    title = vis.get("visualContainerObjects", {}).get("title", [])
    if not any(literal_value(e.get("properties", {}).get("show")) == "true" for e in title):
        return False
    labels = vis.get("objects", {}).get("label", [])
    return not any(literal_value(e.get("properties", {}).get("show")) == "false" for e in labels)
