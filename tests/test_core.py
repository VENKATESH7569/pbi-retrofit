"""Readers, aliases, contracts and messages."""
import json

from conftest import EXAMPLES, REPORT, ROOT, TEMPLATE
from pbi_retrofit.cli import main
from pbi_retrofit.contracts import check
from pbi_retrofit.core.aliases import page_aliases, resolver
from pbi_retrofit.core.fit import card_shows_title_and_label, textbox_too_short
from pbi_retrofit.core.project import Project
from pbi_retrofit.core.tmdl import name_clashes, read_model
from pbi_retrofit.template import ROLES, inspect
from pbi_retrofit.transforms.base import registry
from pbi_retrofit.transforms.layout_migration import load_layout


def test_tmdl_reader():
    m = read_model(Project.open(REPORT).model_dir)
    assert {"Total Sales", "Orders", "Avg Ticket", "Units"} <= m["Sales"]["measure"]
    assert m["Sales"]["types"]["OrderDate"] == "dateTime"


def test_model_name_clashes(report_copy):
    # Desktop refuses to open a model where a measure is named like a column of its table, or two measures
    # share a name. The examples must open, and validate must say why a model does not.
    for pbip in sorted(EXAMPLES.glob("*/*.pbip")):
        model_dir = Project.open(pbip.parent).model_dir
        if model_dir:
            assert name_clashes(read_model(model_dir)) == [], pbip
    tmdl = next((Project.open(report_copy).model_dir / "definition" / "tables").glob("*.tmdl"))
    text = tmdl.read_text(encoding="utf-8")
    column = next(line.split()[1] for line in text.splitlines() if line.startswith("\tcolumn "))
    tmdl.write_text(text + f"\n\tmeasure {column} = 1\n", encoding="utf-8")
    from pbi_retrofit.validate import references
    found = [p for p in references(Project.open(report_copy)) if p.kind == "model"]
    assert len(found) == 1 and column in found[0].detail


def test_example_dax_quotes_table_names():
    # DAX reads some bare table names as keywords (Power BI Desktop: "the syntax for 'Work' is incorrect"),
    # which breaks every measure of the table. The examples always quote them.
    import re
    for tmdl in sorted(EXAMPLES.glob("*/*.SemanticModel/definition/tables/*.tmdl")):
        tables = read_model(tmdl.parent.parent.parent)
        for line in tmdl.read_text(encoding="utf-8").splitlines():
            if line.startswith("\tmeasure "):
                dax = line.split("=", 1)[1]
                for t in tables:
                    assert not re.search(rf"(?<!['\w]){re.escape(t)}(?=[\[)])", dax), (tmdl, line)


def test_language_follows_the_system(monkeypatch):
    from pbi_retrofit import i18n
    for var in ("PBI_RETROFIT_LANG", "LANG"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(i18n.locale, "getlocale", lambda: ("Portuguese_Brazil", "1252"))   # Windows
    assert i18n.detect() == "pt" and i18n.detect("en") == "en"
    monkeypatch.setattr(i18n.locale, "getlocale", lambda: ("English_United States", "1252"))
    assert i18n.detect() == "en"
    monkeypatch.setattr(i18n.locale, "getlocale", lambda: (None, None))
    assert i18n.detect() == "en"
    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    assert i18n.detect() == "pt"


def test_module_entry_point():
    import subprocess
    import sys
    out = subprocess.run([sys.executable, "-m", "pbi_retrofit", "--version"], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.startswith("pbi-retrofit ")


def test_aliases():
    page = Project.open(REPORT).page("Overview")
    readable, neutral = page_aliases(page)
    assert "table-top-products" in readable and "slicer-1" in neutral
    r = resolver(page)
    assert r("table-top-products") == readable["table-top-products"]
    assert r(readable["table-top-products"]) == readable["table-top-products"]


def test_template_has_every_tag():
    t = inspect(Project.open(TEMPLATE))
    assert set(t.items) == set(ROLES)
    m = t.manifest()
    assert m["missing"] == [] and check(m, "template.manifest") == []


def test_example_template_fits():
    """The shipped template must not have text boxes that scroll or KPI cards with a doubled title."""
    t = inspect(Project.open(TEMPLATE))
    assert not [w for w in t.warnings if w.startswith(("text box", "KPI card"))]


def test_fit_checks():
    def tb(size, height, words="Data are refreshed every morning.", width=520):
        run = {"value": words, "textStyle": {"fontSize": size}}
        return {"position": {"width": width, "height": height},
                "visual": {"visualType": "textbox",
                           "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [run]}]}}]}}}

    assert textbox_too_short(tb("9pt", 20)) and not textbox_too_short(tb("9pt", 34))
    assert textbox_too_short(tb("18pt", 36))
    assert textbox_too_short(tb("9pt", 34, "word " * 60))  # wraps to several lines

    def card(label_off):
        objs = {"label": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}]} if label_off else {}
        title = [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}}}]
        return {"visual": {"visualType": "cardVisual", "objects": objs, "visualContainerObjects": {"title": title}}}

    assert card_shows_title_and_label(card(False)) and not card_shows_title_and_label(card(True))


