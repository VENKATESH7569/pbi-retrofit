"""Read and write a Power BI project (PBIP) in the PBIR format.

Only metadata is read. The data cache (.pbi/cache.abf) is never opened and is never copied to the output.
"""
from __future__ import annotations

import copy
import json
import shutil
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.7.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
BOOKMARK_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/2.1.0/schema.json"
BOOKMARKS_META_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json"

# Files that are never copied to the output (data cache).
NEVER_COPY = ("cache.abf",)


class ProjectError(Exception):
    """Raised when a folder is not a PBIR project the tool can work with."""


class LegacyReportError(ProjectError):
    """Raised for PBIR-Legacy reports, which must be converted in Desktop."""


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def ascii_name(name: str) -> str:
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()


@dataclass
class Page:
    name: str
    meta: dict
    visuals: dict[str, dict] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        return self.meta.get("displayName", self.name)

    def absolute(self, visual: dict) -> tuple[float, float]:
        """Absolute (x, y) of a visual, adding the offsets of its parent groups."""
        pos = visual.get("position", {})
        x, y = pos.get("x", 0), pos.get("y", 0)
        parent = visual.get("parentGroupName")
        seen = set()
        while parent and parent in self.visuals and parent not in seen:
            seen.add(parent)
            g = self.visuals[parent]
            x += g["position"].get("x", 0)
            y += g["position"].get("y", 0)
            parent = g.get("parentGroupName")
        return x, y

    def descendants(self, group_name: str) -> list[dict]:
        out = []
        for v in self.visuals.values():
            p = v.get("parentGroupName")
            while p:
                if p == group_name:
                    out.append(v)
                    break
                p = self.visuals.get(p, {}).get("parentGroupName")
        return out


