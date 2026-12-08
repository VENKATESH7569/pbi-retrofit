"""Golden migration of the fictitious examples and the preservation rules."""

import json

import pytest

from pathlib import Path

from conftest import LAYOUT, REPORT, SCHEMAS, TEMPLATE
from pbi_retrofit.cli import _migrate
from pbi_retrofit.core.project import Project
from pbi_retrofit.validate import validate

DATA_TYPES = {"slicer", "cardVisual", "card", "clusteredColumnChart", "pieChart", "donutChart", "tableEx",
              "pivotTable", "barChart", "lineChart"}


def visuals(project):
    return {v["name"]: (p, v) for p in project.pages for v in p.visuals.values()}


def test_no_new_problems(migrated):
    out, rep_dir, _ = migrated
    v = validate(rep_dir, original=REPORT, schema_root=SCHEMAS)
    assert v.new == []
    if SCHEMAS:
        assert v.schema_errors == []


def test_golden_layout(migrated):
    _, rep_dir, _ = migrated
    p = Project.open(rep_dir)
    assert [pg.display_name for pg in p.pages] == ["Overview", "Products", "Customers"]
    assert [pg.meta["height"] for pg in p.pages] == [1196, 822, 736]
    assert all(pg.meta["width"] == 1280 for pg in p.pages)
    assert p.report["themeCollection"]["customTheme"]["name"] == "Aurora.json"
    assert (rep_dir / "StaticResources" / "RegisteredResources" / "aurora-logo.png").is_file()
    assert not (rep_dir / "StaticResources" / "RegisteredResources" / "Classic.json").exists()


def test_queries_and_names_are_kept(migrated):
    _, rep_dir, _ = migrated
    before, after = visuals(Project.open(REPORT)), visuals(Project.open(rep_dir))
    kept = 0
    for name, (_, v) in before.items():
        if name not in after or "visual" not in v:
            continue
        old, new = v["visual"], after[name][1]["visual"]
        if old["visualType"] in ("cardVisual", "card"):
            continue        # KPI cards are rebuilt from the template card (one measure each)
        assert new.get("query") == old.get("query"), name
        assert new.get("syncGroup") == old.get("syncGroup"), name
        kept += 1
    assert kept >= 15


def test_interactions_kept(migrated):
    _, rep_dir, _ = migrated
    overview = Project.open(rep_dir).page("Overview")
    assert len(overview.meta.get("visualInteractions", [])) == 1


def test_multi_card_split(migrated):
    _, rep_dir, results = migrated
    overview = Project.open(rep_dir).page("Overview")
    cards = [v for v in overview.visuals.values() if v.get("visual", {}).get("visualType") == "cardVisual"]
    assert len(cards) == 4      # Total Sales, Orders, Avg Ticket (split) + Units sold
    assert all(len(c["visual"]["query"]["queryState"]["Data"]["projections"]) == 1 for c in cards)


def test_pie_becomes_donut(migrated):
    _, rep_dir, results = migrated
    types = {v["visual"]["visualType"] for v in Project.open(rep_dir).page("Overview").visuals.values() if "visual" in v}
    assert "pieChart" not in types and "donutChart" in types
    assert any("donut" in d for r in results for d in r.decisions)


def test_template_sample_state_is_ignored(migrated):
    _, rep_dir, _ = migrated
    for pg in Project.open(rep_dir).pages:
        for v in pg.visuals.values():
            if v.get("visual", {}).get("visualType") != "slicer":
                continue
            o = v["visual"].get("objects", {})
            assert not any("filter" in e.get("properties", {}) for e in o.get("general", [])), v["name"]
            assert not any("startDate" in e.get("properties", {}) for e in o.get("data", [])), v["name"]


def test_theme_colors_frozen(migrated):
    _, rep_dir, _ = migrated
    text = "".join(f.read_text(encoding="utf-8") for f in (rep_dir / "definition" / "pages").rglob("visual.json"))
    src = "".join(f.read_text(encoding="utf-8") for f in (REPORT / "Sales.Report" / "definition" / "pages").rglob("visual.json"))
    assert '"ColorId": 2' in src and '"ColorId": 2' not in text


