"""Golden migration of the fictitious examples and the preservation rules."""

import pytest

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
