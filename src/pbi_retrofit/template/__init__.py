"""Read a designer's template and find its components through tags.

A component is tagged by writing the tag between brackets in the visual's alternative text
(Format > General > Alt text) or in the name of a group, for example ``[tab-active]``.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..core.expr import literal_value, tags_in
from ..core.fit import card_shows_title_and_label, textbox_too_short
from ..core.project import Page, Project

ROLES = {
    # role: (required, description)
    "header": (True, "header group"),
    "title": (True, "report title text box"),
    "tab-active": (True, "tab button, active state"),
    "tab": (True, "tab button, inactive state"),
    "filter-bar": (True, "filter bar group"),
    "slicer": (True, "list slicer (formatting and slot positions)"),
    "slicer-date": (False, "date slicer (right slot)"),
    "slicer-date-label": (False, "label above the date slicer"),
    "more-filters": (False, "button that opens the extra filters"),
    "less-filters": (False, "button that closes the extra filters"),
    "more-filters-panel": (False, "group with the extra filters"),
    "apply-filters": (False, "apply all slicers button"),
    "kpi-bg": (True, "background of a KPI card"),
    "kpi-card": (True, "KPI card"),
    "container": (True, "background of charts and tables"),
    "chart": (False, "sample chart: formatting to copy"),
    "table": (False, "sample table: formatting to copy"),
    "table-note": (False, "note under tables"),
    "last-update": (False, "last refresh text box"),
    "note": (False, "footer text of the filter bar"),
    "drop": (False, "element that is not copied"),
}


@dataclass
class Item:
    role: str
    visual: dict
    page: Page

    @property
    def name(self) -> str:
        return self.visual["name"]

    @property
    def box(self) -> tuple[float, float, float, float]:
        x, y = self.page.absolute(self.visual)
        pos = self.visual["position"]
        return x, y, pos.get("width", 0), pos.get("height", 0)


@dataclass
class Template:
    project: Project
    page: Page
    items: dict[str, list[Item]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def first(self, role: str) -> Item | None:
        lst = self.items.get(role) or []
        return lst[0] if lst else None

    def all(self, role: str) -> list[Item]:
        return list(self.items.get(role) or [])

    def tagged_names(self) -> set[str]:
        return {i.name for lst in self.items.values() for i in lst}

    def role_of(self, visual_name: str) -> str | None:
        for role, lst in self.items.items():
            for i in lst:
                if i.name == visual_name:
                    return role
        return None

    def inside(self, item: Item, container: Item) -> bool:
        x, y, w, h = item.box
        cx, cy, cw, ch = container.box
        return cx <= x and cy <= y and x + w <= cx + cw + 0.5 and y + h <= cy + ch + 0.5

    def in_group(self, item: Item, group: Item | None) -> bool:
        if group is None:
            return False
        return any(d["name"] == item.name for d in self.page.descendants(group.name))

    # geometry ---------------------------------------------------------
    @property
    def width(self) -> float:
        return float(self.page.meta.get("width", 1280))

    def margin(self) -> float:
        boxes = [i.box[0] for r in ("container", "kpi-bg") for i in self.all(r)]
        return min(boxes) if boxes else 32.0

    def gap(self) -> float:
        bgs = sorted(self.all("kpi-bg"), key=lambda i: i.box[0])
        for a, b in zip(bgs, bgs[1:]):
            if abs(a.box[1] - b.box[1]) < 1:
                g = b.box[0] - (a.box[0] + a.box[2])
                if g > 0:
                    return g
        return 32.0

    def content_top(self) -> float:
        ys = [i.box[1] for r in ("kpi-bg", "container") for i in self.all(r)]
        fb = self.first("filter-bar")
        floor = fb.box[1] + fb.box[3] + 16 if fb else 120
        return min(ys) if ys else floor

    def manifest(self) -> dict:
        roles = {}
        for role, lst in self.items.items():
            roles[role] = [{"visual": i.name,
                            "type": i.visual.get("visual", {}).get("visualType", "group" if "visualGroup" in i.visual else None),
                            "box": [round(v, 2) for v in i.box]} for i in lst]
        return {
            "schemaVersion": "1.0",
            "template": self.project.name,
            "page": {"name": self.page.name, "displayName": self.page.display_name, "width": self.width,
                     "margin": self.margin(), "gap": self.gap(), "contentTop": self.content_top()},
            "roles": roles,
            "missing": [r for r, (req, _) in ROLES.items() if req and r not in self.items],
            "warnings": self.warnings,
        }


def _labels(visual: dict) -> list[str]:
    out = []
    if "visualGroup" in visual:
        out.append(visual["visualGroup"].get("displayName", ""))
    vco = visual.get("visual", {}).get("visualContainerObjects", {})
    for e in vco.get("general", []):
        out.append(literal_value(e.get("properties", {}).get("altText")) or "")
    for e in visual.get("visualGroup", {}).get("objects", {}).get("general", []) if "visualGroup" in visual else []:
        out.append(literal_value(e.get("properties", {}).get("altText")) or "")
    return out


def inspect(project: Project, page: str | None = None) -> Template:
    """Find the tagged components. Uses the first page that has tags unless a page is given."""
    pages = [project.page(page)] if page else project.pages
    chosen, found = None, {}
    for p in pages:
        items: dict[str, list[Item]] = {}
        for v in p.visuals.values():
            for label in _labels(v):
                for tag in tags_in(label):
                    if tag in ROLES:
                        items.setdefault(tag, []).append(Item(tag, v, p))
        if items:
            chosen, found = p, items
            break
    if chosen is None:
        raise ValueError("no tagged components found in the template: add tags such as [header] to the alt text")
    t = Template(project=project, page=chosen)
    for role, lst in found.items():
        t.items[role] = sorted(lst, key=lambda i: (round(i.box[1]), i.box[0]))
    for role, (required, _) in ROLES.items():
        if required and role not in t.items:
            t.warnings.append(f"missing required tag [{role}]")
    for i in t.all("slicer") + t.all("slicer-date"):
        objs = i.visual.get("visual", {}).get("objects", {})
        if any("filter" in e.get("properties", {}) for e in objs.get("general", [])):
            t.warnings.append(f"sample slicer {i.name} has a saved selection: it is ignored")
        if any("startDate" in e.get("properties", {}) or "endDate" in e.get("properties", {}) for e in objs.get("data", [])):
            t.warnings.append(f"sample date slicer {i.name} has a fixed date: it is ignored")
    dropped = {i.name for i in t.all("drop")}
    for v in sorted(chosen.visuals.values(), key=lambda v: v["name"]):
        if v["name"] in dropped:
            continue
        short = textbox_too_short(v)
        if short:
            role = t.role_of(v["name"])
            label = f"[{role}]" if role else v["name"]
            t.warnings.append(f"text box {label} is {short[1]:g}px tall but its text needs about {short[0]:g}px: "
                              "Power BI shows a scroll bar and cuts the text")
    for i in t.all("kpi-card"):
        if card_shows_title_and_label(i.visual):
            t.warnings.append(f"KPI card {i.name} shows the title and also its own label: turn one of them off "
                              "(the card's Label option) or the value may not fit")
    return t
