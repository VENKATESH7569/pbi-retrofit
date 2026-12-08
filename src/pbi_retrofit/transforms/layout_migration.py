"""Apply a designer's template to an existing report.

What changes: header, tabs, filter bar, KPI row, containers, theme, page size and background.
What is kept: every query, filter, sort, slicer behaviour (selection, saved state, sync group),
visual interactions and the names of the data visuals.
"""
from __future__ import annotations

import copy
import json
import re
from fractions import Fraction
from pathlib import Path

from ..core.aliases import kind, resolver, title_of
from ..core.expr import color, color_value, default_entry, lit, literal_value, set_props, tags_in, text, uid
from ..core.fit import textbox_too_short
from ..core.project import BOOKMARK_SCHEMA, PAGE_SCHEMA, VISUAL_SCHEMA, Page, Project
from ..template import Item, inspect
from .base import Result
from .freeze_theme_colors import FreezeThemeColors
from .freeze_theme_defaults import FreezeThemeDefaults

DATE_MODES = {"Between", "Relative", "Before", "After"}
AXIS_TYPES = {"barChart", "clusteredBarChart", "clusteredColumnChart", "columnChart", "lineChart", "areaChart",
              "stackedAreaChart", "lineClusteredColumnComboChart", "lineStackedColumnComboChart", "ribbonChart",
              "waterfallChart", "hundredPercentStackedBarChart", "hundredPercentStackedColumnChart", "scatterChart"}
CHART_STYLE = {
    "categoryAxis": {"fontSize", "fontFamily", "labelColor", "bold", "italic", "showAxisTitle", "titleFontSize",
                     "titleColor", "titleFontFamily", "gridlineShow"},
    "valueAxis": {"show", "fontSize", "fontFamily", "labelColor", "bold", "italic", "showAxisTitle", "titleFontSize",
                  "titleColor", "titleFontFamily", "gridlineShow"},
    "labels": {"show", "fontSize", "fontFamily", "color", "bold", "italic"},
    "legend": {"fontSize", "fontFamily", "labelColor", "position", "showTitle", "bold", "italic"},
}
TABLE_STYLE_KEYS = ("columnHeaders", "values", "rowHeaders", "grid", "total", "subTotals", "columnTotal", "rowTotal")
VCO_STYLE_KEYS = ("background", "border", "dropShadow", "visualHeader", "padding")
KEEP_MAX_SCALE = 1.25   # a kept body grows at most this much to fill the template width
DEFAULT_HEIGHT = {"chart": 350, "table": 450, "matrix": 450, "visual": 350, "card": 200}
FILTER_ROLES = {"slicer", "slicer-date", "slicer-date-label", "more-filters", "less-filters", "apply-filters",
                "last-update", "note", "more-filters-panel", "drop"}


