"""Generate the fictitious examples in ``examples/``.

- ``examples/template-aurora``: a designer template ("Aurora") with every tag of pbi-retrofit;
- ``examples/report-sales``: an old-style sales report with synthetic data (M ``#table``) to migrate.

Everything is invented: names, colors, data. Run ``python tools/make_examples.py`` to rebuild them.
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import struct
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"

S_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.7.0/schema.json"
S_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
S_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json"
S_REPORT = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.2.0/schema.json"
S_VERSION = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"
S_PBIR = "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json"
S_PBISM = "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json"
S_PBIP = "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json"
S_PLATFORM = "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json"
S_BOOKMARK = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/2.1.0/schema.json"
S_BOOKMARKS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json"
VERSIONS = {"visual": "2.1.0", "report": "2.1.0", "page": "2.0.0"}


# ---------------------------------------------------------------- expression helpers
def L(v):
    return {"expr": {"Literal": {"Value": v}}}


def S(s):
    return L("'" + s.replace("'", "''") + "'")


def D(n):
    return L(f"{n}D")


def B(b):
    return L("true" if b else "false")


def C(hex_):
    return {"solid": {"color": S(hex_)}}


def TC(color_id, percent=0):
    return {"solid": {"color": {"expr": {"ThemeDataColor": {"ColorId": color_id, "Percent": percent}}}}}


def name(*parts):
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:20]


def guid(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "pbi-retrofit-example/" + "/".join(parts)))


def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas(entity, prop):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(field, active=False):
    inner = field.get("Column") or field.get("Measure")
    entity = inner["Expression"]["SourceRef"]["Entity"]
    p = {"field": field, "queryRef": f"{entity}.{inner['Property']}", "nativeQueryRef": inner["Property"]}
    if active:
        p["active"] = True
    return p


def alt(tag):
    return {"general": [{"properties": {"altText": S(f"[{tag}]")}}]} if tag else {}


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- visuals
class Page:
    def __init__(self, key, display, width=1280, height=720, background=None, hidden=False):
        self.key, self.name, self.display = key, name("page", key), display
        self.width, self.height, self.background, self.hidden = width, height, background, hidden
        self.visuals: dict[str, dict] = {}
        self.abs: dict[str, tuple[float, float]] = {}
        self.order = 0
        self.interactions = []

    def add(self, key, visual=None, box=(0, 0, 100, 100), parent=None, z=None, group=None, hidden=False):
        """box is absolute; parent is the key of a group."""
        n = name(self.key, key)
        x, y, w, h = box
        px, py = self.abs.get(name(self.key, parent), (0, 0)) if parent else (0, 0)
        self.order += 1
        v = {"$schema": S_VISUAL, "name": n,
             "position": {"x": x - px, "y": y - py, "z": z if z is not None else self.order * 100,
                          "height": h, "width": w, "tabOrder": self.order * 100}}
        if group is not None:
            v["visualGroup"] = {"displayName": group, "groupMode": "ScaleMode"}
        else:
            v["visual"] = visual
        if parent:
            v["parentGroupName"] = name(self.key, parent)
        if hidden:
            v["isHidden"] = True
        self.visuals[n] = v
        self.abs[n] = (x, y)
        return n

    def meta(self):
        m = {"$schema": S_PAGE, "name": self.name, "displayName": self.display, "displayOption": "FitToWidth",
             "height": self.height, "width": self.width}
        if self.background:
            m["objects"] = {"background": [{"properties": {"color": C(self.background), "transparency": D(0)}}],
                            "outspace": [{"properties": {"color": C(self.background)}}]}
        if self.hidden:
            m["visibility"] = "HiddenInViewMode"
        if self.interactions:
            m["visualInteractions"] = self.interactions
        return m


def shape(fill, radius=0, tag=None, line=None):
    return {"visualType": "shape", "objects": {
        "shape": [{"properties": {"tileShape": S("rectangle"), "roundEdge": L(f"{radius}L")}}],
        "fill": [{"properties": {"fillColor": C(fill), "transparency": D(0)}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": B(bool(line)), **({"lineColor": C(line), "weight": D(1)} if line else {})}}]},
        "visualContainerObjects": alt(tag), "drillFilterOtherVisuals": True}


def textbox(words, size=12, fg="#333333", bold=False, tag=None, align=None):
    style = {"fontSize": f"{size}pt", "color": fg, "fontFamily": "Segoe UI"}
    if bold:
        style["fontWeight"] = "bold"
    para = {"textRuns": [{"value": words, "textStyle": style}]}
    if align:
        para["horizontalTextAlignment"] = align
    return {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [para]}}]},
            "visualContainerObjects": {"background": [{"properties": {"show": B(False)}}], **alt(tag)},
            "drillFilterOtherVisuals": True}


def button(label, fill, fg, tag=None, radius=8, line=None):
    return {"visualType": "actionButton", "objects": {
        "icon": [{"properties": {"show": B(False)}}],
        "fill": [{"properties": {"show": B(True)}},
                 {"properties": {"fillColor": C(fill), "transparency": D(0)}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": B(bool(line)), **({"lineColor": C(line)} if line else {})},
                     "selector": {"id": "default"}}],
        "text": [{"properties": {"show": B(True)}},
                 {"properties": {"text": S(label), "fontSize": D(11), "fontColor": C(fg)}, "selector": {"id": "default"}}],
        "shape": [{"properties": {"tileShape": S("rectangleRounded"), "rectangleRoundedCurve": L(f"{radius}L")},
                   "selector": {"id": "default"}}]},
        "visualContainerObjects": {"title": [{"properties": {"text": S(label)}}], **alt(tag)},
        "drillFilterOtherVisuals": True}


def slicer(entity, column, header, mode="Dropdown", tag=None, fg="#3B4252", sync=None, selection=None,
           header_show=True):
    v = {"visualType": "slicer",
         "query": {"queryState": {"Values": {"projections": [proj(col(entity, column), active=True)]}}},
         "objects": {"data": [{"properties": {"mode": S(mode)}}],
                     "header": [{"properties": {"show": B(header_show), "text": S(header), "fontColor": C(fg),
                                                "textSize": D(11)}}],
                     "items": [{"properties": {"textSize": D(10), "fontColor": C(fg)}}],
                     "selection": [{"properties": {"selectAllCheckboxEnabled": B(True), "singleSelect": B(False)}}]},
         "visualContainerObjects": {"background": [{"properties": {"show": B(False)}}], **alt(tag)},
         "drillFilterOtherVisuals": True}
    if mode == "Between":
        v["query"]["sortDefinition"] = {"sort": [{"field": col(entity, column), "direction": "Ascending"}],
                                        "isDefaultSort": True}
        v["objects"].pop("items")
        v["objects"]["date"] = [{"properties": {"textSize": D(10), "fontColor": C(fg)}}]
    if selection:
        v["objects"]["general"] = [{"properties": {"filter": {"filter": {
            "Version": 2, "From": [{"Name": "s", "Entity": entity, "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}},
                                                                        "Property": column}}],
                                            "Values": [[L(f"'{x}'")] for x in selection]}}}]}}}}]
    if sync:
        v["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
    return v


def title_props(title, fg="#3B4252", size=12, bold=True):
    return {"show": B(True), "text": S(title), "fontColor": C(fg), "fontSize": D(size), "bold": B(bold)}


def card_visual(entity, measures, title=None, tag=None, fg="#1F2A44"):
    vco = {"background": [{"properties": {"show": B(False)}}], **alt(tag)}
    if title:
        vco["title"] = [{"properties": title_props(title, "#6B7280", 11, False)}]
    objects = {"value": [{"properties": {"fontSize": D(26), "bold": B(True), "fontColor": C(fg)},
                          "selector": {"id": "default"}}],
               "fillCustom": [{"properties": {"show": B(False)}}],
               "outline": [{"properties": {"show": B(False)}, "selector": {"id": "default"}}]}
    if title:
        objects["label"] = [{"properties": {"show": B(False)}, "selector": {"id": "default"}}]
    return {"visualType": "cardVisual",
            "query": {"queryState": {"Data": {"projections": [proj(meas(entity, m)) for m in measures]}}},
            "objects": objects,
            "visualContainerObjects": vco, "drillFilterOtherVisuals": True}


def classic_card(entity, measure, title=None):
    vco = {}
    if title:
        vco["title"] = [{"properties": title_props(title, "#444444", 11, False)}]
    return {"visualType": "card", "query": {"queryState": {"Values": {"projections": [proj(meas(entity, measure))]}}},
            "objects": {"labels": [{"properties": {"fontSize": D(22), "color": C("#222222")}}]},
            "visualContainerObjects": vco, "drillFilterOtherVisuals": True}


def chart(vtype, category, values, title, tag=None, style=None, series=None, fill=None, extra_vco=None):
    qs = {"Category": {"projections": [proj(category, active=True)]}, "Y": {"projections": [proj(v) for v in values]}}
    if series is not None:
        qs["Series"] = {"projections": [proj(series)]}
    objs = dict(style or {})
    if fill is not None:
        objs["dataPoint"] = [{"properties": {"fill": fill}}]
    vco = {"title": [{"properties": title_props(title)}], **(extra_vco or {}), **alt(tag)}
    return {"visualType": vtype, "query": {"queryState": qs}, "objects": objs, "visualContainerObjects": vco,
            "drillFilterOtherVisuals": True}


def table(fields, title, tag=None, style=None, widths=None, extra_vco=None):
    projs = [proj(f) for f in fields]
    objs = dict(style or {})
    if widths:
        objs["columnWidth"] = [{"properties": {"value": D(w)}, "selector": {"metadata": p["queryRef"]}}
                               for p, w in zip(projs, widths)]
    vco = {"title": [{"properties": title_props(title)}], **(extra_vco or {}), **alt(tag)}
    return {"visualType": "tableEx", "query": {"queryState": {"Values": {"projections": projs}}}, "objects": objs,
            "visualContainerObjects": vco, "drillFilterOtherVisuals": True}


def matrix(rows, columns, values, title):
    return {"visualType": "pivotTable", "query": {"queryState": {
        "Rows": {"projections": [proj(f, active=True) for f in rows]},
        "Columns": {"projections": [proj(f, active=True) for f in columns]},
        "Values": {"projections": [proj(f) for f in values]}}},
        "visualContainerObjects": {"title": [{"properties": title_props(title)}]}, "drillFilterOtherVisuals": True}


def image(item):
    return {"visualType": "image", "objects": {"general": [{"properties": {"imageUrl": {"expr": {"ResourcePackageItem": {
        "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": item}}}}}]},
        "drillFilterOtherVisuals": True}


# ---------------------------------------------------------------- project writer
def write_project(folder: Path, title: str, pages: list[Page], theme: dict, theme_file: str, tables: dict,
                  images: dict[str, bytes] | None = None, bookmarks: list[dict] | None = None, culture="en-US"):
    if folder.exists():
        shutil.rmtree(folder)
    rep, mod = folder / f"{title}.Report", folder / f"{title}.SemanticModel"
    dump(folder / f"{title}.pbip", {"$schema": S_PBIP, "version": "1.0",
                                    "artifacts": [{"report": {"path": f"{title}.Report"}}],
                                    "settings": {"enableAutoRecovery": True}})
    # report
    dump(rep / ".platform", {"$schema": S_PLATFORM, "metadata": {"type": "Report", "displayName": title},
                             "config": {"version": "2.0", "logicalId": guid(title, "report")}})
    dump(rep / "definition.pbir", {"$schema": S_PBIR, "version": "4.0",
                                   "datasetReference": {"byPath": {"path": f"../{title}.SemanticModel"}}})
    d = rep / "definition"
    dump(d / "version.json", {"$schema": S_VERSION, "version": "2.0.0"})
    items = [{"name": theme_file, "path": theme_file, "type": "CustomTheme"}]
    for img in sorted(images or {}):
        items.append({"name": img, "path": img, "type": "Image"})
        (rep / "StaticResources" / "RegisteredResources").mkdir(parents=True, exist_ok=True)
        (rep / "StaticResources" / "RegisteredResources" / img).write_bytes(images[img])
    dump(rep / "StaticResources" / "RegisteredResources" / theme_file, theme)
    dump(d / "report.json", {
        "$schema": S_REPORT,
        "themeCollection": {"customTheme": {"name": theme_file, "reportVersionAtImport": VERSIONS,
                                            "type": "RegisteredResources"}},
        "objects": {"outspacePane": [{"properties": {"expanded": B(False), "visible": B(True)}}]},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": items}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})
    dump(d / "pages" / "pages.json", {"$schema": S_PAGES, "pageOrder": [p.name for p in pages],
                                      "activePageName": pages[0].name})
    for p in pages:
        dump(d / "pages" / p.name / "page.json", p.meta())
        for v in p.visuals.values():
            dump(d / "pages" / p.name / "visuals" / v["name"] / "visual.json", v)
    if bookmarks:
        dump(d / "bookmarks" / "bookmarks.json", {"$schema": S_BOOKMARKS, "items": [{"name": b["name"]} for b in bookmarks]})
        for b in bookmarks:
            dump(d / "bookmarks" / f"{b['name']}.bookmark.json", b)
    # semantic model
    dump(mod / ".platform", {"$schema": S_PLATFORM, "metadata": {"type": "SemanticModel", "displayName": title},
                             "config": {"version": "2.0", "logicalId": guid(title, "model")}})
    dump(mod / "definition.pbism", {"$schema": S_PBISM, "version": "4.2", "settings": {}})
    md = mod / "definition"
    md.mkdir(parents=True, exist_ok=True)
    (md / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n\n", encoding="utf-8", newline="\n")
    refs = "".join(f"ref table '{t}'\n" if " " in t else f"ref table {t}\n" for t in tables)
    (md / "model.tmdl").write_text(
        f"model Model\n\tculture: {culture}\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        f"\tsourceQueryCulture: {culture}\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
        f"annotation PBI_ProTooling = [\"DevMode\"]\n\n{refs}", encoding="utf-8", newline="\n")
    for tname, tmdl in tables.items():
        (md / "tables").mkdir(exist_ok=True)
        (md / "tables" / f"{tname}.tmdl").write_text(tmdl, encoding="utf-8", newline="\n")


M_TYPES = {"string": "text", "int64": "Int64.Type", "double": "number", "dateTime": "date"}


def tmdl_table(tname, columns, rows, measures):
    """columns: [(name, dataType, formatString|None)], measures: [(name, dax, format)]."""
    out = [f"table {tname}", f"\tlineageTag: {guid(tname)}", ""]
    for mname, dax, fmt in measures:
        q = f"'{mname}'" if " " in mname else mname
        out += [f"\tmeasure {q} = {dax}", f"\t\tformatString: {fmt}", f"\t\tlineageTag: {guid(tname, mname)}", ""]
    for cname, dtype, fmt in columns:
        out += [f"\tcolumn {cname}", f"\t\tdataType: {dtype}"]
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        out += [f"\t\tlineageTag: {guid(tname, cname)}",
                f"\t\tsummarizeBy: {'sum' if dtype in ('int64', 'double') else 'none'}",
                f"\t\tsourceColumn: {cname}", "", "\t\tannotation SummarizationSetBy = Automatic", ""]

    def mval(v, dtype):
        if dtype == "dateTime":
            y, m, d_ = v.split("-")
            return f"#date({int(y)}, {int(m)}, {int(d_)})"
        if dtype == "string":
            return '"' + v.replace('"', '""') + '"'
        return str(v)

    typ = ", ".join(f"{c} = {M_TYPES[t]}" for c, t, _ in columns)
    data = ",\n".join("\t\t\t\t\t\t{" + ", ".join(mval(r[i], columns[i][1]) for i in range(len(columns))) + "}"
                      for r in rows)
    out += [f"\tpartition {tname} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f"\t\t\t\t    Source = #table(type table [{typ}], {{", data, "\t\t\t\t    })",
            "\t\t\t\tin", "\t\t\t\t    Source", "", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def png(w, h, rgb_fn) -> bytes:
    raw = b"".join(b"\x00" + b"".join(bytes(rgb_fn(x, y)) for x in range(w)) for y in range(h))

    def chunk(t, data):
        c = struct.pack(">I", len(data)) + t + data
        return c + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def aurora_logo(x, y):
    """A small ring in violet and cyan, transparent outside."""
    cx = cy = 31.5
    r = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
    if 18 <= r <= 28:
        t = x / 63
        return (int(124 * (1 - t) + 34 * t), int(92 * (1 - t) + 184 * t), int(255 * (1 - t) + 207 * t), 255)
    return (0, 0, 0, 0)


# ---------------------------------------------------------------- Aurora template
NAVY, VIOLET, CYAN, PAGE_BG, INK, MUTED = "#1F2A44", "#7C5CFF", "#22B8CF", "#EEF1F6", "#3B4252", "#6B7280"
AURORA_THEME = {
    "name": "Aurora",
    "dataColors": [VIOLET, CYAN, "#F59F00", "#E8590C", "#2F9E44", "#AE3EC9", NAVY, "#868E96"],
    "background": "#FFFFFF", "foreground": INK, "tableAccent": VIOLET,
    "textClasses": {"label": {"fontFace": "Segoe UI", "color": INK}, "title": {"fontFace": "Segoe UI Semibold", "color": INK}},
}


def make_template():
    p = Page("aurora-main", "Template", background=PAGE_BG, height=776)
    # header
    p.add("header", box=(0, 0, 1280, 72), group="Header [header]", z=8000)
    p.add("header-bg", shape(NAVY), (0, 0, 1280, 72), parent="header", z=0)
    p.add("logo", image("aurora-logo.png"), (24, 14, 44, 44), parent="header", z=100)
    p.add("title", textbox("Report title", 18, "#FFFFFF", True, tag="title"), (80, 11, 420, 50), parent="header", z=200)
    p.add("tab-active", button("Page 1", VIOLET, "#FFFFFF", tag="tab-active"), (896, 20, 112, 32), parent="header", z=300)
    p.add("tab", button("Page 2", "#2E3B5E", "#FFFFFF", tag="tab"), (1016, 20, 112, 32), parent="header", z=400)
    p.add("tab-3", button("Page 3", "#2E3B5E", "#FFFFFF", tag="tab"), (1136, 20, 112, 32), parent="header", z=500)
    # filter bar
    p.add("filter-bar", box=(0, 72, 1280, 120), group="Filters [filter-bar]", z=7000)
    p.add("fb-bg", shape("#FFFFFF"), (0, 72, 1280, 120), parent="filter-bar", z=0)
    for i in range(4):
        p.add(f"slicer-{i}", slicer("Sample", "Category", f"Filter {i + 1}", tag="slicer",
                                    selection=["A"] if i == 0 else None),
              (24 + i * 196, 86, 180, 56), parent="filter-bar", z=1000 + i)
    p.add("more", button("+ More filters", VIOLET, "#FFFFFF", tag="more-filters"), (824, 90, 128, 28),
          parent="filter-bar", z=2000)
    p.add("less", button("- Fewer filters", "#2E3B5E", "#FFFFFF", tag="less-filters"), (824, 90, 128, 28),
          parent="filter-bar", z=2100, hidden=True)
    p.add("apply", button("Apply filters", "#FFFFFF", VIOLET, tag="apply-filters", line=VIOLET), (824, 124, 128, 28),
          parent="filter-bar", z=2200)
    p.add("date-label", textbox("Date", 11, INK, tag="slicer-date-label"), (976, 74, 280, 38), parent="filter-bar", z=2300)
    p.add("date", slicer("Sample", "Date", "Date", mode="Between", tag="slicer-date", header_show=False),
          (976, 112, 280, 42), parent="filter-bar", z=2400)
    p.add("note", textbox("Data are refreshed every morning.", 9, MUTED, tag="note"), (24, 156, 520, 34),
          parent="filter-bar", z=2500)
    p.add("last", textbox("Last update: 01/01/2026", 9, MUTED, tag="last-update", align="right"), (976, 156, 280, 34),
          parent="filter-bar", z=2600)
    # extra filters panel (hidden until "More filters")
    p.add("panel", box=(0, 192, 1280, 88), group="More filters [more-filters-panel]", z=6000, hidden=True)
    p.add("panel-bg", shape("#F8F9FC", line="#E5E7EB"), (0, 192, 1280, 88), parent="panel", z=0)
    p.add("panel-slicer", slicer("Sample", "Category", "Extra filter", tag="slicer"), (24, 208, 180, 56),
          parent="panel", z=100)
    # KPI row
    w = (1232 - 2 * 24) / 3
    for i in range(3):
        p.add(f"kpi-bg-{i}", shape("#FFFFFF", 12, tag="kpi-bg"), (24 + i * (w + 24), 212, w, 112), z=2000 + i)
    p.add("kpi-card", card_visual("Sample", ["Total"], "KPI title", tag="kpi-card"), (40, 224, w - 32, 88), z=5000)
    # containers with sample chart and table
    p.add("ct-1", shape("#FFFFFF", 12, tag="container"), (24, 348, 604, 400), z=1000)
    p.add("ct-2", shape("#FFFFFF", 12, tag="container"), (652, 348, 604, 400), z=1001)
    axis = {"fontSize": D(10), "labelColor": C(MUTED), "showAxisTitle": B(False), "gridlineShow": B(False)}
    p.add("chart", chart("clusteredColumnChart", col("Sample", "Category"), [meas("Sample", "Total")], "Chart title",
                         tag="chart", fill=C(VIOLET),
                         style={"categoryAxis": [{"properties": dict(axis)}],
                                "valueAxis": [{"properties": dict(axis, show=B(False))}],
                                "labels": [{"properties": {"show": B(True), "fontSize": D(9), "color": C(INK)}}],
                                "legend": [{"properties": {"fontSize": D(10), "labelColor": C(MUTED),
                                                           "position": S("Top")}}]},
                         extra_vco={"background": [{"properties": {"show": B(False)}}],
                                    "border": [{"properties": {"show": B(False)}}],
                                    "padding": [{"properties": {"top": D(0), "bottom": D(0), "left": D(0), "right": D(0)}}]}),
          (48, 372, 556, 352), z=3000)
    p.add("table", table([col("Sample", "Category"), meas("Sample", "Total")], "Table title", tag="table",
                         style={"columnHeaders": [{"properties": {"fontColor": C("#FFFFFF"), "backColor": C(NAVY),
                                                                   "fontSize": D(10), "bold": B(True)}}],
                                "values": [{"properties": {"fontColor": C(INK), "fontSize": D(10),
                                                           "backColorSecondary": C("#F8F9FC")}}],
                                "grid": [{"properties": {"gridHorizontal": B(True), "gridHorizontalColor": C("#E5E7EB")}}],
                                "total": [{"properties": {"fontColor": C(NAVY), "bold": B(True)}}]},
                         extra_vco={"background": [{"properties": {"show": B(False)}}],
                                    "border": [{"properties": {"show": B(False)}}]}),
          (676, 372, 556, 320), z=3001)
    p.add("table-note", textbox("Tip: hover a row to see more details.", 9, MUTED, tag="table-note"),
          (676, 704, 556, 34), z=3002)
    p.add("sample-note", textbox("Sample text that is not copied", 9, MUTED, tag="drop"), (24, 752, 400, 20), z=3003)

    rng = random.Random(7)
    rows = [(c, f"2025-{m:02d}-15", round(rng.uniform(10, 90), 2)) for c in "ABCD" for m in (1, 6, 12)]
    sample = tmdl_table("Sample", [("Category", "string", None), ("Date", "dateTime", "Short Date"),
                                   ("Value", "double", "#,0.00")], rows, [("Total", "SUM(Sample[Value])", "#,0")])
    write_project(EX / "template-aurora", "Aurora", [p], AURORA_THEME, "Aurora.json", {"Sample": sample},
                  images={"aurora-logo.png": png(64, 64, aurora_logo)})


# ---------------------------------------------------------------- Boreal template
# A second, deliberately different template: light header with an accent line, pill tabs, 3 slicer
# slots, other margins and gaps, and a 1366 px wide page. It checks that nothing in the engine
# depends on Aurora's geometry.
PINE, AMBER, MIST, PAPER, SLATE, STONE, LINE = "#1B7F6B", "#E0A526", "#F3F6F4", "#FFFFFF", "#20323A", "#66736F", "#DDE3DC"
BOREAL_THEME = {
    "name": "Boreal",
    "dataColors": [PINE, AMBER, "#3E6FB0", "#C8553D", "#6B9E3A", "#8E6BB8", SLATE, "#9AA5A0"],
    "background": PAPER, "foreground": SLATE, "tableAccent": PINE,
    "textClasses": {"label": {"fontFace": "Segoe UI", "color": SLATE}, "title": {"fontFace": "Segoe UI Semibold", "color": SLATE}},
}


def boreal_logo(x, y):
    """Two green peaks on a transparent background."""
    def peak(cx, h):
        return y >= 56 - h + abs(x - cx) * 1.1 and y <= 56
    if peak(24, 40) or peak(42, 30):
        shade = 0.85 if peak(42, 30) and not peak(24, 40) else 1.0
        return (int(27 * shade), int(127 * shade), int(107 * shade), 255)
    return (0, 0, 0, 0)


def make_template_boreal():
    W = 1366
    p = Page("boreal-main", "Template", width=W, background=MIST, height=780)
    # header: white, accent line at the bottom
    p.add("header", box=(0, 0, W, 64), group="Header [header]", z=8000)
    p.add("header-bg", shape(PAPER), (0, 0, W, 64), parent="header", z=0)
    p.add("header-line", shape(PINE), (0, 61, W, 3), parent="header", z=10)
    p.add("logo", image("boreal-logo.png"), (32, 12, 40, 40), parent="header", z=100)
    p.add("title", textbox("Report title", 16, SLATE, True, tag="title"), (84, 7, 460, 50), parent="header", z=200)
    p.add("tab-active", button("Page 1", PINE, "#FFFFFF", tag="tab-active", radius=16), (930, 16, 120, 32),
          parent="header", z=300)
    p.add("tab", button("Page 2", PAPER, SLATE, tag="tab", radius=16, line=LINE), (1062, 16, 120, 32),
          parent="header", z=400)
    p.add("tab-3", button("Page 3", PAPER, SLATE, tag="tab", radius=16, line=LINE), (1194, 16, 120, 32),
          parent="header", z=500)
    # filter bar: three slicer slots, buttons in the middle, date on the right
    p.add("filter-bar", box=(0, 64, W, 112), group="Filters [filter-bar]", z=7000)
    p.add("fb-bg", shape(MIST), (0, 64, W, 112), parent="filter-bar", z=0)
    for i in range(3):
        p.add(f"slicer-{i}", slicer("Sample", "Category", f"Filter {i + 1}", tag="slicer", fg=SLATE),
              (32 + i * 246, 78, 230, 56), parent="filter-bar", z=1000 + i)
    p.add("more", button("+ More filters", PAPER, PINE, tag="more-filters", line=PINE), (800, 80, 132, 28),
          parent="filter-bar", z=2000)
    p.add("less", button("- Fewer filters", PINE, "#FFFFFF", tag="less-filters"), (800, 80, 132, 28),
          parent="filter-bar", z=2100, hidden=True)
    p.add("apply", button("Apply filters", AMBER, SLATE, tag="apply-filters"), (800, 114, 132, 28),
          parent="filter-bar", z=2200)
    p.add("date-label", textbox("Period", 11, SLATE, tag="slicer-date-label"), (1074, 66, 260, 38),
          parent="filter-bar", z=2300)
    p.add("date", slicer("Sample", "Date", "Date", mode="Between", tag="slicer-date", header_show=False, fg=SLATE),
          (1074, 102, 260, 40), parent="filter-bar", z=2400)
    p.add("note", textbox("Figures refreshed nightly.", 9, STONE, tag="note"), (32, 142, 520, 34),
          parent="filter-bar", z=2500)
    p.add("last", textbox("Updated 01/01/2026", 9, STONE, tag="last-update", align="right"), (1074, 142, 260, 34),
          parent="filter-bar", z=2600)
    # extra filters panel
    p.add("panel", box=(0, 176, W, 88), group="More filters [more-filters-panel]", z=6000, hidden=True)
    p.add("panel-bg", shape(PAPER, line=LINE), (0, 176, W, 88), parent="panel", z=0)
    p.add("panel-slicer", slicer("Sample", "Category", "Extra filter", tag="slicer", fg=SLATE), (32, 192, 200, 56),
          parent="panel", z=100)
    # KPI row: margin 32, gap 16
    w = (W - 64 - 2 * 16) / 3
    for i in range(3):
        p.add(f"kpi-bg-{i}", shape(PAPER, 6, tag="kpi-bg", line=LINE), (32 + i * (w + 16), 196, w, 104), z=2000 + i)
    p.add("kpi-card", card_visual("Sample", ["Total"], "KPI title", tag="kpi-card", fg=PINE), (48, 204, w - 32, 88), z=5000)
    # containers with a sample chart and table
    cw = (W - 64 - 16) / 2
    p.add("ct-1", shape(PAPER, 6, tag="container", line=LINE), (32, 316, cw, 400), z=1000)
    p.add("ct-2", shape(PAPER, 6, tag="container", line=LINE), (48 + cw, 316, cw, 400), z=1001)
    axis = {"fontSize": D(10), "labelColor": C(STONE), "showAxisTitle": B(False), "gridlineShow": B(False)}
    p.add("chart", chart("clusteredColumnChart", col("Sample", "Category"), [meas("Sample", "Total")], "Chart title",
                         tag="chart", fill=C(PINE),
                         style={"categoryAxis": [{"properties": dict(axis)}],
                                "valueAxis": [{"properties": dict(axis, show=B(False))}],
                                "labels": [{"properties": {"show": B(True), "fontSize": D(9), "color": C(SLATE)}}],
                                "legend": [{"properties": {"fontSize": D(10), "labelColor": C(STONE),
                                                           "position": S("TopLeft")}}]},
                         extra_vco={"background": [{"properties": {"show": B(False)}}],
                                    "border": [{"properties": {"show": B(False)}}],
                                    "padding": [{"properties": {"top": D(0), "bottom": D(0), "left": D(0), "right": D(0)}}]}),
          (52, 336, cw - 40, 360), z=3000)
    p.add("table", table([col("Sample", "Category"), meas("Sample", "Total")], "Table title", tag="table",
                         style={"columnHeaders": [{"properties": {"fontColor": C("#FFFFFF"), "backColor": C(PINE),
                                                                   "fontSize": D(10), "bold": B(True)}}],
                                "values": [{"properties": {"fontColor": C(SLATE), "fontSize": D(10),
                                                           "backColorSecondary": C(MIST)}}],
                                "grid": [{"properties": {"gridHorizontal": B(True), "gridHorizontalColor": C(LINE)}}],
                                "total": [{"properties": {"fontColor": C(PINE), "bold": B(True)}}]},
                         extra_vco={"background": [{"properties": {"show": B(False)}}],
                                    "border": [{"properties": {"show": B(False)}}]}),
          (68 + cw, 336, cw - 40, 320), z=3001)
    p.add("table-note", textbox("Hover a row for details.", 9, STONE, tag="table-note"), (68 + cw, 672, cw - 40, 34),
          z=3002)
    p.add("sample-note", textbox("Sample text that is not copied", 9, STONE, tag="drop"), (32, 740, 400, 20), z=3003)

    rng = random.Random(11)
    rows = [(c, f"2025-{m:02d}-15", round(rng.uniform(10, 90), 2)) for c in "ABCD" for m in (1, 6, 12)]
    sample = tmdl_table("Sample", [("Category", "string", None), ("Date", "dateTime", "Short Date"),
                                   ("Value", "double", "#,0.00")], rows, [("Total", "SUM(Sample[Value])", "#,0")])
    write_project(EX / "template-boreal", "Boreal", [p], BOREAL_THEME, "Boreal.json", {"Sample": sample},
                  images={"boreal-logo.png": png(64, 64, boreal_logo)})


# ---------------------------------------------------------------- old sales report
CLASSIC_THEME = {"name": "Classic", "dataColors": ["#118DFF", "#12239E", "#E66C37", "#6B007B", "#E044A7", "#744EC2",
                                                    "#D9B300", "#D64550"], "background": "#FFFFFF", "foreground": "#252423"}
REGIONS = ["North", "South", "East", "West"]
CHANNELS = ["Online", "Store", "Partner"]
PRODUCTS = {"Bikes": ["Road bike", "City bike", "Kids bike"], "Accessories": ["Helmet", "Lock", "Bottle"],
            "Clothing": ["Jersey", "Gloves", "Jacket"]}
SEGMENTS = ["Consumer", "Business"]
CUSTOMERS = ["Blue Owl Cafe", "Pine & Co", "Harbor Labs", "Maple Studio", "Nimbus Ltd", "Orchid House",
             "Quartz Works", "River Books"]
SEGMENT_OF = {c: SEGMENTS[i % len(SEGMENTS)] for i, c in enumerate(CUSTOMERS)}  # one segment per customer


def sales_rows():
    rng = random.Random(42)
    rows = []
    for i in range(96):
        cat = rng.choice(list(PRODUCTS))
        prod = rng.choice(PRODUCTS[cat])
        month = 1 + i % 12
        year = 2024 if i < 48 else 2025
        qty = rng.randint(1, 6)
        price = {"Bikes": 640, "Accessories": 35, "Clothing": 70}[cat] * rng.uniform(0.8, 1.2)
        day, region, channel, customer = rng.randint(1, 28), rng.choice(REGIONS), rng.choice(CHANNELS), rng.choice(CUSTOMERS)
        rows.append((f"{year}-{month:02d}-{day:02d}", year, f"{year}-{month:02d}", region, channel, cat, prod,
                     SEGMENT_OF[customer], customer, qty, round(qty * price, 2)))
    return rows


def make_report():
    T = "Sales"
    # page 1: Overview
    o = Page("sales-overview", "Overview")
    o.add("banner", shape("#DDE6F0"), (0, 0, 1280, 56), z=0)
    o.add("title", textbox("Sales Overview", 20, "#12239E", True), (16, 8, 500, 40), z=100)
    for i, (c, h) in enumerate([("Region", "Region"), ("Channel", "Channel"), ("Category", "Category"),
                                ("Segment", "Segment"), ("Product", "Product"), ("Customer", "Customer")]):
        o.add(f"slicer-{c}", slicer(T, c, h, fg="#252423", sync="region" if c == "Region" else None),
              (16 + i * 170, 64, 160, 56), z=200 + i)
    o.add("slicer-date", slicer(T, "OrderDate", "Order date", mode="Between", fg="#252423"), (1040, 64, 224, 56), z=300)
    o.add("cards", card_visual(T, ["Total Sales", "Orders", "Avg Ticket"], fg="#12239E"), (16, 132, 900, 100), z=400)
    o.add("units", classic_card(T, "Units", "Units sold"), (932, 132, 332, 100), z=410)
    o.add("by-month", chart("clusteredColumnChart", col(T, "Month"), [meas(T, "Total Sales")], "Sales by month",
                            fill=TC(2), style={"categoryAxis": [{"properties": {"fontSize": D(9)}}]}),
          (16, 244, 620, 220), z=500)
    o.add("by-channel", chart("pieChart", col(T, "Channel"), [meas(T, "Total Sales")], "Sales by channel"),
          (648, 244, 300, 220), z=510)
    o.add("discount", chart("lineChart", col(T, "Month"), [meas(T, "Discount Rate")], "Discount rate"),
          (960, 244, 304, 220), z=520)
    o.add("top-products", table([col(T, "Product"), col(T, "Category"), meas(T, "Total Sales"), meas(T, "Orders")],
                                "Top products", widths=[220, 160, 120, 90]), (16, 476, 1248, 230), z=600)
    o.interactions = [{"source": name(o.key, "by-channel"), "target": name(o.key, "top-products"), "type": "NoFilter"}]
    # page 2: Products
    pr = Page("sales-products", "Products")
    pr.add("banner", shape("#DDE6F0"), (0, 0, 1280, 56), z=0)
    pr.add("title", textbox("Products", 20, "#12239E", True), (16, 8, 500, 40), z=100)
    pr.add("slicer-Region", slicer(T, "Region", "Region", fg="#252423", sync="region"), (16, 64, 200, 56), z=200)
    pr.add("slicer-Category", slicer(T, "Category", "Category", fg="#252423"), (228, 64, 200, 56), z=210)
    pr.add("total", classic_card(T, "Total Sales", "Total sales"), (16, 132, 300, 100), z=300)
    pr.add("units", classic_card(T, "Units", "Units"), (328, 132, 300, 100), z=310)
    pr.add("matrix", matrix([col(T, "Category"), col(T, "Product")], [col(T, "Year")], [meas(T, "Total Sales")],
                            "Sales by category and year"), (16, 244, 620, 460), z=400)
    pr.add("by-product", chart("barChart", col(T, "Product"), [meas(T, "Total Sales")], "Sales by product",
                               fill=TC(4)), (648, 244, 616, 460), z=410)
    # page 3: Customers (hidden detail page reached from the tabs in the new layout)
    cu = Page("sales-customers", "Customers")
    cu.add("title", textbox("Customers", 20, "#12239E", True), (16, 8, 500, 40), z=100)
    cu.add("slicer-Segment", slicer(T, "Segment", "Segment", fg="#252423"), (16, 64, 200, 56), z=200)
    cu.add("slicer-Region", slicer(T, "Region", "Region", fg="#252423", sync="region"), (228, 64, 200, 56), z=210)
    cu.add("customers", table([col(T, "Customer"), col(T, "Segment"), meas(T, "Orders"), meas(T, "Total Sales"),
                               meas(T, "Avg Ticket")], "Customer list", widths=[260, 140, 100, 140, 120]),
           (16, 132, 820, 570), z=300)
    cu.add("by-segment", chart("donutChart", col(T, "Segment"), [meas(T, "Total Sales")], "Sales by segment"),
           (848, 132, 416, 570), z=310)

    bookmarks = [{"$schema": S_BOOKMARK, "displayName": "Old view (page removed)", "name": name("bm", "orphan"),
                  "explorationState": {"version": "1.3", "activeSection": name("page", "removed-page"),
                                       "sections": {name("page", "removed-page"): {"visualContainers": {}}}},
                  "options": {"suppressData": True}}]
    cols = [("OrderDate", "dateTime", "Short Date"), ("Year", "int64", "0"), ("Month", "string", None),
            ("Region", "string", None), ("Channel", "string", None), ("Category", "string", None),
            ("Product", "string", None), ("Segment", "string", None), ("Customer", "string", None),
            ("Quantity", "int64", "0"), ("Amount", "double", "#,0.00")]
    measures = [("Total Sales", "SUM(Sales[Amount])", "#,0"), ("Orders", "COUNTROWS(Sales)", "#,0"),
                ("Avg Ticket", "DIVIDE([Total Sales], [Orders])", "#,0.00"), ("Units", "SUM(Sales[Quantity])", "#,0")]
    write_project(EX / "report-sales", T, [o, pr, cu], CLASSIC_THEME, "Classic.json",
                  {"Sales": tmdl_table("Sales", cols, sales_rows(), measures)}, bookmarks=bookmarks)


if __name__ == "__main__":
    make_template()
    make_template_boreal()
    make_report()
    print("examples written to", EX)
