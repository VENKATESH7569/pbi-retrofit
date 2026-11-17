"""Remove bookmarks that point to pages or visuals that no longer exist."""
from __future__ import annotations

import json

from ..core.project import Project
from .base import Result


def orphan_bookmarks(project: Project) -> dict[str, str]:
    pages = {p.name: p for p in project.pages}
    out = {}
    for name, b in project.bookmarks.items():
        state = b.get("explorationState", {})
        active = state.get("activeSection")
        if active and active not in pages:
            out[name] = f"page {active} does not exist"
            continue
        for sec, s in state.get("sections", {}).items():
            if sec not in pages:
                out[name] = f"page {sec} does not exist"
                break
            missing = [v for v in s.get("visualContainers", {}) if v not in pages[sec].visuals]
            if missing and len(missing) == len(s.get("visualContainers", {})):
                out[name] = f"none of its {len(missing)} visuals exist"
                break
    return out


def used_bookmarks(project: Project) -> set[str]:
    used = set()
    for page in project.pages:
        for v in page.visuals.values():
            txt = json.dumps(v.get("visual", {}).get("visualContainerObjects", {}).get("visualLink", []))
            for name in project.bookmarks:
                if name in txt:
                    used.add(name)
    return used


class CleanOrphanBookmarks:
    name = "clean-orphan-bookmarks"

    def describe(self, lang: str) -> str:
        return {"pt": "Remove bookmarks que apontam para páginas ou visuais inexistentes.",
                "en": "Removes bookmarks that point to pages or visuals that do not exist."}[lang]

    def plan(self, project: Project, config: dict) -> Result:
        res = Result(self.name)
        for name, why in orphan_bookmarks(project).items():
            disp = project.bookmarks[name].get("displayName", name)
            res.changes.append(f"remove bookmark '{disp}': {why}")
        return res

    def apply(self, project: Project, config: dict) -> Result:
        res = self.plan(project, config)
        for name in orphan_bookmarks(project):
            project.bookmarks.pop(name, None)
        if project.bookmarks_meta:
            project.bookmarks_meta["items"] = [i for i in project.bookmarks_meta.get("items", [])
                                               if i.get("name") in project.bookmarks or "children" in i]
        return res
