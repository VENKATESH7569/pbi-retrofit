"""Write file and folder names without accents and fix the paths stored in .pbip and definition.pbir.

Table names inside the model do not change; only file names do.
"""
from __future__ import annotations

from ..core.project import Project, ascii_name
from .base import Result


class AsciiFileNames:
    name = "ascii-file-names"

    def describe(self, lang: str) -> str:
        return {"pt": "Remove acentos dos nomes de arquivos e pastas e ajusta os caminhos internos.",
                "en": "Removes accents from file and folder names and fixes the internal paths."}[lang]

    def plan(self, project: Project, config: dict) -> Result:
        res = Result(self.name)
        names = [p for base in (project.report_dir, project.model_dir) if base
                 for p in [base, *base.rglob("*")] if not p.name.isascii()]
        for p in names:
            res.changes.append(f"rename {p.name} -> {ascii_name(p.name)}")
        return res

    def apply(self, project: Project, config: dict) -> Result:
        res = self.plan(project, config)
        project.ascii_file_names = True
        return res