@dataclass
class Project:
    root: Path              # folder that holds the .pbip, .Report and .SemanticModel
    report_dir: Path
    model_dir: Path | None
    pbip_file: Path | None
    report: dict
    pages_meta: dict
    pages: list[Page]
    bookmarks: dict[str, dict]
    bookmarks_meta: dict | None
    # set by transforms
    static_resources_from: Path | None = None   # copy StaticResources from here instead of the original
    extra_static: list = field(default_factory=list)   # [(source file, path under StaticResources)] copied after
    ascii_file_names: bool = False

    # ------------------------------------------------------------------ open
    @classmethod
    def open(cls, path: str | Path) -> "Project":
        path = Path(path).expanduser().resolve()
        if path.is_file() and path.suffix == ".pbip":
            root = path.parent
            pbip = path
            rel = load_json(pbip)["artifacts"][0]["report"]["path"]
            report_dir = (root / rel).resolve()
        elif path.is_dir() and path.name.endswith(".Report"):
            report_dir, root = path, path.parent
            pbip = next(iter(sorted(root.glob("*.pbip"))), None)
        elif path.is_dir():
            reports = sorted(p for p in path.glob("*.Report") if p.is_dir())
            if not reports:
                reports = sorted(p for p in path.glob("*/*.Report") if p.is_dir())
            if len(reports) != 1:
                raise ProjectError(f"expected exactly one *.Report folder in {path}, found {len(reports)}")
            report_dir = reports[0]
            root = report_dir.parent
            pbip = next(iter(sorted(root.glob("*.pbip"))), None)
        else:
            raise ProjectError(f"not a PBIP project: {path}")

        definition = report_dir / "definition"
        if not (definition / "report.json").is_file():
            if (report_dir / "report.json").is_file():
                raise LegacyReportError(
                    "legacy report format (single report.json): save the report as PBIR in Power BI Desktop first. "
                    "See https://github.com/edneyroberto/pbi-retrofit/blob/main/docs/en/windows.md#legacy-pbir"
                )
            raise ProjectError(f"no definition/report.json in {report_dir}")

        model_dir = None
        pbir = report_dir / "definition.pbir"
        if pbir.is_file():
            ref = load_json(pbir).get("datasetReference", {}).get("byPath", {}).get("path")
            if ref:
                model_dir = (report_dir / ref).resolve()
        if model_dir is None or not model_dir.is_dir():
            siblings = sorted(p for p in report_dir.parent.glob("*.SemanticModel") if p.is_dir())
            model_dir = siblings[0] if len(siblings) == 1 else model_dir

        pages_meta = load_json(definition / "pages" / "pages.json")
        pages = []
        for name in pages_meta.get("pageOrder", []):
            pdir = definition / "pages" / name
            page = Page(name=name, meta=load_json(pdir / "page.json"))
            for vf in sorted((pdir / "visuals").glob("*/visual.json")):
                v = load_json(vf)
                page.visuals[v["name"]] = v
            pages.append(page)

        bookmarks, bmeta = {}, None
        bdir = definition / "bookmarks"
        if bdir.is_dir():
            if (bdir / "bookmarks.json").is_file():
                bmeta = load_json(bdir / "bookmarks.json")
            for bf in sorted(bdir.glob("*.bookmark.json")):
                b = load_json(bf)
                bookmarks[b["name"]] = b

        return cls(root=root, report_dir=report_dir, model_dir=model_dir, pbip_file=pbip,
                   report=load_json(definition / "report.json"), pages_meta=pages_meta, pages=pages,
                   bookmarks=bookmarks, bookmarks_meta=bmeta)

    # ------------------------------------------------------------------ helpers
    @property
    def name(self) -> str:
        return self.report_dir.name[: -len(".Report")]

    @property
    def display_name(self) -> str:
        """Name shown in Power BI (from .platform), falling back to the folder name."""
        plat = self.report_dir / ".platform"
        if plat.is_file():
            try:
                return load_json(plat)["metadata"]["displayName"]
            except (KeyError, ValueError):
                pass
        return self.name

    def page(self, name_or_display: str) -> Page:
        ref = str(name_or_display)
        if ref.startswith("page-") and ref[5:].isdigit() and 0 < int(ref[5:]) <= len(self.pages):
            return self.pages[int(ref[5:]) - 1]
        for p in self.pages:
            if p.name == name_or_display or p.display_name.strip() == str(name_or_display).strip():
                return p
        raise KeyError(name_or_display)

    def theme_file(self) -> Path | None:
        custom = self.report.get("themeCollection", {}).get("customTheme")
        if not custom:
            return None
        sub = "RegisteredResources" if custom.get("type") == "RegisteredResources" else "SharedResources"
        p = self.report_dir / "StaticResources" / sub / custom["name"]
        if p.is_file():
            return p
        hits = list((self.report_dir / "StaticResources").rglob(custom["name"]))
        return hits[0] if hits else None

    def theme(self) -> dict:
        f = self.theme_file()
        return load_json(f) if f else {}

    def copy(self) -> "Project":
        return copy.deepcopy(self)

    # ------------------------------------------------------------------ write
    def write(self, out: str | Path, force: bool = False) -> Path:
        """Write the project to a new folder. Returns the path of the written .Report folder."""
        out = Path(out).expanduser().resolve()
        if out == self.root or out == self.report_dir or self.report_dir in out.parents:
            raise ProjectError("the output folder must be different from the original project")
        if out.exists() and any(out.iterdir()):
            if not force:
                raise ProjectError(f"output folder is not empty: {out} (use --force to replace it)")
            shutil.rmtree(out)
        out.mkdir(parents=True, exist_ok=True)

        ignore = shutil.ignore_patterns(*NEVER_COPY)
        rep_out = out / self.report_dir.name
        shutil.copytree(self.report_dir, rep_out, ignore=ignore)
        if self.model_dir and self.model_dir.is_dir():
            shutil.copytree(self.model_dir, out / self.model_dir.name, ignore=ignore)
        if self.pbip_file and self.pbip_file.is_file():
            shutil.copy2(self.pbip_file, out / self.pbip_file.name)

        d = rep_out / "definition"
        for sub in ("pages", "bookmarks"):
            if (d / sub).exists():
                shutil.rmtree(d / sub)
        dump_json(d / "report.json", self.report)
        dump_json(d / "pages" / "pages.json", self.pages_meta)
        for page in self.pages:
            dump_json(d / "pages" / page.name / "page.json", page.meta)
            for v in page.visuals.values():
                dump_json(d / "pages" / page.name / "visuals" / v["name"] / "visual.json", v)
        if self.bookmarks:
            meta = self.bookmarks_meta or {"$schema": BOOKMARKS_META_SCHEMA, "items": []}
            known = {i.get("name") for i in meta.get("items", [])}
            meta = copy.deepcopy(meta)
            meta["items"] = [i for i in meta.get("items", []) if i.get("name") in self.bookmarks or "children" in i]
            for name in self.bookmarks:
                if name not in known:
                    meta["items"].append({"name": name})
            dump_json(d / "bookmarks" / "bookmarks.json", meta)
            for name, b in self.bookmarks.items():
                dump_json(d / "bookmarks" / f"{name}.bookmark.json", b)

        if self.static_resources_from:
            sr = rep_out / "StaticResources"
            if sr.exists():
                shutil.rmtree(sr)
            shutil.copytree(self.static_resources_from, sr, ignore=ignore)
        for src_file, rel in self.extra_static:
            dst = rep_out / "StaticResources" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dst)

        if self.ascii_file_names:
            rep_out = _ascii_tree(out, rep_out)
        return rep_out


def _ascii_tree(out: Path, rep_out: Path) -> Path:
    """Remove accents from every file and folder name and fix the paths stored in .pbip and definition.pbir."""
    for path in sorted(out.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if not path.name.isascii():
            path.rename(path.with_name(ascii_name(path.name)))
    rep_out = out / ascii_name(rep_out.name)
    for pbip in out.glob("*.pbip"):
        data = load_json(pbip)
        for art in data.get("artifacts", []):
            if "report" in art:
                art["report"]["path"] = ascii_name(art["report"]["path"])
        dump_json(pbip, data)
    pbir = rep_out / "definition.pbir"
    if pbir.is_file():
        data = load_json(pbir)
        by_path = data.get("datasetReference", {}).get("byPath")
        if by_path and "path" in by_path:
            by_path["path"] = ascii_name(by_path["path"])
        dump_json(pbir, data)
    return rep_out