def test_contracts():
    assert check(load_layout(ROOT / "examples" / "sales-layout.yaml"), "layout") == []
    bad = {"pages": [{"source": "x", "rows": [[{"visual": "a", "width": 2}]]}]}
    assert check(bad, "layout")
    assert check({"report": "r"}, "recipe")


def test_registry():
    assert {"layout-migration", "freeze-theme-colors", "clean-orphan-bookmarks", "ascii-file-names"} <= set(registry())


def test_messages_have_both_languages():
    d = ROOT / "src" / "pbi_retrofit" / "i18n"
    en = json.loads((d / "en.json").read_text(encoding="utf-8"))
    pt = json.loads((d / "pt_BR.json").read_text(encoding="utf-8"))
    assert set(en) == set(pt)


def test_cli_smoke(tmp_path, capsys):
    assert main(["list-transforms"]) == 0
    assert main(["--lang", "pt", "inspect-template", str(TEMPLATE), "-o", str(tmp_path / "m.json")]) == 0
    out = tmp_path / "out"
    assert main(["--lang", "en", "migrate", "--template", str(TEMPLATE), "--report", str(REPORT),
                 "--layout", str(ROOT / "examples" / "sales-layout.yaml"), "--out", str(out)]) == 0
    assert (out / "RETROFIT-REPORT.md").is_file()
    assert main(["validate", str(out), "--original", str(REPORT)]) == 0
    assert main(["preview", str(out), "-o", str(tmp_path / "p.html")]) == 0
    assert "<html" in (tmp_path / "p.html").read_text(encoding="utf-8").lower()
    assert main(["--lang", "en", "transform", "clean-orphan-bookmarks", "--report", str(REPORT),
                 "--out", str(tmp_path / "t")]) == 0


def test_run_recipe(tmp_path):
    recipe = tmp_path / "recipe.yaml"
    recipe.write_text(f"template: {TEMPLATE}\nreport: {REPORT}\nout: {tmp_path / 'o'}\nsteps:\n"
                      f"  - clean-orphan-bookmarks\n  - layout-migration: {{ layout: {ROOT / 'examples' / 'sales-layout.yaml'} }}\n",
                      encoding="utf-8")
    assert main(["run", str(recipe)]) == 0


def test_dry_run_writes_nothing(tmp_path):
    out = tmp_path / "o"
    assert main(["--lang", "en", "migrate", "--template", str(TEMPLATE), "--report", str(REPORT),
                 "--layout", str(ROOT / "examples" / "sales-layout.yaml"), "--out", str(out), "--dry-run"]) == 0
    assert not out.exists()


def test_layout_page_names_made_of_digits(tmp_path):
    """Power BI page names can be all digits; YAML would read them as numbers."""
    f = tmp_path / "layout.yaml"
    f.write_text('pages:\n  - source: 90817263544536271809\nreport:\n  groups: [{label: A, pages: [90817263544536271809]}]\n',
                 encoding="utf-8")
    lay = load_layout(f)
    assert lay["pages"][0]["source"] == "90817263544536271809"
    assert lay["report"]["groups"][0]["pages"] == ["90817263544536271809"]


def test_draft_quotes_pages_and_skips_tooltips(report_copy):
    from pbi_retrofit.inventory import draft_layout
    page_json = next(p for p in (report_copy / "Sales.Report" / "definition" / "pages").rglob("page.json")
                     if json.loads(p.read_text(encoding="utf-8"))["displayName"] == "Customers")
    meta = json.loads(page_json.read_text(encoding="utf-8"))
    page_json.write_text(json.dumps({**meta, "type": "Tooltip"}), encoding="utf-8")
    text = draft_layout(Project.open(report_copy))
    assert main(["inventory", str(report_copy), "-o", str(report_copy.parent / "inv.json")]) == 0
    assert '  - source: "' in text
    assert "# tooltip page 'Customers' is not listed" in text and "# Customers" not in text


def test_draft_row_widths_follow_the_original():
    from pbi_retrofit.inventory import _row_widths
    row = [{"position": {"width": w}} for w in (286, 330, 622)]
    assert _row_widths(row) == ["1/4", "1/4", "1/2"]
    assert _row_widths(row[:1]) == ["1"]
    assert _row_widths([{"position": {"width": 500}}, {"position": {"width": 500}}]) == ["1/2", "1/2"]
