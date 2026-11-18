"""The hand-made example (examples/report-hub) holds every structure that once broke the layout
draft or the migration on a real report. The draft and the migration of it must stay right."""

import pytest

from conftest import EXAMPLES, TEMPLATE
from pbi_retrofit.cli import _migrate
from pbi_retrofit.core.expr import literal_value
from pbi_retrofit.core.project import Project
from pbi_retrofit.inventory import draft_layout
from pbi_retrofit.transforms.layout_migration import load_layout
from pbi_retrofit.validate import validate

HUB = EXAMPLES / "report-hub"
DETAILS = "31415926535897932384"            # a page name made only of digits


@pytest.fixture(scope="module")
def draft():
    return draft_layout(Project.open(HUB))


def page_block(draft: str, display: str) -> str:
    return draft.split(f"# {display}\n")[1].split("  - source:")[0]


@pytest.fixture(scope="module")
def migrated(tmp_path_factory, draft):
    path = tmp_path_factory.mktemp("hub") / "layout.yaml"
    path.write_text(draft, encoding="utf-8")
    out = tmp_path_factory.mktemp("hub-out") / "out"
    rep_dir, results = _migrate(TEMPLATE, HUB, str(path), out, "en")
    return rep_dir, results, load_layout(path)


def test_draft_quotes_digit_names_and_skips_tooltips(draft):
    assert f'- source: "{DETAILS}"' in draft
    assert "# tooltip page 'Tip' is not listed" in draft and "# Tip\n" not in draft


def test_draft_overview(draft):
    o = page_block(draft, "Overview")
    assert "main: [slicer-site, slicer-team]" in o                       # the hidden panel goes to "more"
    assert "more: [slicer-status, slicer-priority, slicer-region]" in o
    assert "kpis: [card-work-orders, card-open-orders, card-closed]" in o   # the tall card is not a KPI
    assert ("{ visual: card-workload, width: 1/4" in o and "{ visual: chart-closed, width: 1/4" in o
            and "{ visual: chart-orders-by-status, width: 1/2" in o)      # three in a row, widths of the original
    assert "{ visual: chart-hours-by-owner, width: 1, height: 380 }" in o   # keeps its taller height
    drop = o.split("drop:")[1]
    assert "old page navigation" in drop
    assert "chart-trend-old-hidden-behind" in drop                        # covered by the gauge, 1 px off
    assert "button-apply" in drop


def test_draft_keeps_hand_made_pages(draft):
    d, g = page_block(draft, "Details"), page_block(draft, "Grid")
    assert "body: keep" in d and "stacked" in d
    assert "button-" not in d.split("drop:")[1]                          # buttons switching the tables stay
    assert "body: keep" in g and "many cards" in g
    assert "text-open-orders" not in g.split("drop:")[1]                 # the grid title is not the old header


def test_hub_migrates(migrated):
    rep_dir, results, _ = migrated
    assert validate(rep_dir, original=HUB).new == []
    p = Project.open(rep_dir)
    assert [pg.display_name for pg in p.pages] == ["Overview", "Details", "Grid", "Tip"]
    overview = p.page("Overview")
    texts = [literal_value(r.get("value")) or r.get("value") for v in overview.visuals.values()
             if v.get("visual", {}).get("visualType") == "textbox"
             for e in v["visual"]["objects"].get("general", []) for para in e["properties"].get("paragraphs", [])
             for r in para.get("textRuns", [])]
    assert "Work date" in texts                                           # date label from the text box above
    for icon in ("hub-icon-orders.png", "hub-icon-open.png", "hub-icon-closed.png"):
        assert (rep_dir / "StaticResources" / "RegisteredResources" / icon).is_file()


def test_hub_details_still_switch_tables(migrated):
    rep_dir, _, _ = migrated
    p = Project.open(rep_dir)
    details = p.page("Details")
    tables = [v for v in details.visuals.values() if v.get("visual", {}).get("visualType") == "tableEx"]
    assert len(tables) == 3 and sum(1 for v in tables if v.get("isHidden")) == 2
    links = [literal_value(v["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]["bookmark"])
             for v in details.visuals.values()
             if "Bookmark" in str(v.get("visual", {}).get("visualContainerObjects", {}).get("visualLink", ""))]
    assert len(links) == 3 and all(b in p.bookmarks for b in links)
