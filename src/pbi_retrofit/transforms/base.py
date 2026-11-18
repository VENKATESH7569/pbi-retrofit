from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from ..core.project import Project


@dataclass
class Result:
    """What a transformation did, in plain words, for the final report."""
    name: str
    changes: list[str] = field(default_factory=list)
    decisions: list[str] = field(default_factory=list)   # choices the person should review
    warnings: list[str] = field(default_factory=list)

    def merge(self, other: "Result") -> None:
        self.changes += other.changes
        self.decisions += other.decisions
        self.warnings += other.warnings


class Transform(Protocol):
    name: str

    def describe(self, lang: str) -> str: ...

    def plan(self, project: Project, config: dict) -> Result: ...

    def apply(self, project: Project, config: dict) -> Result: ...


def registry() -> dict[str, Transform]:
    from .ascii_file_names import AsciiFileNames
    from .clean_orphan_bookmarks import CleanOrphanBookmarks
    from .freeze_theme_colors import FreezeThemeColors
    from .freeze_theme_defaults import FreezeThemeDefaults
    from .layout_migration import LayoutMigration

    found: dict[str, Transform] = {t.name: t for t in (FreezeThemeColors(), FreezeThemeDefaults(), CleanOrphanBookmarks(),
                                                        AsciiFileNames(), LayoutMigration())}
    try:
        from importlib.metadata import entry_points
        for ep in entry_points(group="pbi_retrofit.transforms"):
            t = ep.load()()
            found.setdefault(t.name, t)
    except Exception:  # plugins are optional; a broken plugin must not stop the built-in ones
        pass
    return found