def frac(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    return float(Fraction(str(v)))


def slicer_mode(v: dict) -> str | None:
    e = (v.get("visual", {}).get("objects", {}).get("data") or [{}])[0]
    return literal_value(e.get("properties", {}).get("mode"))


def projections(v: dict) -> list[dict]:
    qs = v.get("visual", {}).get("query", {}).get("queryState", {})
    for role in ("Values", "Data"):
        if role in qs:
            return qs[role].get("projections", [])
    return []


NUMBER_FORMAT = ("labelDisplayUnits", "labelPrecision", "showBlankAs")


def keep_number_format(card: dict, src: dict, projs: list[dict]) -> None:
    """The template decides how a KPI looks; the report decides how its number reads (17.971, not 18 Mil)."""
    def key(v):
        return "value" if v["visual"]["visualType"] == "cardVisual" else "labels"
    refs = {p.get("queryRef") for p in projs}
    default, per_field = {}, []
    for e in src["visual"].get("objects", {}).get(key(src), []):
        props = {k: copy.deepcopy(val) for k, val in e.get("properties", {}).items() if k in NUMBER_FORMAT}
        if not props:
            continue
        sel = e.get("selector")
        if sel and "metadata" in sel:
            if sel["metadata"] in refs:
                per_field.append({"properties": props, "selector": copy.deepcopy(sel)})
        elif not sel or sel.get("id") == "default":
            default.update(props)
    if not default and not per_field:
        return
    objs = card["visual"].setdefault("objects", {})
    k = key(card)
    sel = {"id": "default"} if k == "value" else None
    if default:
        set_props(objs, k, default, sel)
    if per_field:
        objs[k] = [e for e in objs.get(k, []) if "metadata" not in (e.get("selector") or {})] + per_field


def set_button_text(v: dict, value: str) -> None:
    entries = v["visual"].setdefault("objects", {}).setdefault("text", [])
    target = [e for e in entries if e.get("selector", {}).get("id") == "default"] or [e for e in entries if "selector" not in e]
    if target:
        for e in target:
            e.setdefault("properties", {})["text"] = text(value)
    else:
        entries.append({"properties": {"show": lit("true"), "text": text(value)}, "selector": {"id": "default"}})


def set_title(v: dict, value: str) -> None:
    vco = v["visual"].setdefault("visualContainerObjects", {})
    entries = vco.setdefault("title", [{"properties": {}}])
    entries[0].setdefault("properties", {})["text"] = text(value)


def set_textbox(v: dict, value: str) -> None:
    """Replace the words of a text box, keeping the style of its first run (or its title)."""
    vco = v["visual"].get("visualContainerObjects", {})
    if any("text" in e.get("properties", {}) for e in vco.get("title", [])):
        set_title(v, value)
        return
    objs = v["visual"].setdefault("objects", {})
    style = {}
    try:
        style = objs["general"][0]["properties"]["paragraphs"][0]["textRuns"][0].get("textStyle", {})
    except (KeyError, IndexError, TypeError):
        pass
    objs["general"] = [{"properties": {"paragraphs": [{"textRuns": [{"value": value, "textStyle": style}]}]}}]


class Builder:
    """Collects the visuals of one new page."""

    def __init__(self, page_name: str):
        self.page_name = page_name
        self.visuals: dict[str, dict] = {}
        self.tab = 0

    def add(self, v: dict, x: float, y: float, w: float, h: float, parent: str | None = None, z: int = 1000,
            hidden: bool = False) -> str:
        v["$schema"] = VISUAL_SCHEMA
        v["position"] = {"x": round(x, 2), "y": round(y, 2), "z": z, "height": round(h, 2), "width": round(w, 2),
                         "tabOrder": self.tab}
        self.tab += 1000
        if parent:
            v["parentGroupName"] = parent
        else:
            v.pop("parentGroupName", None)
        if hidden:
            v["isHidden"] = True
        else:
            v.pop("isHidden", None)
        self.visuals[v["name"]] = v
        return v["name"]

    def group(self, display: str, key: str, x, y, w, h, parent=None, z=1000, hidden=False) -> str:
        v = {"name": uid(self.page_name, "group", key), "visualGroup": {"displayName": display, "groupMode": "ScaleMode"}}
        return self.add(v, x, y, w, h, parent, z, hidden)

    def clone(self, template_visual: dict, key: str) -> dict:
        v = copy.deepcopy(template_visual)
        v["name"] = uid(self.page_name, key)
        for k in ("howCreated", "filterConfig", "parentGroupName"):
            v.pop(k, None)
        return v


class LayoutMigration:
    name = "layout-migration"

    def describe(self, lang: str) -> str:
        return {"pt": "Aplica o modelo de um designer a um relatório existente, preservando consultas e filtros.",
                "en": "Applies a designer's template to an existing report, keeping queries and filters."}[lang]

    def plan(self, project: Project, config: dict) -> Result:
        res = Result(self.name)
        layout = config["layout"]
        for pc in layout.get("pages", []):
            page = project.page(pc["source"])
            res.changes.append(f"page '{page.display_name}': rebuilt with the template layout")
        return res

    # ------------------------------------------------------------------ apply
    def apply(self, project: Project, config: dict) -> Result:
        res = Result(self.name)
        tpl_project = config["template"] if isinstance(config["template"], Project) else Project.open(config["template"])
        T = inspect(tpl_project)
        res.warnings += [f"template: {w}" for w in T.warnings]
        missing = [r for r in ("header", "title", "filter-bar", "slicer", "kpi-bg", "kpi-card", "container") if not T.first(r)]
        if not (T.first("tab") or T.first("tab-active")):
            missing.append("tab")
        if missing:
            raise ValueError("template is missing required tags: " + ", ".join(f"[{m}]" for m in missing))

        layout = config["layout"]
        res.merge(FreezeThemeColors().apply(project, {}))     # rule: freeze colors before the theme changes
        res.merge(FreezeThemeDefaults().apply(project, {}))   # and what the old theme made visuals show

        self.T, self.project, self.layout, self.res = T, project, layout, res
        self.new_bookmarks: set[str] = set()
        self.report_cfg = layout.get("report", {})
        self.defaults = {"pieToDonut": True, "splitMultiCards": True, "kpiTitleCase": "asis", "slots": 4,
                         "moreFiltersPerRow": 6, **layout.get("defaults", {})}
        self.W = T.width
        self.M = layout.get("grid", {}).get("margin", T.margin())
        self.G = layout.get("grid", {}).get("gap", T.gap())
        self.FULL = self.W - 2 * self.M
        self.nav = self._navigation()

        listed = {project.page(pc["source"]).name: pc for pc in layout.get("pages", [])}
        self.original_names = {n for pg in project.pages for n in pg.visuals}
        for page in project.pages:
            if page.name not in listed:
                res.warnings.append(f"page '{page.display_name}' is not in the layout: kept unchanged")
                continue
            self._build_page(page, listed[page.name])

        self._check_text_fit([p for p in project.pages if p.name in listed])
        self._prune_bookmarks(set(listed))
        self._report_json(tpl_project)
        project.static_resources_from = tpl_project.report_dir / "StaticResources"
        return res

    # ------------------------------------------------------------------ navigation
    def _navigation(self) -> dict:
        """tabs: [(label, first page)], page_tab: page -> tab index, subtabs: page -> [(page, label)]"""
        p = self.project
        cfg = self.report_cfg
        tabs, page_tab, subtabs = [], {}, {}
        if cfg.get("navigation") == "two-level":
            for gi, g in enumerate(cfg.get("groups", [])):
                pages = [(p.page(x["source"] if isinstance(x, dict) else x).name,
                          x.get("label") if isinstance(x, dict) else p.page(x).display_name) for x in g["pages"]]
                tabs.append((g["label"], pages[0][0]))
                for name, _ in pages:
                    page_tab[name] = gi
                    if len(pages) > 1:
                        subtabs[name] = pages
        else:
            for pc in self.layout.get("pages", []):
                page = p.page(pc["source"])
                if pc.get("tab") is False or page.meta.get("visibility") == "HiddenInViewMode" and "tab" not in pc:
                    continue
                page_tab[page.name] = len(tabs)
                tabs.append((pc.get("tab") or page.display_name, page.name))
        return {"tabs": tabs, "page_tab": page_tab, "subtabs": subtabs}

    # ------------------------------------------------------------------ page
    def _build_page(self, page: Page, pc: dict) -> None:
        T, res = self.T, self.res
        B = Builder(page.name)
        resolve = resolver(page)
        used: set[str] = set()

        def src(ref: str) -> dict:
            name = resolve(ref)
            used.add(name)
            return copy.deepcopy(page.visuals[name])

        self._header(B, page)
        toggle = self._filters(B, page, pc, src)
        y = T.content_top()
        y = self._subtabs(B, page, y)
        if pc.get("body") == "keep":
            y = self._keep_body(B, page, pc, resolve, used, y)
        else:
            y = self._kpis(B, pc.get("kpis", []), src, y)
            for row in pc.get("rows", []):
                y = self._row(B, row, src, y)

        dropped = [v for n, v in page.visuals.items() if n not in used and "visual" in v
                   and kind(v) in ("chart", "table", "matrix", "card", "slicer", "visual")]
        explicit = {resolve(d) for d in pc.get("drop", []) if self._safe(resolve, d)}
        for v in dropped:
            if v["name"] not in explicit:
                res.warnings.append(f"page '{page.display_name}': data visual '{title_of(v) or v['name']}' "
                                    f"({v['visual']['visualType']}) is not in the layout and was removed")

        meta = {"$schema": PAGE_SCHEMA, "name": page.name, "displayName": page.meta.get("displayName", page.name),
                "displayOption": T.page.meta.get("displayOption", "FitToWidth"),
                "height": round(y + self.M - self.G), "width": self.W}
        if page.meta.get("filterConfig"):
            meta["filterConfig"] = page.meta["filterConfig"]
        if T.page.meta.get("objects"):
            meta["objects"] = copy.deepcopy(T.page.meta["objects"])
        if page.meta.get("visibility"):
            meta["visibility"] = page.meta["visibility"]
        inter = [i for i in page.meta.get("visualInteractions", []) if i.get("source") in B.visuals and i.get("target") in B.visuals]
        if inter:
            meta["visualInteractions"] = inter
        lost = len(page.meta.get("visualInteractions", [])) - len(inter)
        if lost:
            res.warnings.append(f"page '{page.display_name}': {lost} visual interactions refer to removed visuals")
        page.meta = meta
        page.visuals = B.visuals
        if toggle:
            self._bookmarks(page, *toggle)
        res.changes.append(f"page '{page.display_name}': {len(B.visuals)} elements, height {meta['height']}")

    def _check_text_fit(self, pages: list[Page]) -> None:
        """Warn about text boxes whose new words no longer fit (the template's own are reported by inspect)."""
        known = {i.role for lst in self.T.items.values() for i in lst if textbox_too_short(i.visual)}
        found: dict[tuple, list[str]] = {}
        for page in pages:
            for v in page.visuals.values():
                if v["name"] in self.original_names:
                    continue                                  # the report's own text box, untouched: its problem, not ours
                short = textbox_too_short(v)
                if not short:
                    continue
                alt = literal_value((v["visual"].get("visualContainerObjects", {}).get("general") or [{}])[0]
                                    .get("properties", {}).get("altText")) or ""
                tags = [t for t in tags_in(alt) if t in self.T.items]
                if tags and tags[0] in known:
                    continue
                label = f"[{tags[0]}]" if tags else title_of(v) or v["name"]
                found.setdefault((label, *short), []).append(page.display_name)
        for (label, need, have), pages_ in found.items():
            self.res.warnings.append(f"text box {label} is {have:g}px tall but its text needs about {need:g}px "
                                     f"(pages: {', '.join(dict.fromkeys(pages_))})")

    def _keep_body(self, B: Builder, page: Page, pc: dict, resolve, used: set[str], y: float) -> float:
        """The page body keeps its composition (grids of cards, pop-ups, stacked visuals toggled by
        bookmarks): only the header, the filter bar and the theme come from the template. Visuals keep
        their names, so buttons and bookmarks keep working."""
        moved = set(used)                                    # slicers now in the filter bar
        dropped = {resolve(d) for d in pc.get("drop", []) if self._safe(resolve, d)}
        for name in list(dropped):
            dropped |= {d["name"] for d in page.descendants(name)}
        for g in (v for v in page.visuals.values() if "visualGroup" in v):
            desc = page.descendants(g["name"])
            lost = any(d["name"] in moved for d in desc)
            left = any("visual" in d and kind(d) not in ("text", "shape", "image") and d["name"] not in moved | dropped
                       for d in desc)
            if lost and not left:                            # e.g. the old filter panel, emptied by the bar
                dropped |= {g["name"]} | {d["name"] for d in desc}
        kept = [v for n, v in page.visuals.items() if n not in moved | dropped]
        if not kept:
            return y
        names = {v["name"] for v in kept}
        top = [v for v in kept if v.get("parentGroupName") not in names]
        old_w = float(page.meta.get("width") or self.W)
        full = {v["name"] for v in top if v["position"].get("width", 0) >= 0.9 * old_w}   # tables, page-size pop-ups
        visible = [v for v in top if not v.get("isHidden")] or top
        boxes = [(page.absolute(v), v["position"]) for v in visible if v["name"] not in full]
        y0 = min(page.absolute(v)[1] for v in visible)
        if boxes:
            x0 = min(a[0] for a, _ in boxes)
            x1 = max(a[0] + p_.get("width", 0) for a, p_ in boxes)
            s = min(self.FULL / max(x1 - x0, 1), KEEP_MAX_SCALE)   # the old side panel went to the bar: use the room
            left = self.M + (self.FULL - (x1 - x0) * s) / 2
        else:
            x0, s, left = 0.0, self.FULL / old_w, self.M
        k_full = self.FULL / old_w
        root = {}
        for v in kept:
            r = v
            while r.get("parentGroupName") in names:
                r = page.visuals[r["parentGroupName"]]
            root[v["name"]] = r["name"]
        bottom = y
        for v in kept:
            nv = copy.deepcopy(v)
            nv["$schema"] = VISUAL_SCHEMA
            pos = nv["position"]
            is_full = root[v["name"]] in full
            k = k_full if is_full else s
            if v in top:
                ax, ay = page.absolute(v)
                pos["x"] = round(self.M if is_full else left + (ax - x0) * s, 2)
                pos["y"] = round(max(0.0, y + (ay - y0) * s), 2)
                nv.pop("parentGroupName", None)
            else:
                pos["x"], pos["y"] = round(pos.get("x", 0) * k, 2), round(pos.get("y", 0) * k, 2)
            pos["width"], pos["height"] = round(pos.get("width", 0) * k, 2), round(pos.get("height", 0) * k, 2)
            if v in top and not v.get("isHidden"):
                bottom = max(bottom, pos["y"] + pos["height"])
            B.visuals[nv["name"]] = nv
        used |= names
        self.res.changes.append(f"page '{page.display_name}': body kept as designed ({len(kept)} elements)")
        return bottom + self.G

    @staticmethod
    def _safe(resolve, ref) -> bool:
        try:
            resolve(ref)
            return True
        except KeyError:
            return False

    # ------------------------------------------------------------------ cloning template subtrees
    def _clone_tree(self, B: Builder, root: Item, skip_roles: set[str], key: str, z: int,
                    hidden: bool = False, resize: tuple[float, float] | None = None) -> tuple[str, dict[str, str]]:
        """Clone a template group with its children (except skipped roles). Returns (new group, name map)."""
        T = self.T
        x, y, w, h = root.box
        if resize:
            w2, h2 = resize
        else:
            w2, h2 = w, h
        g = B.group(root.visual["visualGroup"]["displayName"].split("[")[0].strip() or key, key, x, y, w2, h2, z=z, hidden=hidden)
        names = {root.name: g}
        skip_names = set()
        for d in T.page.descendants(root.name):
            role = T.role_of(d["name"])
            if role in skip_roles or d["name"] in skip_names:
                skip_names.add(d["name"])
                skip_names.update(x["name"] for x in T.page.descendants(d["name"]))
        children = [d for d in T.page.descendants(root.name) if d["name"] not in skip_names]
        # parents first
        children.sort(key=lambda d: len([1 for _ in self._ancestors(d)]))
        warned = False
        for d in children:
            c = B.clone(d, f"{key}:{d['name']}")
            pos = d["position"]
            cw, ch = pos.get("width", 0), pos.get("height", 0)
            if resize and d.get("parentGroupName") == root.name and abs(cw - w) < 1 and abs(ch - h) < 1:
                cw, ch = w2, h2          # background that fills the group grows with it
            link = c.get("visual", {}).get("visualContainerObjects", {}).get("visualLink")
            if link:
                ltype = literal_value((link[0].get("properties", {})).get("type"))
                if ltype in ("PageNavigation", "Bookmark"):
                    c["visual"]["visualContainerObjects"].pop("visualLink")
                    warned = True
            names[d["name"]] = c["name"]
            B.add(c, pos.get("x", 0), pos.get("y", 0), cw, ch, names.get(d.get("parentGroupName")), pos.get("z", 1000),
                  hidden=bool(d.get("isHidden")))
        if warned:
            self.res.warnings.append("template: links to template pages or bookmarks were removed from decorative buttons")
        return g, names

    def _ancestors(self, d: dict):
        p = d.get("parentGroupName")
        while p:
            yield p
            p = self.T.page.visuals.get(p, {}).get("parentGroupName")

    def _rel(self, item: Item, group: Item) -> tuple[float, float]:
        return item.box[0] - group.box[0], item.box[1] - group.box[1]

    # ------------------------------------------------------------------ header and tabs
    def _header(self, B: Builder, page: Page) -> None:
        T = self.T
        H = T.first("header")
        g, names = self._clone_tree(B, H, {"tab", "tab-active", "drop"}, "header", 8000)
        title = T.first("title")
        tabs = sorted(T.all("tab") + T.all("tab-active"), key=lambda i: i.box[0])
        n = len(self.nav["tabs"])
        if n and tabs:
            first = tabs[0]
            tw = self.report_cfg.get("tabWidth", first.box[2])
            step_gap = (tabs[1].box[0] - first.box[0] - first.box[2]) if len(tabs) > 1 else 14
            right = self.report_cfg.get("tabsRight", tabs[-1].box[0] + tabs[-1].box[2])
            total = n * tw + (n - 1) * step_gap
            if self.report_cfg.get("tabsAlign", "right") == "left":
                x0 = first.box[0]
            else:
                x0 = right - total
            if title and x0 < title.box[0] + 200:
                avail = right - (title.box[0] + 200)
                tw = max(80, (avail - (n - 1) * step_gap) / n)
                x0 = right - (n * tw + (n - 1) * step_gap)
                self.res.warnings.append(f"{n} tabs do not fit at the template width: tab width reduced to {round(tw)}")
            active = self.nav["page_tab"].get(page.name)
            for i, (label, target) in enumerate(self.nav["tabs"]):
                base = T.first("tab-active") if i == active and T.first("tab-active") else (T.first("tab") or T.first("tab-active"))
                b = B.clone(base.visual, f"tab:{i}")
                set_button_text(b, label)
                vco = b["visual"].setdefault("visualContainerObjects", {})
                vco["title"] = [{"properties": {"text": text(label)}}]
                vco["visualLink"] = [{"properties": {"show": lit("true"), "type": lit("'PageNavigation'"),
                                                     "navigationSection": text(target)}}]
                rx, ry = x0 + i * (tw + step_gap) - H.box[0], first.box[1] - H.box[1]
                B.add(b, rx, ry, tw, first.box[3], g, 7000 - i)
            if title:
                tv = B.visuals[names[title.name]]
                tv["position"]["width"] = round(min(title.box[2], x0 - title.box[0] - 10), 2)
        if title:
            set_textbox(B.visuals[names[title.name]], self.report_cfg.get("title", self.project.display_name))

    def _subtabs(self, B: Builder, page: Page, y: float) -> float:
        pages = self.nav["subtabs"].get(page.name)
        if not pages:
            return y
        T = self.T
        cfg = self.report_cfg.get("subtabs", {})
        w, h, gap = cfg.get("width", 160), cfg.get("height", 32), 10
        n = len(pages)
        if n * w + (n - 1) * gap > self.FULL:                # a row wider than the page would stretch the canvas
            w = (self.FULL - (n - 1) * gap) / n
            msg = f"{n} sub-tabs do not fit at the template width: sub-tab width reduced to {round(w)}"
            if msg not in self.res.warnings:
                self.res.warnings.append(msg)
        g = B.group("Subtabs", "subtabs", self.M, y, n * w + (n - 1) * gap, h, z=4500)
        page_bg = color_value((T.page.meta.get("objects", {}).get("background") or [{}])[0].get("properties", {}).get("color"))
        for i, (name, label) in enumerate(pages):
            active = name == page.name
            base = T.first("tab-active") if active and T.first("tab-active") else (T.first("tab") or T.first("tab-active"))
            b = B.clone(base.visual, f"subtab:{i}")
            set_button_text(b, label)
            if not active:
                for e in b["visual"].get("objects", {}).get("fill", []):
                    if color_value(e.get("properties", {}).get("fillColor")) == page_bg:
                        e["properties"]["fillColor"] = color("#FFFFFF")
            vco = b["visual"].setdefault("visualContainerObjects", {})
            vco["title"] = [{"properties": {"text": text(label)}}]
            vco["visualLink"] = [{"properties": {"show": lit("true"), "type": lit("'PageNavigation'"),
                                                 "navigationSection": text(name)}}]
            B.add(b, i * (w + gap), 0, w, h, g, 1000 + i)
        return y + h + 20

    # ------------------------------------------------------------------ filter bar
    def _slicer_label(self, v: dict, page: Page | None = None) -> str:
        header, shown = None, True
        for e in v["visual"].get("objects", {}).get("header", []):
            props = e.get("properties", {})
            header = header or literal_value(props.get("text"))
            if literal_value(props.get("show")) == "false":
                shown = False
        if header and shown:
            return header
        above = self._text_above(v, page) if page else None     # what the reader saw: the label above
        if above:
            return above
        if header:
            return header
        p = projections(v)
        if p:
            return p[0].get("displayName") or p[0].get("queryRef", "").split(".")[-1]
        return "Filter"

    @staticmethod
    def _text_above(v: dict, page: Page) -> str | None:
        """A slicer without a header text often has its label in a text box right above it."""
        x, y = page.absolute(v)
        w = v["position"].get("width", 0)
        best = None
        for o in page.visuals.values():
            if o.get("visual", {}).get("visualType") != "textbox" or o.get("isHidden"):
                continue
            ox, oy = page.absolute(o)
            ow, oh = o["position"].get("width", 0), o["position"].get("height", 0)
            gap = y - (oy + oh)
            overlap = min(x + w, ox + ow) - max(x, ox)
            if -12 <= gap <= 30 and overlap >= min(w, ow) * 0.5:
                words = " ".join(r.get("value", "") for e in o["visual"].get("objects", {}).get("general", [])
                                 for para in e.get("properties", {}).get("paragraphs", []) or []
                                 for r in para.get("textRuns", []) or []).strip() or title_of(o) or ""
                if words and len(words) <= 40 and (best is None or gap < best[0]):
                    best = (gap, words)
        return best[1] if best else None

    def _style_slicer(self, B, src: dict, tpl: Item, label: str) -> dict:
        v = copy.deepcopy(tpl.visual)
        v["name"] = src["name"]
        for k in ("howCreated", "filterConfig", "parentGroupName"):
            v.pop(k, None)
        vis, sv = v["visual"], src["visual"]
        vis["query"] = sv["query"]
        o, so = vis.setdefault("objects", {}), sv.get("objects", {})
        tmode = slicer_mode(tpl.visual) or "Dropdown"
        o["data"] = copy.deepcopy(so.get("data") or [{"properties": {}}])
        for e in o["data"]:
            for k in ("startDate", "endDate"):
                e.get("properties", {}).pop(k, None)
            e.setdefault("properties", {})["mode"] = lit(f"'{tmode}'")
        for k in ("selection", "general"):
            if k in so:
                o[k] = copy.deepcopy(so[k])
            else:
                o.pop(k, None)
        hdr = default_entry(o, "header")
        if hdr is None:
            o["header"] = [{"properties": {"show": lit("true")}}]
            hdr = o["header"][0]
        hdr.setdefault("properties", {})["text"] = text(label)
        vco = vis.setdefault("visualContainerObjects", {})
        if "title" in vco:
            for e in vco["title"]:
                e.get("properties", {}).pop("text", None)
        if "syncGroup" in sv:
            vis["syncGroup"] = sv["syncGroup"]
        else:
            vis.pop("syncGroup", None)
        if src.get("filterConfig"):
            v["filterConfig"] = src["filterConfig"]
        return v

    def _style_date_slicer(self, src: dict, tpl: Item) -> dict:
        v = copy.deepcopy(tpl.visual)
        v["name"] = src["name"]
        for k in ("howCreated", "filterConfig", "parentGroupName"):
            v.pop(k, None)
        vis, sv = v["visual"], src["visual"]
        vis["query"] = sv["query"]
        o, so = vis.setdefault("objects", {}), sv.get("objects", {})
        o["data"] = copy.deepcopy(so.get("data") or [])
        for k in ("selection", "general"):
            if k in so:
                o[k] = copy.deepcopy(so[k])
            else:
                o.pop(k, None)
        if "syncGroup" in sv:
            vis["syncGroup"] = sv["syncGroup"]
        else:
            vis.pop("syncGroup", None)
        if src.get("filterConfig"):
            v["filterConfig"] = src["filterConfig"]
        return v

    def _filters(self, B: Builder, page: Page, pc: dict, src):
        T, res = self.T, self.res
        FB = T.first("filter-bar")
        panel = T.first("more-filters-panel")
        g, names = self._clone_tree(B, FB, FILTER_ROLES, "filter-bar", 7000)
        f = pc.get("filters", {}) or {}
        main = [src(r) for r in f.get("main", [])]
        right = src(f["right"]) if f.get("right") else None
        more = [src(r) for r in f.get("more", [])]
        slots = [i for i in T.all("slicer") if T.in_group(i, FB) and not T.in_group(i, panel)] or T.all("slicer")
        sd, sdl = T.first("slicer-date"), T.first("slicer-date-label")
        if right is not None and sd is None:
            more.insert(0, right)
            right = None
            res.warnings.append(f"page '{page.display_name}': template has no [slicer-date]: right filter moved to the extra filters")
        has_panel = panel is not None and T.first("more-filters") is not None
        if more and not has_panel:
            main += more
            more = []
            res.warnings.append(f"page '{page.display_name}': template has no extra-filters panel: all slicers placed in the bar")

        x0 = min(i.box[0] for i in slots)
        x1 = max(i.box[0] + i.box[2] for i in slots)
        sy, sh = slots[0].box[1], slots[0].box[3]
        n = max(len(main), 1)
        gap = 16
        sw = (x1 - x0 - (n - 1) * gap) / n
        for i, v in enumerate(main):
            sv = self._style_slicer(B, v, slots[0], self._slicer_label(v, page))
            B.add(sv, x0 + i * (sw + gap) - FB.box[0], sy - FB.box[1], sw, sh, g, 3000 + i)
        if right is not None:
            label = self._slicer_label(right, page)
            if slicer_mode(right) in DATE_MODES:
                if sdl:
                    lv = B.clone(sdl.visual, "date-label")
                    set_textbox(lv, "Data" if label in ("Date", "Data") else label)
                    rx, ry = self._rel(sdl, FB)
                    B.add(lv, rx, ry, sdl.box[2], sdl.box[3], g, 8000)
                rx, ry = self._rel(sd, FB)
                B.add(self._style_date_slicer(right, sd), rx, ry, sd.box[2], sd.box[3], g, 1000)
            else:
                top = sdl.box[1] if sdl else sd.box[1]
                bottom = sd.box[1] + sd.box[3]
                sv = self._style_slicer(B, right, slots[0], label)
                B.add(sv, sd.box[0] - FB.box[0], top - FB.box[1], sd.box[2], max(bottom - top, sh), g, 1000)

        toggle = None
        apply_btn = T.first("apply-filters")
        if more:
            plus = B.clone(T.first("more-filters").visual, "more-filters")
            minus_item = T.first("less-filters") or T.first("more-filters")
            minus = B.clone(minus_item.visual, "less-filters")
            bm_more, bm_less = uid(page.name, "bm-more"), uid(page.name, "bm-less")
            for b, bm in ((plus, bm_more), (minus, bm_less)):
                b["visual"].setdefault("visualContainerObjects", {})["visualLink"] = [{"properties": {
                    "show": lit("true"), "type": lit("'Bookmark'"), "bookmark": text(bm)}}]
            mi = T.first("more-filters")
            rx, ry = self._rel(mi, FB)
            B.add(plus, rx, ry, mi.box[2], mi.box[3], g, 2000)
            rx2, ry2 = self._rel(minus_item, FB)
            B.add(minus, rx2, ry2, minus_item.box[2], minus_item.box[3], g, 5000, hidden=True)
            toggle = self._panel(B, page, more, panel, slots[0], plus["name"], minus["name"])
        if apply_btn:
            rx, ry = self._rel(apply_btn, FB)
            av = B.clone(apply_btn.visual, "apply-filters")
            vco = av["visual"].setdefault("visualContainerObjects", {})
            link = (vco.get("visualLink") or [{}])[0].get("properties", {})
            if literal_value(link.get("type")) != "ApplyAllSlicers":     # a sample button may have no action
                vco["visualLink"] = [{"properties": {"show": lit("true"), "type": lit("'ApplyAllSlicers'")}}]
            B.add(av, rx, ry, apply_btn.box[2], apply_btn.box[3], g, 6000)

        note_text = pc.get("note", self.report_cfg.get("note"))
        if note_text and T.first("note"):
            ni = T.first("note")
            nv = B.clone(ni.visual, "note")
            set_textbox(nv, note_text)
            rx, ry = self._rel(ni, FB)
            B.add(nv, rx, ry, ni.box[2], ni.box[3], g, 7000)
        lu = self.report_cfg.get("lastUpdate")
        if lu and T.first("last-update"):
            li = T.first("last-update")
            lv = self._last_update(B, li, lu)
            rx, ry = self._rel(li, FB)
            B.add(lv, rx, ry, li.box[2], li.box[3], g, 7010)
        return toggle

    def _panel(self, B, page, more, panel: Item, slot_tpl: Item, plus, minus):
        T = self.T
        per_row = int(self.defaults["moreFiltersPerRow"])
        samples = [i for i in T.all("slicer") if T.in_group(i, panel)]
        sample = samples[0] if samples else slot_tpl
        px, py, pw, ph = panel.box
        left = sample.box[0] - px if samples else self.M
        top = sample.box[1] - py if samples else 34
        sh = sample.box[3]
        rows = (len(more) + per_row - 1) // per_row
        row_h = sh + 16
        bottom_pad = (ph - top - sh) if samples else 18
        new_h = max(ph, top + rows * row_h - 16 + bottom_pad)
        g, _ = self._clone_tree(B, panel, FILTER_ROLES - {"more-filters-panel"} | {"slicer"}, "more-filters-panel", 6000,
                                hidden=True, resize=(pw, new_h))
        avail = pw - 2 * left
        sw = (avail - (per_row - 1) * 16) / per_row
        for i, v in enumerate(more):
            r, c = divmod(i, per_row)
            label = self._slicer_label(v, page)
            if slicer_mode(v) in DATE_MODES and T.first("slicer-date"):
                sv = self._style_date_slicer(v, T.first("slicer-date"))
                hdr = default_entry(sv["visual"]["objects"], "header")
                if hdr is None:
                    sv["visual"]["objects"]["header"] = [{"properties": {}}]
                    hdr = sv["visual"]["objects"]["header"][0]
                hdr["properties"].update({"show": lit("true"), "text": text(label)})
            else:
                sv = self._style_slicer(B, v, sample, label)
            B.add(sv, left + c * (sw + 16), top + r * row_h, sw, sh, g, 1000 + i)
        return g, plus, minus

    def _last_update(self, B, li: Item, cfg: dict) -> dict:
        v = B.clone(li.visual, "last-update")
        style = {}
        try:
            style = li.visual["visual"]["objects"]["general"][0]["properties"]["paragraphs"][0]["textRuns"][0].get("textStyle", {})
        except (KeyError, IndexError, TypeError):
            pass
        table = cfg["table"]
        if cfg.get("measure"):
            expr = {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": cfg["measure"]}}
        else:
            col = cfg["column"]
            fn = {"min": 3, "max": 4}.get(cfg.get("aggregation", "max"), 4)
            expr = {"Aggregation": {"Expression": {"Column": {"Expression": {"Subquery": {"Query": {
                "Version": 2, "From": [{"Name": "u", "Entity": table, "Type": 0}],
                "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "u"}}, "Property": col}, "Name": f"{table}.{col}"}],
                "OrderBy": [{"Direction": 1, "Expression": {"Column": {"Expression": {"SourceRef": {"Source": "u"}}, "Property": col}}}]}}},
                "Property": f"{table}.{col}"}}, "Function": fn}}
        paras = [{"textRuns": [{"value": cfg.get("label", "Last update: "), "textStyle": style},
                               {"value": {"propertyIdentifier": {"objectName": "values", "propertyName": "expr"},
                                          "selector": {"id": "lastUpdate"}}, "textStyle": dict(style, fontWeight="bold")}]}]
        if cfg.get("suffix"):
            paras.append({"textRuns": [{"value": cfg["suffix"], "textStyle": style}]})
        v["visual"]["objects"] = {"general": [{"properties": {"paragraphs": paras}}],
                                  "values": [{"properties": {"expr": {"expr": expr},
                                                             "formatString": text(cfg.get("format", "dd/MM/yyyy"))},
                                              "selector": {"id": "lastUpdate"}}]}
        return v

    # ------------------------------------------------------------------ KPI row
    def _card_titles(self, v: dict) -> list[str]:
        titles = []
        labels = {}
        for e in v["visual"].get("objects", {}).get("label", []):
            md = e.get("selector", {}).get("metadata")
            t = literal_value(e.get("properties", {}).get("text"))
            if md and t:
                labels[md] = t
        projs = projections(v)
        own = title_of(v)
        if own and len(projs) == 1:
            return [own]
        for p in projs:
            ref = p.get("queryRef", "")
            prop = ref.split(".", 1)[-1].rstrip(")") if "." in ref else ref
            titles.append(labels.get(ref) or p.get("displayName") or p.get("nativeQueryRef") or prop)
        return titles

    def _kpis(self, B: Builder, items: list, src, y: float) -> float:
        if not items:
            return y
        T = self.T
        bg, card = T.first("kpi-bg"), T.first("kpi-card")
        ox, oy = card.box[0] - bg.box[0], card.box[1] - bg.box[1]
        pad_r = bg.box[2] - ox - card.box[2]
        ctype = card.visual["visual"]["visualType"]
        role = "Data" if ctype == "cardVisual" else "Values"
        entries = []
        for it in items:
            it = {"visual": it} if isinstance(it, str) else dict(it)
            v = src(it["visual"])
            t = v["visual"]["visualType"]
            projs = projections(v)
            titles = it.get("titles") or self._card_titles(v)
            if t in ("card", "cardVisual") and projs:
                split = it.get("split", self.defaults["splitMultiCards"]) and len(projs) > 1
                groups = [[p] for p in projs] if split else [projs]
                for gi, ps in enumerate(groups):
                    title = it.get("title") if not split and it.get("title") else titles[gi] if gi < len(titles) else ""
                    entries.append(("card", v, ps, title, gi == 0))
            else:
                entries.append(("custom", v, None, it.get("title"), True))
        n = len(entries)
        w = (self.FULL - (n - 1) * self.G) / n
        h = bg.box[3]
        g = B.group("KPIs", "kpis", self.M, y, self.FULL, h, z=5000)
        for i, (k, v, ps, title, first) in enumerate(entries):
            x = i * (w + self.G)
            B.add(B.clone(bg.visual, f"kpi-bg:{i}"), x, 0, w, h, g, 2000 + i)
            if k == "card":
                c = B.clone(card.visual, f"kpi:{i}")
                if first:
                    c["name"] = v["name"]
                c["visual"]["query"] = {"queryState": {role: {"projections": copy.deepcopy(ps)}}}
                keep_number_format(c, v, ps)
                if title is not None:
                    if self.defaults["kpiTitleCase"] == "upper":
                        title = title.upper()
                    set_title(c, title)
                if v.get("filterConfig"):
                    c["filterConfig"] = v["filterConfig"]
                B.add(c, x + ox, oy, w - ox - pad_r, card.box[3], g, 5000 + i)
            else:
                vco = v["visual"].setdefault("visualContainerObjects", {})
                for key in ("background", "border", "dropShadow"):
                    vco.pop(key, None)
                vco["background"] = [{"properties": {"show": lit("false")}}]
                if title:
                    set_title(v, title)
                B.add(v, x + 16, 16, w - 32, h - 32, g, 5000 + i)
        return y + h + self.G

    # ------------------------------------------------------------------ rows of charts and tables
    def _pads(self, sample_role: str) -> tuple[float, float, float, float]:
        T = self.T
        for s in T.all(sample_role) or T.all("chart"):
            for c in T.all("container"):
                if T.inside(s, c):
                    return (s.box[0] - c.box[0], s.box[1] - c.box[1],
                            c.box[0] + c.box[2] - s.box[0] - s.box[2], c.box[1] + c.box[3] - s.box[1] - s.box[3])
        return (32, 26, 32, 24)

    def _container(self, B: Builder, key: str, x, y, w, h, z) -> str:
        T = self.T
        ct = T.first("container")
        if "visualGroup" in ct.visual:
            g, _ = self._clone_tree(B, ct, {"chart", "table", "table-note", "drop"}, f"ct:{key}", z, resize=(w, h))
            B.visuals[g]["position"].update({"x": round(x, 2), "y": round(y, 2)})
            # decoration of the container stays below the chart or table placed in it
            kids = sorted((v for v in B.visuals.values() if v.get("parentGroupName") == g), key=lambda v: v["position"]["z"])
            for i, v in enumerate(kids):
                v["position"]["z"] = i * 10
            return g
        g = B.group(f"Container {key}", f"ct:{key}", x, y, w, h, z=z)
        B.add(B.clone(ct.visual, f"ct-bg:{key}"), 0, 0, w, h, g, 0)
        return g

    def _vco_style(self, v: dict, tpl: Item | None, title: str | None) -> None:
        vco = v["visual"].setdefault("visualContainerObjects", {})
        tvco = tpl.visual["visual"].get("visualContainerObjects", {}) if tpl else {}
        for k in VCO_STYLE_KEYS:
            vco.pop(k, None)
            if k in tvco:
                vco[k] = copy.deepcopy(tvco[k])
        if tpl and "title" in tvco:
            props = {k: val for k, val in (tvco["title"][0].get("properties", {})).items() if k != "text"}
            orig = (vco.get("title") or [{}])[0].get("properties", {})
            old = orig.get("text")
            if title is None and literal_value(orig.get("show")) == "false":
                props["show"] = lit("false")    # a hidden title would show the field names
            vco["title"] = [{"properties": props}]
            if title is not None:
                vco["title"][0]["properties"]["text"] = text(title)
            elif old is not None:
                vco["title"][0]["properties"]["text"] = old
        elif title is not None:
            set_title(v, title)

    def _style_chart(self, v: dict, as_: str | None, title: str | None) -> dict:
        T = self.T
        vis = v["visual"]
        if vis["visualType"] == "pieChart" and (as_ == "donut" or (as_ is None and self.defaults["pieToDonut"])):
            vis["visualType"] = "donutChart"
            self.res.decisions.append(f"pie chart '{title_of(v) or v['name']}' converted to donut")
        tpl = T.first("chart")
        o = vis.setdefault("objects", {})
        t = vis["visualType"]
        if tpl:
            to = tpl.visual["visual"].get("objects", {})
            for key, allowed in CHART_STYLE.items():
                if key in ("categoryAxis", "valueAxis") and t not in AXIS_TYPES:
                    continue
                if key in ("labels", "legend") and key not in o and t not in AXIS_TYPES | {"donutChart", "pieChart", "funnel", "treemap"}:
                    continue
                e = default_entry(to, key)
                if e:
                    props = {k: val for k, val in e.get("properties", {}).items() if k in allowed}
                    if props:
                        set_props(o, key, props)
            q = vis.get("query", {}).get("queryState", {})
            n_y = len(q.get("Y", {}).get("projections", [])) + len(q.get("Y2", {}).get("projections", []))
            single = "Series" not in q and n_y == 1
            tfill = default_entry(to, "dataPoint")
            if single and tfill and not any("selector" not in e for e in o.get("dataPoint", []) if e.get("properties")):
                o.setdefault("dataPoint", []).append(copy.deepcopy(tfill))
        self._vco_style(v, tpl, title)
        return v

    def _style_table(self, v: dict, title: str | None, new_w: float, old_w: float) -> dict:
        tpl = self.T.first("table")
        o = v["visual"].setdefault("objects", {})
        if tpl:
            to = tpl.visual["visual"].get("objects", {})
            for key in TABLE_STYLE_KEYS:
                e = default_entry(to, key)
                if e and e.get("properties"):
                    set_props(o, key, e["properties"])
        if v["visual"]["visualType"] == "tableEx" and old_w:
            scale = new_w / old_w
            for e in o.get("columnWidth", []):
                val = literal_value(e.get("properties", {}).get("value"))
                if isinstance(val, str) and val.endswith("D"):
                    e["properties"]["value"] = lit(f"{round(float(val[:-1]) * scale, 2)}D")
        self._vco_style(v, tpl or self.T.first("chart"), title)
        return v

    def _row(self, B: Builder, row: list, src, y: float) -> float:
        items = [{"visual": it} if isinstance(it, str) else dict(it) for it in row]
        if not items:
            return y
        fr = [frac(it.get("width", 1 / len(items))) for it in items]
        visuals = [src(it["visual"]) for it in items]
        heights = [it.get("height") or DEFAULT_HEIGHT.get(kind(v), 350) for it, v in zip(items, visuals)]
        h_row = max(heights)
        x = self.M
        T = self.T
        note_item = T.first("table-note")
        for i, (it, v, f) in enumerate(zip(items, visuals, fr)):
            w = f * (self.FULL + self.G) - self.G
            k = kind(v)
            sample = "table" if k in ("table", "matrix") else "chart"
            pl, pt, pr, pb = self._pads(sample)
            g = self._container(B, it["visual"], x, y, w, h_row, 1000 - i)
            title = it.get("title")
            old_w = v["position"].get("width", w)
            if k in ("table", "matrix"):
                self._style_table(v, title, w - pl - pr, old_w)
                note = it.get("note", True) and note_item is not None
                if note:
                    ct = next((c for c in T.all("container") if T.inside(note_item, c)), None)
                    if ct:
                        nb = ct.box[1] + ct.box[3] - note_item.box[1]
                        nv = B.clone(note_item.visual, f"note:{it['visual']}")
                        B.add(nv, note_item.box[0] - ct.box[0], h_row - nb, w - (ct.box[2] - note_item.box[2]),
                              note_item.box[3], g, 500)
                        pb = max(pb, nb + 4)
            elif k == "chart":
                self._style_chart(v, it.get("as"), title)
            else:
                self._vco_style(v, T.first("chart"), title)
            B.add(v, pl, pt, w - pl - pr, h_row - pt - pb, g, 1000)
            x += w + self.G
        return y + h_row + self.G

    # ------------------------------------------------------------------ bookmarks for extra filters
    def _bookmarks(self, page: Page, panel: str, plus: str, minus: str) -> None:
        targets = [panel, plus, minus] + [v["name"] for v in page.descendants(panel)]
        for show in (True, False):
            containers = {}
            for v in page.visuals.values():
                if "visual" not in v:
                    continue
                sv = {"visualType": v["visual"]["visualType"], "objects": {}}
                if (v["name"] == plus and show) or (v["name"] == minus and not show):
                    sv["display"] = {"mode": "hidden"}
                containers[v["name"]] = {"singleVisual": sv}
            name = uid(page.name, "bm-more" if show else "bm-less")
            self.new_bookmarks.add(name)
            self.project.bookmarks[name] = {
                "$schema": BOOKMARK_SCHEMA,
                "displayName": f"{'More' if show else 'Less'} filters - {page.display_name.strip()}",
                "name": name,
                "options": {"applyOnlyToTargetVisuals": True, "targetVisualNames": targets, "suppressData": True},
                "explorationState": {"version": "1.3", "activeSection": page.name,
                                     "sections": {page.name: {"visualContainers": containers,
                                                              "visualContainerGroups": {panel: {"isHidden": not show}}}}}}

    def _prune_bookmarks(self, migrated: set[str]) -> None:
        """Old bookmarks of migrated pages: drop references to removed visuals; remove display-only bookmarks
        (they showed or hid parts of the old layout) that no button uses any more."""
        import json as _json
        p = self.project
        pages = {pg.name: pg for pg in p.pages}
        alive = {v for pg in p.pages for v in pg.visuals}
        links = _json.dumps([v.get("visual", {}).get("visualContainerObjects", {}).get("visualLink", [])
                             for pg in p.pages for v in pg.visuals.values()])
        removed = []
        for name, b in list(p.bookmarks.items()):
            if name in self.new_bookmarks:
                continue
            st = b.get("explorationState", {})
            secs = st.get("sections", {})
            if not any(sec in migrated for sec in secs):
                continue
            has_filters = bool(st.get("filters")) or any(
                s_.get("filters") or any(vc.get("singleVisual", {}).get("activeProjections") or vc.get("filters")
                                         for vc in s_.get("visualContainers", {}).values())
                for s_ in secs.values())
            display_only = b.get("options", {}).get("suppressData") or not has_filters
            if display_only and name not in links:
                del p.bookmarks[name]
                removed.append(b.get("displayName", name))
                continue
            for sec, s_ in secs.items():
                if sec in pages:
                    for key in ("visualContainers", "visualContainerGroups"):
                        if key in s_:
                            s_[key] = {k: v for k, v in s_[key].items() if k in pages[sec].visuals}
            opts = b.get("options", {})
            if "targetVisualNames" in opts:
                opts["targetVisualNames"] = [t for t in opts["targetVisualNames"] if t in alive]
        if removed:
            self.res.decisions.append(f"{len(removed)} bookmarks of the old layout removed (no button uses them): "
                                      + ", ".join(removed[:8]) + ("..." if len(removed) > 8 else ""))
        if p.bookmarks_meta:
            p.bookmarks_meta["items"] = [i for i in p.bookmarks_meta.get("items", [])
                                         if i.get("name") in p.bookmarks or "children" in i]

    # ------------------------------------------------------------------ report.json
    def _report_json(self, tpl: Project) -> None:
        src = self.project.report
        new = copy.deepcopy(tpl.report)
        new["resourcePackages"] = [p for p in src.get("resourcePackages", []) if p.get("type") == "CustomVisual"] + \
            [p for p in new.get("resourcePackages", []) if p.get("type") != "CustomVisual"]
        self._keep_used_images(src, new)
        self._keep_base_theme(src, new)
        for k in ("filterConfig", "publicCustomVisuals"):
            if src.get(k):
                new[k] = src[k]
            else:
                new.pop(k, None)
        order = ["$schema", "themeCollection", "filterConfig", "objects", "publicCustomVisuals", "resourcePackages", "settings"]
        rest = [k for k in new if k not in order]
        self.project.report = {k: new[k] for k in order + rest if k in new}


    def _keep_base_theme(self, src: dict, new: dict) -> None:
        """A template saved without a base theme would leave the report with none, and Power BI's
        defaults (card image size, donut labels...) would change. Then the report keeps its own."""
        tc = new.setdefault("themeCollection", {})
        base = src.get("themeCollection", {}).get("baseTheme")
        if tc.get("baseTheme") or not base:
            return
        items = [it for pkg in src.get("resourcePackages", []) if pkg.get("type") == "SharedResources"
                 for it in pkg.get("items", []) if it.get("type") == "BaseTheme" and it.get("name") == base.get("name")]
        if not items:
            return
        f = self.project.report_dir / "StaticResources" / "SharedResources" / items[0].get("path", "")
        if not f.is_file():
            return
        new["themeCollection"] = {"baseTheme": copy.deepcopy(base), **tc}
        pkg = next((p for p in new.setdefault("resourcePackages", []) if p.get("type") == "SharedResources"), None)
        if pkg is None:
            pkg = {"name": "SharedResources", "type": "SharedResources", "items": []}
            new["resourcePackages"].insert(0, pkg)
        pkg.setdefault("items", []).append(copy.deepcopy(items[0]))
        self.project.extra_static.append((f, f"SharedResources/{items[0]['path']}"))
        self.res.changes.append(f"base theme {base.get('name')} of the report kept (the template has none)")

    def _keep_used_images(self, src: dict, new: dict) -> None:
        """Images of the report that kept visuals still use (icons in a card, for example) stay."""
        used = set()
        for page in self.project.pages:
            for v in page.visuals.values():
                used.update(re.findall(r'"ItemName": "([^"]+)"', json.dumps(v, ensure_ascii=False)))
        have = {it.get("name") for pkg in new.get("resourcePackages", []) for it in pkg.get("items", [])}
        keep = [it for pkg in src.get("resourcePackages", []) if pkg.get("type") == "RegisteredResources"
                for it in pkg.get("items", []) if it.get("name") in used - have]
        if not keep:
            return
        pkg = next((p for p in new.setdefault("resourcePackages", []) if p.get("type") == "RegisteredResources"), None)
        if pkg is None:
            pkg = {"name": "RegisteredResources", "type": "RegisteredResources", "items": []}
            new["resourcePackages"].append(pkg)
        base = self.project.report_dir / "StaticResources" / "RegisteredResources"
        for it in keep:
            f = base / it.get("path", it["name"])
            if f.is_file():
                pkg.setdefault("items", []).append(copy.deepcopy(it))
                self.project.extra_static.append((f, f"RegisteredResources/{it.get('path', it['name'])}"))
        self.res.changes.append(f"{len(keep)} images of the report kept (still used by kept visuals)")


def load_layout(path: str | Path) -> dict:
    path = Path(path)
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        import json
        return json.loads(raw)
    import yaml
    return _page_refs_as_text(yaml.safe_load(raw))


def _page_refs_as_text(layout):
    """Page names made only of digits (e.g. 90817263544536271809) are read by YAML as numbers."""
    if not isinstance(layout, dict):
        return layout
    for pc in layout.get("pages") or []:
        if isinstance(pc, dict) and isinstance(pc.get("source"), int):
            pc["source"] = str(pc["source"])
    for g in (layout.get("report") or {}).get("groups") or []:
        for i, x in enumerate(g.get("pages") or []):
            if isinstance(x, int):
                g["pages"][i] = str(x)
            elif isinstance(x, dict) and isinstance(x.get("source"), int):
                x["source"] = str(x["source"])
    return layout
