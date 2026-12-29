"""Command line: pbi-retrofit <command>. Everything runs locally; nothing is sent over the network."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core.project import LegacyReportError, Project, ProjectError
from .i18n import detect, t
from .transforms.base import Result, registry


def _print_result(lang: str, results: list[Result]) -> None:
    for title_key, attr in (("changes", "changes"), ("decisions", "decisions"), ("warnings", "warnings")):
        items = list(dict.fromkeys(x for r in results for x in getattr(r, attr)))
        if items:
            print(f"\n{t(lang, title_key)}:")
            for x in items:
                print(f"  - {x}")


def write_report(path: Path, lang: str, results: list[Result], validation=None) -> None:
    pt = lang == "pt"
    lines = ["# " + ("Relatório do pbi-retrofit" if pt else "pbi-retrofit report"), ""]
    lines.append(("Confira o resultado no Power BI Desktop: a prévia é só um wireframe."
                  if pt else "Check the result in Power BI Desktop: the preview is only a wireframe."))
    for key, attr in (("changes", "changes"), ("decisions", "decisions"), ("warnings", "warnings")):
        items = list(dict.fromkeys(x for r in results for x in getattr(r, attr)))
        if items:
            lines += ["", f"## {t(lang, key)}", ""] + [f"- {x}" for x in items]
    if validation is not None:
        lines += ["", "## " + ("Validação" if pt else "Validation"), ""]
        lines.append(t(lang, "validate.refs", new=len(validation.new), inherited=len(validation.inherited)))
        if not validation.fields_checked:
            lines += ["", t(lang, "validate.nofields")]
        for p in validation.new[:50]:
            lines.append(f"- **{'novo' if pt else 'new'}** {p.where}: {p.detail}")
        for p in validation.inherited[:50]:
            lines.append(f"- {'herdado' if pt else 'inherited'} {p.where}: {p.detail}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def cmd_inspect(a, lang):
    from .template import inspect
    tpl = inspect(Project.open(a.template))
    m = tpl.manifest()
    print(t(lang, "inspect.ok", name=m["template"], roles=len(m["roles"]), page=m["page"]["displayName"]))
    if m["missing"]:
        print(t(lang, "inspect.missing", tags=", ".join(f"[{r}]" for r in m["missing"])))
    for w in m["warnings"]:
        print(f"  - {w}")
    out = Path(a.output)
    out.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(t(lang, "inspect.written", path=out))
    return 1 if m["missing"] else 0


def cmd_inventory(a, lang):
    from .inventory import write
    project = Project.open(a.report)
    inv = write(project, Path(a.output), Path(a.layout) if a.layout else None, a.anonymize, lang,
                force=a.force)
    n = sum(len(p["visuals"]) for p in inv["pages"])
    print(t(lang, "inventory.ok", path=a.output, pages=len(inv["pages"]), visuals=n))
    if a.layout:
        print(t(lang, "inventory.layout", path=a.layout))
    if a.anonymize:
        print(t(lang, "inventory.anon", path=Path(a.output).parent / ".retrofit" / "anon-map.json"))
    return 0


def _migrate(template, report, layout, out, lang, ascii_names=True, force=False, dry=False, steps=None):
    from .transforms.layout_migration import load_layout
    project = Project.open(report)
    reg = registry()
    results = []
    steps = steps or [("clean-orphan-bookmarks", {}), ("layout-migration", {"layout": layout})] + \
        ([("ascii-file-names", {})] if ascii_names else [])
    for name, cfg in steps:
        tr = reg[name]
        cfg = dict(cfg)
        if name == "layout-migration":
            from .contracts import check
            cfg["template"] = Path(cfg.get("template") or template)
            cfg["layout"] = load_layout(cfg["layout"]) if not isinstance(cfg["layout"], dict) else cfg["layout"]
            errors = check(cfg["layout"], "layout")
            if errors:
                raise ValueError("invalid layout file:\n  - " + "\n  - ".join(errors[:20]))
        results.append(tr.plan(project, cfg) if dry else tr.apply(project, cfg))
    if dry:
        _print_result(lang, results)
        print(t(lang, "migrate.dry"))
        return None, results
    rep_dir = project.write(out, force=force)
    return rep_dir, results


def cmd_migrate(a, lang):
    rep_dir, results = _migrate(a.template, a.report, a.layout, a.out, lang, ascii_names=not a.keep_accents,
                                force=a.force, dry=a.dry_run)
    if rep_dir is None:
        return 0
    from .validate import validate
    v = validate(rep_dir, original=a.report)
    report_md = Path(a.out) / "RETROFIT-REPORT.md"
    write_report(report_md, lang, results, v)
    _print_result(lang, results)
    print("\n" + t(lang, "migrate.ok", path=a.out))
    print(t(lang, "validate.refs", new=len(v.new), inherited=len(v.inherited)))
    if not v.fields_checked:
        print(t(lang, "validate.nofields"))
    print(t(lang, "migrate.report", path=report_md))
    return 0


def audit_text(lang: str, project_name: str, findings) -> list[str]:
    from .audit import LEVELS
    counts = {lv: sum(1 for f in findings if f.level == lv) for lv in LEVELS}
    lines = [t(lang, "audit.summary", name=project_name, **counts)]
    if not findings:
        return lines + ["", t(lang, "audit.clean")]
    for lv in LEVELS:
        items = [f for f in findings if f.level == lv]
        if not items:
            continue
        lines += ["", t(lang, f"audit.{lv}")]
        for f in items:
            detail = dict(f.detail or {})
            if "reasons" in detail:
                detail["reasons"] = ", ".join(t(lang, f"audit.reason.{r}") for r in detail["reasons"])
            where = " / ".join(x for x in (f.page, f.visual) if x)
            lines.append(f"  - {where + ': ' if where else ''}{t(lang, 'audit.' + f.code, **detail)}")
    return lines


def cmd_audit(a, lang):
    from .audit import as_dicts, audit
    project = Project.open(a.report)
    findings = audit(project)
    if a.json:
        print(json.dumps(as_dicts(findings), ensure_ascii=False, indent=2))
    else:
        lines = audit_text(lang, project.display_name, findings)
        print("\n".join(lines))
        if a.output:
            Path(a.output).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if any(f.level == "problem" for f in findings) else 0


def cmd_validate(a, lang):
    from .validate import validate
    v = validate(a.path, original=a.original, schema_root=a.schemas)
    if a.json:
        print(json.dumps({"new": [p.__dict__ for p in v.new], "inherited": [p.__dict__ for p in v.inherited],
                          "schemaFiles": v.schema_files, "schemaErrors": v.schema_errors}, ensure_ascii=False, indent=2))
        return 0 if v.ok else 1
    if v.schema_checked:
        print(t(lang, "validate.schemas", files=v.schema_files, errors=len(v.schema_errors)))
        for e in v.schema_errors[:30]:
            print(f"  - {e}")
    else:
        print(t(lang, "validate.noschemas"))
    print(t(lang, "validate.refs", new=len(v.new), inherited=len(v.inherited)))
    if not v.fields_checked:
        print(t(lang, "validate.nofields"))
    for p in v.new[:50]:
        print(f"  - {p.where}: {p.detail}")
    print(t(lang, "validate.ok" if v.ok else "validate.fail"))
    return 0 if v.ok else 1


def cmd_preview(a, lang):
    from .preview import render
    project = Project.open(a.path)
    out = Path(a.output or (Path(a.path) / "preview.html" if Path(a.path).is_dir() else "preview.html"))
    out.write_text(render(project, a.page or None), encoding="utf-8")
    print(t(lang, "preview.ok", path=out))
    return 0


def cmd_transform(a, lang):
    reg = registry()
    if a.name not in reg:
        raise ProjectError(f"unknown transformation '{a.name}'. Available: {', '.join(sorted(reg))}")
    if a.name == "layout-migration":
        raise ProjectError("use 'pbi-retrofit migrate' for the layout migration")
    project = Project.open(a.report)
    res = reg[a.name].plan(project, {}) if a.dry_run else reg[a.name].apply(project, {})
    _print_result(lang, [res])
    if a.dry_run:
        print(t(lang, "migrate.dry"))
        return 0
    project.write(a.out, force=a.force)
    print(t(lang, "transform.ok", name=a.name, path=a.out))
    return 0


def cmd_run(a, lang):
    import yaml
    recipe_path = Path(a.recipe)
    r = yaml.safe_load(recipe_path.read_text(encoding="utf-8"))
    from .contracts import check
    errors = check(r, "recipe")
    if errors:
        raise ValueError("invalid recipe:\n  - " + "\n  - ".join(errors))
    base = recipe_path.parent

    def p(x):
        return str((base / x).resolve()) if x else None

    steps = []
    for s in r.get("steps", []):
        name, cfg = (s, {}) if isinstance(s, str) else next(iter(s.items()))
        cfg = dict(cfg or {})
        for key in ("layout", "template"):
            if key in cfg:
                cfg[key] = p(cfg[key])
        steps.append((name, cfg))
    rep_dir, results = _migrate(p(r.get("template")), p(r["report"]), None, p(r["out"]), lang,
                                force=a.force or r.get("force", False), dry=a.dry_run, steps=steps)
    if rep_dir is None:
        return 0
    from .validate import validate
    v = validate(rep_dir, original=p(r["report"]), schema_root=p((r.get("validate") or {}).get("schemas")))
    write_report(Path(p(r["out"])) / "RETROFIT-REPORT.md", lang, results, v)
    _print_result(lang, results)
    print("\n" + t(lang, "migrate.ok", path=p(r["out"])))
    print(t(lang, "validate.refs", new=len(v.new), inherited=len(v.inherited)))
    if not v.fields_checked:
        print(t(lang, "validate.nofields"))
    return 0 if v.ok else 1


def cmd_list(a, lang):
    for name, tr in sorted(registry().items()):
        print(f"{name:24} {tr.describe(lang)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="pbi-retrofit", description="Transform Power BI reports (PBIP/PBIR) locally.")
    ap.add_argument("--version", action="version", version=f"pbi-retrofit {__version__}")
    ap.add_argument("--lang", choices=["pt", "en"], help="message language (default: from LANG)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("inspect-template", help="read the tags of a template and write its manifest")
    s.add_argument("template")
    s.add_argument("-o", "--output", default="template.manifest.json")
    s.set_defaults(fn=cmd_inspect)

    s = sub.add_parser("inventory", help="describe a report and draft its layout file")
    s.add_argument("report")
    s.add_argument("-o", "--output", default="inventory.json")
    s.add_argument("--layout", help="also write a layout.yaml draft to this path")
    s.add_argument("--anonymize", action="store_true", help="replace titles, texts, URLs and field names with placeholders")
    s.add_argument("--force", action="store_true", help="replace an existing layout draft")
    s.set_defaults(fn=cmd_inventory)

    s = sub.add_parser("migrate", help="apply the template to the report")
    s.add_argument("--template", required=True)
    s.add_argument("--report", required=True)
    s.add_argument("--layout", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--keep-accents", action="store_true", help="keep accents in file and folder names")
    s.add_argument("--force", action="store_true", help="replace the output folder if it is not empty")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_migrate)

    s = sub.add_parser("audit", help="point out problems in a report without changing anything")
    s.add_argument("report")
    s.add_argument("--json", action="store_true", help="print the findings as JSON")
    s.add_argument("-o", "--output", help="also write the findings to this text file")
    s.set_defaults(fn=cmd_audit)

    s = sub.add_parser("validate", help="check references and, optionally, the official schemas")
    s.add_argument("path")
    s.add_argument("--original", help="original report, to separate new problems from inherited ones")
    s.add_argument("--schemas", help="local copy of github.com/microsoft/json-schemas")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_validate)

    s = sub.add_parser("preview", help="write a wireframe HTML of the pages")
    s.add_argument("path")
    s.add_argument("-o", "--output")
    s.add_argument("--page", action="append")
    s.set_defaults(fn=cmd_preview)

    s = sub.add_parser("transform", help="apply one transformation on its own")
    s.add_argument("name")
    s.add_argument("--report", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--force", action="store_true")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_transform)

    s = sub.add_parser("run", help="run a recipe (recipe.yaml)")
    s.add_argument("recipe")
    s.add_argument("--force", action="store_true")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser("list-transforms", help="list the available transformations")
    s.set_defaults(fn=cmd_list)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    lang = detect(args.lang)
    try:
        return args.fn(args, lang)
    except LegacyReportError:
        print(t(lang, "error", msg=t(lang, "project.legacy")), file=sys.stderr)
        return 2
    except (ProjectError, KeyError, ValueError, FileNotFoundError, FileExistsError) as e:
        print(t(lang, "error", msg=e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