def test_bookmarks(migrated):
    _, rep_dir, _ = migrated
    p = Project.open(rep_dir)
    names = {b["displayName"] for b in p.bookmarks.values()}
    assert "Old view (page removed)" not in names
    assert names == {"More filters - Overview", "Less filters - Overview"}
    for b in p.bookmarks.values():
        assert b["options"]["applyOnlyToTargetVisuals"] is True and b["options"]["suppressData"] is True


def test_dropped_visuals_reported(migrated):
    _, _, results = migrated
    warnings = [w for r in results for w in r.warnings]
    assert not any("is not in the layout and was removed" in w for w in warnings)


def test_deterministic(tmp_path, migrated):
    out, rep_dir, _ = migrated
    out2 = tmp_path / "again"
    rep2, _ = _migrate(TEMPLATE, REPORT, str(LAYOUT), out2, "en")
    files = sorted(f.relative_to(out) for f in out.rglob("*") if f.is_file())
    assert files == sorted(f.relative_to(out2) for f in out2.rglob("*") if f.is_file())
    for f in files:
        assert (out / f).read_bytes() == (out2 / f).read_bytes(), f


def test_output_must_differ_from_original(report_copy):
    with pytest.raises(Exception, match="different from the original"):
        _migrate(TEMPLATE, report_copy, str(LAYOUT), report_copy, "en")


def test_unknown_visual_in_layout(tmp_path):
    layout = {"pages": [{"source": "Overview", "rows": [["chart-does-not-exist"]]}]}
    with pytest.raises(KeyError, match="chart-does-not-exist"):
        _migrate(TEMPLATE, REPORT, layout, tmp_path / "o", "en",
                 steps=[("layout-migration", {"layout": layout})])


def _edit(path, fn):
    data = json.loads(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def test_report_content_survives_the_template(report_copy, tmp_path):
    """Lessons from a real report: number formats, hidden titles, theme defaults and images are the report's."""
    rep = report_copy / "Sales.Report"
    pages = rep / "definition" / "pages"
    overview = pages / "b0a3f9acf3bf6b156c14" / "visuals"
    # the old theme makes pies show "value (percent)"
    _edit(rep / "StaticResources" / "RegisteredResources" / "Classic.json", lambda t: t.setdefault("visualStyles", {}).update(
        {"pieChart": {"*": {"labels": [{"labelStyle": "Data value, percent of total"}]}}}))
    # a KPI with its own number format, a chart whose title is hidden, a chart using an image of the report
    _edit(overview / "2cd053d99f8a2201790a" / "visual.json", lambda v: v["visual"]["objects"]["value"].append(
        {"properties": {"labelDisplayUnits": _lit("1D")}, "selector": {"metadata": "Sales.Total Sales"}}))
    _edit(overview / "38de651b34e5603866a6" / "visual.json", lambda v: v["visual"]["visualContainerObjects"]["title"][0]
          ["properties"].update({"show": _lit("false")}))
    image = {"image": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1,
                                                         "ItemName": "icon.png"}}}}
    _edit(overview / "38de651b34e5603866a6" / "visual.json", lambda v: v["visual"]["objects"].update(
        {"plotArea": [{"properties": image}]}))
    (rep / "StaticResources" / "RegisteredResources" / "icon.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    _edit(rep / "definition" / "report.json", lambda r: next(p for p in r["resourcePackages"] if p["type"] == "RegisteredResources")
          ["items"].append({"name": "icon.png", "path": "icon.png", "type": "Image"}))

    out = tmp_path / "out"
    rep_dir, _ = _migrate(TEMPLATE, report_copy, str(LAYOUT), out, "en")
    got = visuals(Project.open(rep_dir))
    donut = got["d2702804cb15b5b6862e"][1]["visual"]
    assert donut["objects"]["labels"][0]["properties"]["labelStyle"] == _lit("'Data value, percent of total'")
    kpi = got["2cd053d99f8a2201790a"][1]["visual"]
    assert {"properties": {"labelDisplayUnits": _lit("1D")}, "selector": {"metadata": "Sales.Total Sales"}} in kpi["objects"]["value"]
    chart = got["38de651b34e5603866a6"][1]["visual"]
    assert chart["visualContainerObjects"]["title"][0]["properties"]["show"] == _lit("false")
    assert (rep_dir / "StaticResources" / "RegisteredResources" / "icon.png").is_file()
    assert validate(rep_dir, original=report_copy).new == []


