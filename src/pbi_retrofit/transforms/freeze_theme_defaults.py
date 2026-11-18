"""Write into each visual the content defaults that come from the report's themes.

Some theme settings decide *what* a visual shows, not how it looks: a donut with "value (percent)"
labels, a number shown without display units. They often live in the Microsoft base theme
(StaticResources/SharedResources/BaseThemes) or in the custom theme. When the theme changes, those
visuals silently change content. Run this before changing the theme, like freeze-theme-colors.
"""
from __future__ import annotations

from ..core.expr import lit, set_props
from ..core.project import Project, load_json
from .base import Result

CONTENT = {
    "labels": ("labelStyle", "labelDisplayUnits", "labelPrecision", "percentageLabelPrecision"),
    "value": ("labelDisplayUnits", "labelPrecision"),
}
INTEGERS = {"labelPrecision", "percentageLabelPrecision"}


def theme_defaults(project: Project) -> dict:
    """{visualType or '*': {object: {property: value}}} merged from the base theme, then the custom theme."""
    out: dict[str, dict[str, dict]] = {}
    files = []
    base = project.report.get("themeCollection", {}).get("baseTheme")
    if base and base.get("name"):
        files += list((project.report_dir / "StaticResources").rglob(f"{base['name']}.json"))[:1]
    if project.theme_file():
        files.append(project.theme_file())
    for f in files:
        for vtype, styles in (load_json(f).get("visualStyles") or {}).items():
            for obj, entries in ((styles or {}).get("*") or {}).items():
                if obj not in CONTENT or not isinstance(entries, list):
                    continue
                for e in entries:
                    if not isinstance(e, dict):
                        continue
                    props = {k: v for k, v in e.items() if k in CONTENT[obj]}
                    out.setdefault(vtype, {}).setdefault(obj, {}).update(props)
    return out


def as_literal(prop: str, value) -> dict | None:
    if isinstance(value, bool):
        return lit("true" if value else "false")
    if isinstance(value, (int, float)):
        return lit(f"{int(value)}L" if prop in INTEGERS else f"{value}D")
    if isinstance(value, str):
        return lit("'" + value.replace("'", "''") + "'")
    return None


def pending(project: Project):
    """(page, visual, object, {property: literal}) the old themes decide and the visual does not set."""
    defaults = theme_defaults(project)
    if not defaults:
        return
    for page in project.pages:
        for v in page.visuals.values():
            vis = v.get("visual")
            if not vis:
                continue
            wanted: dict[str, dict] = {}
            for vt in ("*", vis.get("visualType")):
                for obj, props in defaults.get(vt, {}).items():
                    wanted.setdefault(obj, {}).update(props)
            objs = vis.get("objects", {})
            for obj, props in wanted.items():
                if obj == "value" and vis.get("visualType") != "cardVisual":
                    continue
                if obj == "labels" and obj not in objs and vis.get("visualType") in ("cardVisual", "card"):
                    continue
                sel = {"id": "default"} if obj == "value" else None
                current = {}
                for e in objs.get(obj, []):
                    if e.get("selector") == sel or (sel is None and "selector" not in e):
                        current.update(e.get("properties", {}))
                add = {k: as_literal(k, val) for k, val in props.items() if k not in current}
                add = {k: val for k, val in add.items() if val is not None}
                if add:
                    yield page, v, obj, add


class FreezeThemeDefaults:
    name = "freeze-theme-defaults"

    def describe(self, lang: str) -> str:
        return {"pt": "Grava nos visuais os padrões de conteúdo do tema (rótulos, unidades), para trocar de tema sem mudar o que eles mostram.",
                "en": "Writes the theme's content defaults (labels, display units) into the visuals, so the theme can change without changing what they show."}[lang]

    def plan(self, project: Project, config: dict) -> Result:
        return self._run(project, write=False)

    def apply(self, project: Project, config: dict) -> Result:
        return self._run(project, write=True)

    def _run(self, project: Project, write: bool) -> Result:
        res = Result(self.name)
        touched = set()
        for page, v, obj, add in list(pending(project)):
            touched.add((page.name, v["name"]))
            if write:
                sel = {"id": "default"} if obj == "value" else None
                set_props(v["visual"].setdefault("objects", {}), obj, add, sel)
        if touched:
            res.changes.append(f"{len(touched)} visuals: content defaults of the old theme written into the visual")
        return res
