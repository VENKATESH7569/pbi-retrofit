"""Replace theme color references (ThemeDataColor 2+) with the hex value of the current theme.

Run it before changing the theme: "color 8" of one theme may be white in another one.
ColorId 0 and 1 (background and foreground) are kept, because they adapt to any theme.
"""
from __future__ import annotations

from ..core.project import Project
from .base import Result


def shade(hex_value: str, pct: float) -> str:
    r, g, b = (int(hex_value[i:i + 2], 16) for i in (1, 3, 5))
    if pct > 0:
        r, g, b = (round(c + (255 - c) * pct) for c in (r, g, b))
    elif pct < 0:
        r, g, b = (round(c * (1 + pct)) for c in (r, g, b))
    return "#%02X%02X%02X" % (r, g, b)


def freeze(obj, palette: list[str], counter: list[int] | None = None):
    if isinstance(obj, dict):
        tdc = obj.get("ThemeDataColor")
        if isinstance(tdc, dict) and len(obj) == 1:
            cid = tdc.get("ColorId", 0)
            if cid >= 2 and cid - 2 < len(palette):
                if counter is not None:
                    counter[0] += 1
                return {"Literal": {"Value": f"'{shade(palette[cid - 2], tdc.get('Percent', 0))}'"}}
        return {k: freeze(v, palette, counter) for k, v in obj.items()}
    if isinstance(obj, list):
        return [freeze(v, palette, counter) for v in obj]
    return obj


class FreezeThemeColors:
    name = "freeze-theme-colors"

    def describe(self, lang: str) -> str:
        return {"pt": "Converte cores do tema em hexadecimal, para trocar de tema sem mudar as cores.",
                "en": "Turns theme colors into hex values, so the theme can change without changing colors."}[lang]

    def plan(self, project: Project, config: dict) -> Result:
        return self._run(project, write=False)

    def apply(self, project: Project, config: dict) -> Result:
        return self._run(project, write=True)

    def _run(self, project: Project, write: bool) -> Result:
        res = Result(self.name)
        palette = project.theme().get("dataColors", [])
        if not palette:
            res.warnings.append("no custom theme palette found: nothing to freeze")
            return res
        total = 0
        for page in project.pages:
            for name, v in list(page.visuals.items()):
                counter = [0]
                frozen = freeze(v, palette, counter)
                if counter[0]:
                    total += counter[0]
                    if write:
                        page.visuals[name] = frozen
        res.changes.append(f"{total} theme color references converted to hex")
        return res
