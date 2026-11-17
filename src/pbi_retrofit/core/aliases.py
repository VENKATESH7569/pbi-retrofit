"""Readable and neutral aliases for visuals, so layout files do not depend on hexadecimal names.

Two schemes are always computed, deterministically, from the report itself:
- readable: ``chart-sales-by-region`` (from the title or the first field);
- neutral:  ``chart-3`` (type + order on the page), used by anonymized inventories.
A layout file may use either alias or the raw visual name.
"""
from __future__ import annotations

from .expr import literal_value, slug
from .project import Page

CHART_TYPES = {
    "areaChart", "barChart", "clusteredBarChart", "clusteredColumnChart", "columnChart", "donutChart",
    "funnel", "hundredPercentStackedAreaChart", "hundredPercentStackedBarChart", "hundredPercentStackedColumnChart",
    "lineChart", "lineClusteredColumnComboChart", "lineStackedColumnComboChart", "pieChart", "ribbonChart",
    "scatterChart", "stackedAreaChart", "treemap", "waterfallChart", "gauge", "map", "filledMap", "azureMap",
    "decompositionTreeVisual", "keyDriversVisual",
}
CARD_TYPES = {"card", "cardVisual", "multiRowCard", "kpi"}
TABLE_TYPES = {"tableEx": "table", "pivotTable": "matrix"}


def kind(v: dict) -> str:
    if "visualGroup" in v:
        return "group"
    t = v.get("visual", {}).get("visualType", "")
    if t == "slicer" or t == "advancedSlicerVisual":
        return "slicer"
    if t in CARD_TYPES:
        return "card"
    if t in TABLE_TYPES:
        return TABLE_TYPES[t]
    if t in CHART_TYPES:
        return "chart"
    return {"textbox": "text", "image": "image", "shape": "shape", "basicShape": "shape",
            "actionButton": "button"}.get(t, "visual")


def title_of(v: dict) -> str | None:
    vco = v.get("visual", {}).get("visualContainerObjects", {})
    for e in vco.get("title", []):
        t = literal_value(e.get("properties", {}).get("text"))
        if isinstance(t, str) and t.strip():
            return t.strip()
    return None


def first_field(v: dict) -> str | None:
    for role in v.get("visual", {}).get("query", {}).get("queryState", {}).values():
        for p in role.get("projections", []):
            if p.get("displayName"):
                return p["displayName"]
            ref = p.get("queryRef", "")
            return ref.split(".")[-1].rstrip(")") if ref else None
    return None


def label_of(v: dict) -> str:
    objs = v.get("visual", {}).get("objects", {})
    if kind(v) == "slicer":
        for e in objs.get("header", []):
            t = literal_value(e.get("properties", {}).get("text"))
            if t:
                return t
    if kind(v) == "text":
        try:
            paras = objs["general"][0]["properties"]["paragraphs"]
            txt = " ".join(r["value"] for p in paras for r in p.get("textRuns", []) if isinstance(r.get("value"), str))
            if txt.strip():
                return txt.strip()[:30]
        except (KeyError, IndexError, TypeError):
            pass
    if kind(v) == "group":
        return v["visualGroup"].get("displayName", "")
    return title_of(v) or first_field(v) or v["name"][:6]


def page_aliases(page: Page) -> tuple[dict[str, str], dict[str, str]]:
    """Return (readable alias -> name, neutral alias -> name)."""
    order = sorted(page.visuals.values(), key=lambda v: (round(page.absolute(v)[1]), page.absolute(v)[0], v["name"]))
    readable, neutral, counters = {}, {}, {}
    for v in order:
        k = kind(v)
        counters[k] = counters.get(k, 0) + 1
        neutral[f"{k}-{counters[k]}"] = v["name"]
        base = f"{k}-{slug(label_of(v))}"
        alias, n = base, 2
        while alias in readable:
            alias, n = f"{base}-{n}", n + 1
        readable[alias] = v["name"]
    return readable, neutral


def resolver(page: Page):
    readable, neutral = page_aliases(page)

    def resolve(ref: str) -> str:
        if ref in page.visuals:
            return ref
        if ref in readable:
            return readable[ref]
        if ref in neutral:
            return neutral[ref]
        raise KeyError(f"visual '{ref}' not found on page '{page.display_name}'")
    return resolve


def alias_of(page: Page) -> dict[str, str]:
    readable, _ = page_aliases(page)
    return {name: alias for alias, name in readable.items()}