def test_slicer_label_from_text_box_above(report_copy):
    from pbi_retrofit.transforms.layout_migration import LayoutMigration
    box = report_copy / "Sales.Report" / "definition" / "pages" / "b0a3f9acf3bf6b156c14" / "visuals" / "label0000000000000000"
    box.mkdir()
    (box / "visual.json").write_text(json.dumps({
        "name": "label0000000000000000", "position": {"x": 1040, "y": 30, "z": 1, "width": 224, "height": 30},
        "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": []}}]},
                   "visualContainerObjects": {"title": [{"properties": {"show": _lit("true"), "text": _lit("'Período'")}}]}}}),
        encoding="utf-8")
    page = Project.open(report_copy).page("Overview")
    assert LayoutMigration._text_above(page.visuals["01252ca77dcf03764a2d"], page) == "Período"


def test_base_theme_kept_when_template_has_none(report_copy, tmp_path):
    rep = report_copy / "Sales.Report"
    base = rep / "StaticResources" / "SharedResources" / "BaseThemes" / "BASE01.json"
    base.parent.mkdir(parents=True)
    base.write_text(json.dumps({"name": "BASE01", "visualStyles": {}}), encoding="utf-8")

    def add_base(r):
        r["themeCollection"] = {"baseTheme": {"name": "BASE01", "type": "SharedResources"}, **r["themeCollection"]}
        r["resourcePackages"].insert(0, {"name": "SharedResources", "type": "SharedResources",
                                         "items": [{"name": "BASE01", "path": "BaseThemes/BASE01.json", "type": "BaseTheme"}]})
    _edit(rep / "definition" / "report.json", add_base)
    rep_dir, _ = _migrate(TEMPLATE, report_copy, str(LAYOUT), tmp_path / "out", "en")
    p = Project.open(rep_dir)
    assert p.report["themeCollection"]["baseTheme"]["name"] == "BASE01"
    assert p.report["themeCollection"]["customTheme"]["name"] == "Aurora.json"
    assert (rep_dir / "StaticResources" / "SharedResources" / "BaseThemes" / "BASE01.json").is_file()
    assert validate(rep_dir, original=report_copy).new == []


def test_keep_body_preserves_a_composed_page(tmp_path):
    """A hand-made page keeps its body: names, hidden pop-ups and relative positions; only header,
    filter bar and theme change."""
    from pbi_retrofit.transforms.layout_migration import load_layout
    layout = load_layout(LAYOUT)
    page = next(pc for pc in layout["pages"] if pc["source"] == "Customers")
    page.pop("rows")
    page.update({"body": "keep", "drop": ["text-customers"]})
    rep_dir, results = _migrate(TEMPLATE, REPORT, layout, tmp_path / "out", "en",
                                steps=[("layout-migration", {"layout": layout})])
    before = Project.open(REPORT).page("Customers")
    after = Project.open(rep_dir).page("Customers")
    table, donut = "827c7b4820c2bb0b42ea", "ea32aa5381e170784694"         # keep their names
    assert {table, donut} <= set(after.visuals)
    s = after.visuals[table]["position"]["width"] / before.visuals[table]["position"]["width"]
    (tbx, tby), (dbx, dby) = before.absolute(before.visuals[table]), before.absolute(before.visuals[donut])
    (tax, tay), (dax, day) = after.absolute(after.visuals[table]), after.absolute(after.visuals[donut])
    assert abs((dax - tax) - (dbx - tbx) * s) < 1 and abs((day - tay) - (dby - tby) * s) < 1   # same composition
    assert all(after.absolute(v)[0] + v["position"]["width"] <= 1280.5 for v in after.visuals.values())
    assert any("body kept as designed" in c for r in results for c in r.changes)
    assert validate(rep_dir, original=REPORT).new == []


