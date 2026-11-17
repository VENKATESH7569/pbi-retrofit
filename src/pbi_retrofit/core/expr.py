"""Small helpers to read and build Power BI report expressions (PBIR JSON)."""
from __future__ import annotations

import copy
import hashlib
import re
from typing import Any


def lit(value: str) -> dict:
    """A literal expression as PBIR stores it: {"expr": {"Literal": {"Value": "..."}}}."""
    return {"expr": {"Literal": {"Value": value}}}


def text(value: str) -> dict:
    """A quoted string literal."""
    return lit("'" + value.replace("'", "''") + "'")


def color(hex_value: str) -> dict:
    return {"solid": {"color": lit(f"'{hex_value}'")}}


def literal_value(prop: Any) -> Any:
    """Return the Python value of a literal property, or None."""
    try:
        raw = prop["expr"]["Literal"]["Value"]
    except (KeyError, TypeError):
        return None
    if isinstance(raw, str) and len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'":
        return raw[1:-1].replace("''", "'")
    return raw


def color_value(prop: Any) -> str | None:
    try:
        return literal_value(prop["solid"]["color"])
    except (KeyError, TypeError):
        return None


def uid(*parts: str) -> str:
    """Deterministic 20-hex name for new visuals and bookmarks."""
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:20]


def set_props(objects: dict, key: str, props: dict, selector: dict | None = None) -> None:
    """Merge properties into objects[key] entry with the given selector (None = default entry)."""
    entries = objects.setdefault(key, [])
    for entry in entries:
        if entry.get("selector") == selector:
            entry.setdefault("properties", {}).update(copy.deepcopy(props))
            return
    entry = {"properties": copy.deepcopy(props)}
    if selector is not None:
        entry["selector"] = selector
    entries.append(entry)


def default_entry(objects: dict, key: str) -> dict | None:
    for entry in objects.get(key, []):
        if "selector" not in entry or entry.get("selector", {}).get("id") == "default":
            return entry
    return None


TAG_RE = re.compile(r"\[([a-z][a-z0-9-]*)\]")


def tags_in(value: str | None) -> list[str]:
    return TAG_RE.findall(value or "")


def strip_tags(value: str) -> str:
    return TAG_RE.sub("", value).strip()


def slug(value: str, max_len: int = 40) -> str:
    import unicodedata
    v = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    v = re.sub(r"[^a-z0-9]+", "-", v).strip("-")
    return v[:max_len].strip("-") or "x"
