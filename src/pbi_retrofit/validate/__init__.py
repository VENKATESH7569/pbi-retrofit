"""Check a project: references to the semantic model, links, bookmarks, interactions, resources and,
optionally, the official PBIR JSON schemas (a local copy of github.com/microsoft/json-schemas).

Comparing with the original marks each problem as "inherited" (already there) or "new".
"""
from __future__ import annotations

import collections
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..core.project import Project, load_json
from ..core.tmdl import has_field, name_clashes, read_model

SCHEMA_BASE = "https://developer.microsoft.com/json-schemas/"


@dataclass
class Problem:
    kind: str
    where: str
    detail: str

    def key(self) -> tuple:
        return (self.kind, self.detail)


@dataclass
class Validation:
    problems: list[Problem] = field(default_factory=list)
    schema_errors: list[str] = field(default_factory=list)
    schema_files: int = 0
    schema_checked: bool = False
    fields_checked: bool = True   # False when there is no local semantic model (live connection)
    inherited: list[Problem] = field(default_factory=list)
    new: list[Problem] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.new and not self.schema_errors


def _walk_fields(obj, where, model, out, aliases=None):
    if isinstance(obj, dict):
        if isinstance(obj.get("From"), list):
            aliases = {f.get("Name"): f.get("Entity") for f in obj["From"] if isinstance(f, dict)}
        if "Property" in obj and isinstance(obj.get("Expression"), dict):
            sr = obj["Expression"].get("SourceRef", {})
            ent = sr.get("Entity") or (aliases or {}).get(sr.get("Source"))
            if ent and not has_field(model, ent, obj["Property"]):
                out.append(Problem("field", where, f"{ent}[{obj['Property']}] does not exist in the model"))
        for v in obj.values():
            _walk_fields(v, where, model, out, aliases)
    elif isinstance(obj, list):
        for v in obj:
            _walk_fields(v, where, model, out, aliases)


def references(project: Project) -> list[Problem]:
    out: list[Problem] = []
    model = read_model(project.model_dir) if project.model_dir else {}
    pages = {p.name: p for p in project.pages}
    res_items = {}
    for pkg in project.report.get("resourcePackages", []):
        for it in pkg.get("items", []):
            res_items[it["name"]] = (pkg, it)
    report_dir = project.report_dir
    for name, (pkg, it) in res_items.items():
        t = pkg.get("type")
        if t in ("RegisteredResources", "SharedResources"):
            path = report_dir / "StaticResources" / t / it["path"]
        else:
            path = report_dir / "CustomVisuals" / pkg["name"] / "resources" / it["path"]
        if not path.exists():
            out.append(Problem("resource", "report.json", f"resource file missing: {it['path']}"))
    for table, name, other in name_clashes(model):
        what = "a column of the same table" if other == "column" else f"a measure of table {other}"
        out.append(Problem("model", f"table {table}", f"measure {name} has the same name as {what}"))
    if model:
        _walk_fields(project.report.get("filterConfig", {}), "report.json", model, out)
    for page in project.pages:
        if model:
            _walk_fields(page.meta.get("filterConfig", {}), f"page {page.display_name}", model, out)
        for i in page.meta.get("visualInteractions", []):
            for side in ("source", "target"):
                if i.get(side) not in page.visuals:
                    out.append(Problem("interaction", f"page {page.display_name}", f"interaction {side} {i.get(side)} does not exist"))
        for v in page.visuals.values():
            where = f"page {page.display_name} / {v['name']}"
            if v.get("parentGroupName") and v["parentGroupName"] not in page.visuals:
                out.append(Problem("group", where, f"parent group {v['parentGroupName']} does not exist"))
            if model:
                _walk_fields(v.get("visual", {}).get("query", {}), where, model, out)
                _walk_fields(v.get("visual", {}).get("objects", {}), where, model, out)
                _walk_fields(v.get("filterConfig", {}), where, model, out)
            txt = json.dumps(v, ensure_ascii=False)
            for m in re.findall(r'"navigationSection": \{"expr": \{"Literal": \{"Value": "\'([^\']+)\'"', txt):
                if m not in pages:
                    out.append(Problem("link", where, f"button goes to page {m}, which does not exist"))
            for m in re.findall(r'"bookmark": \{"expr": \{"Literal": \{"Value": "\'([^\']+)\'"', txt):
                if m not in project.bookmarks:
                    out.append(Problem("link", where, f"button opens bookmark {m}, which does not exist"))
            for m in re.findall(r'"ItemName": "([^"]+)"', txt):
                if m not in res_items:
                    out.append(Problem("resource", where, f"image {m} is not in report.json"))
    for name, b in project.bookmarks.items():
        st = b.get("explorationState", {})
        for sec, s in st.get("sections", {}).items():
            if sec not in pages:
                out.append(Problem("bookmark", f"bookmark {b.get('displayName', name)}", f"page {sec} does not exist"))
                continue
            for k in list(s.get("visualContainers", {})) + list(s.get("visualContainerGroups", {})):
                if k not in pages[sec].visuals:
                    out.append(Problem("bookmark", f"bookmark {b.get('displayName', name)}", f"visual {k} does not exist"))
    return out


def schemas(report_dir: Path, schema_root: Path) -> tuple[int, list[str]]:
    try:
        from jsonschema import Draft7Validator
        from referencing import Registry, Resource
        from referencing.jsonschema import DRAFT7
    except ImportError:
        return 0, ["jsonschema is not installed: pip install 'pbi-retrofit[validate]'"]

    def retrieve(uri: str):
        rel = uri.replace(SCHEMA_BASE, "")
        p = schema_root / rel
        if not p.is_file():
            raise FileNotFoundError(f"schema not found in the local copy: {rel}")
        return Resource.from_contents(load_json(p), default_specification=DRAFT7)

    registry = Registry(retrieve=retrieve)
    errors, n = [], 0
    for f in sorted(report_dir.rglob("*.json")):
        try:
            d = load_json(f)
        except Exception as e:  # invalid JSON is an error too
            errors.append(f"{f.relative_to(report_dir)}: invalid JSON ({e})")
            continue
        uri = d.get("$schema", "") if isinstance(d, dict) else ""
        if "fabric/item/report" not in uri:
            continue
        try:
            v = Draft7Validator(retrieve(uri).contents, registry=registry)
        except FileNotFoundError as e:
            errors.append(str(e))
            continue
        n += 1
        for e in v.iter_errors(d):
            errors.append(f"{f.relative_to(report_dir)} {list(e.absolute_path)[:6]}: {e.message[:200]}")
    return n, errors


def validate(path, original=None, schema_root=None) -> Validation:
    project = Project.open(path)
    res = Validation(problems=references(project), fields_checked=bool(project.model_dir and project.model_dir.is_dir()))
    if schema_root:
        res.schema_checked = True
        res.schema_files, res.schema_errors = schemas(project.report_dir, Path(schema_root).expanduser())
    if original:
        before = collections.Counter(p.key() for p in references(Project.open(original)))
        for p in res.problems:
            if before[p.key()] > 0:
                before[p.key()] -= 1
                res.inherited.append(p)
            else:
                res.new.append(p)
    else:
        res.new = list(res.problems)
    return res
