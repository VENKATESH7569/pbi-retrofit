"""The privacy promises: no network code, the data cache is never copied, file names can be made ASCII."""
import ast
import json

from conftest import LAYOUT, ROOT, TEMPLATE
from pbi_retrofit.cli import _migrate, main

NETWORK = {"socket", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "telnetlib", "xmlrpc",
           "websocket", "websockets", "paramiko"}


def test_no_network_imports():
    for f in (ROOT / "src").rglob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mods = [node.module or ""]
            else:
                continue
            for m in mods:
                assert m.split(".")[0] not in NETWORK, f"{f}: imports {m}"


def test_cache_is_never_copied(report_copy, tmp_path):
    cache = report_copy / "Sales.SemanticModel" / ".pbi" / "cache.abf"
    cache.parent.mkdir(parents=True)
    cache.write_bytes(b"private data")
    out = tmp_path / "out"
    _migrate(TEMPLATE, report_copy, str(LAYOUT), out, "en")
    assert not list(out.rglob("cache.abf"))
    assert (out / "Sales.SemanticModel" / "definition" / "tables" / "Sales.tmdl").is_file()


def test_ascii_file_names(report_copy, tmp_path):
    # rename the project to a name with accents, as Power BI Desktop allows
    new = "Relatório Ações"
    (report_copy / "Sales.Report").rename(report_copy / f"{new}.Report")
    (report_copy / "Sales.SemanticModel").rename(report_copy / f"{new}.SemanticModel")
    pbip = report_copy / "Sales.pbip"
    data = json.loads(pbip.read_text(encoding="utf-8"))
    data["artifacts"][0]["report"]["path"] = f"{new}.Report"
    (report_copy / f"{new}.pbip").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    pbip.unlink()
    pbir = report_copy / f"{new}.Report" / "definition.pbir"
    d = json.loads(pbir.read_text(encoding="utf-8"))
    d["datasetReference"]["byPath"]["path"] = f"../{new}.SemanticModel"
    pbir.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    out = tmp_path / "out"
    rep_dir, _ = _migrate(TEMPLATE, report_copy, str(LAYOUT), out, "en")
    assert all(p.name.isascii() for p in out.rglob("*"))
    assert rep_dir.name == "Relatorio Acoes.Report"
    assert json.loads((out / "Relatorio Acoes.pbip").read_text(encoding="utf-8"))["artifacts"][0]["report"]["path"] \
        == "Relatorio Acoes.Report"
    assert json.loads((rep_dir / "definition.pbir").read_text(encoding="utf-8"))["datasetReference"]["byPath"]["path"] \
        == "../Relatorio Acoes.SemanticModel"


def test_anonymized_inventory_hides_names(tmp_path, capsys):
    inv = tmp_path / "inventory.json"
    layout = tmp_path / "layout.yaml"
    assert main(["--lang", "en", "inventory", str(ROOT / "examples" / "report-sales"), "-o", str(inv),
                 "--layout", str(layout), "--anonymize"]) == 0
    text = inv.read_text(encoding="utf-8") + layout.read_text(encoding="utf-8")
    for secret in ("Top products", "Sales by month", "Customer list", "Total Sales", "Amount", "Customer"):
        assert secret not in text, secret
    amap = json.loads((tmp_path / ".retrofit" / "anon-map.json").read_text(encoding="utf-8"))
    assert amap        # the way back stays on the user's machine


def test_anonymized_draft_migrates_with_real_names(tmp_path):
    """An AI only sees placeholders, yet the migrated report keeps the real page names and title."""
    from pbi_retrofit.core.project import Project
    report = ROOT / "examples" / "report-sales"
    layout = tmp_path / "layout.yaml"
    assert main(["inventory", str(report), "-o", str(tmp_path / "inv.json"), "--layout", str(layout),
                 "--anonymize"]) == 0
    out = tmp_path / "out"
    assert main(["migrate", "--template", str(TEMPLATE), "--report", str(report), "--layout", str(layout),
                 "--out", str(out)]) == 0
    text = "".join(f.read_text(encoding="utf-8") for f in (out / "Sales.Report" / "definition" / "pages").rglob("visual.json"))
    assert "'Overview'" in text and "'Customers'" in text and '"value": "Sales"' in text
    assert "page-1" not in text
    assert [p.display_name for p in Project.open(out).pages] == ["Overview", "Products", "Customers"]