def test_draft_keeps_hand_made_pages(report_copy):
    """Many cards on a page mean a hand-made grid: the draft proposes body: keep instead of a KPI row."""
    from pbi_retrofit.inventory import draft_layout
    visuals = report_copy / "Sales.Report" / "definition" / "pages" / "00044cae1a2891e693c8" / "visuals"
    card = json.loads((REPORT / "Sales.Report" / "definition" / "pages" / "b0a3f9acf3bf6b156c14" / "visuals" /
                       "34d31b7f590684dd2e41" / "visual.json").read_text(encoding="utf-8"))
    for i in range(8):
        c = json.loads(json.dumps(card))
        c["name"] = f"gridcard{i:012d}"
        c["position"].update({"x": 300 + (i % 4) * 90, "y": 300 + (i // 4) * 60, "width": 80, "height": 54})
        (visuals / c["name"]).mkdir()
        (visuals / c["name"] / "visual.json").write_text(json.dumps(c), encoding="utf-8")
    text = draft_layout(Project.open(report_copy))
    customers = text.split("# Customers")[1]
    assert "body: keep" in customers.split("- source:")[0]


def test_boreal_template(tmp_path):
    """A second template with other geometry (3 slicer slots, 1366 px, other margins) works the same."""
    from pbi_retrofit.template import inspect
    boreal = TEMPLATE.parent / "template-boreal"
    t = inspect(Project.open(boreal))
    assert t.warnings == [] and t.width == 1366 and t.margin() == 32 and t.gap() == 16
    rep_dir, _ = _migrate(boreal, REPORT, str(LAYOUT), tmp_path / "out", "en")
    p = Project.open(rep_dir)
    assert all(pg.meta["width"] == 1366 for pg in p.pages)
    assert p.report["themeCollection"]["customTheme"]["name"] == "Boreal.json"
    assert validate(rep_dir, original=REPORT).new == []


def test_subtabs_fit_the_page(tmp_path):
    """Many pages in one navigation group: the sub-tab row shrinks instead of running off the page."""
    from pbi_retrofit.transforms.layout_migration import load_layout
    layout = load_layout(LAYOUT)
    pages = [pc["source"] for pc in layout["pages"]]
    layout["report"] = {**layout.get("report", {}), "navigation": "two-level", "subtabs": {"width": 600},
                        "groups": [{"label": "All", "pages": pages}]}
    rep_dir, results = _migrate(TEMPLATE, REPORT, layout, tmp_path / "out", "en",
                                steps=[("layout-migration", {"layout": layout})])
    for pg in Project.open(rep_dir).pages:
        assert all(pg.absolute(v)[0] + v["position"]["width"] <= pg.meta["width"] + 0.5 for v in pg.visuals.values())
    assert any("sub-tabs do not fit" in w for r in results for w in r.warnings)


@pytest.mark.skipif(not SCHEMAS, reason="needs a local copy of the official schemas (PBI_RETROFIT_SCHEMAS)")
def test_examples_and_migrations_match_official_schemas(tmp_path):
    """Power BI Desktop refuses files that do not match its schemas: check every example and the
    migration of each report with each template, not only the main migration."""
    from pbi_retrofit.validate import schemas
    examples = TEMPLATE.parent
    projects = [Project.open(examples / n) for n in ("template-aurora", "template-boreal", "report-sales", "report-hub")]
    checked = [(p.report_dir, schemas(p.report_dir, Path(SCHEMAS))) for p in projects]
    from pbi_retrofit.inventory import draft_layout
    hub_layout = tmp_path / "hub.yaml"
    hub_layout.write_text(draft_layout(projects[3]), encoding="utf-8")
    for tpl in ("template-aurora", "template-boreal"):
        for rep, lay in ((REPORT, LAYOUT), (examples / "report-hub", hub_layout)):
            rep_dir, _ = _migrate(examples / tpl, rep, str(lay), tmp_path / f"{tpl}-{rep.name}", "en")
            checked.append((rep_dir, schemas(rep_dir, Path(SCHEMAS))))
    errors = {str(d): e for d, (_, e) in checked if e}
    assert errors == {}


def test_apply_filters_button_applies(migrated):
    """The sample button of a template may have no action: the migrated one always applies the slicers."""
    _, rep_dir, _ = migrated
    for pg in Project.open(rep_dir).pages:
        applies = [v for v in pg.visuals.values() if "ApplyAllSlicers" in json.dumps(
            v.get("visual", {}).get("visualContainerObjects", {}).get("visualLink", []))]
        assert len(applies) == 1, pg.display_name
