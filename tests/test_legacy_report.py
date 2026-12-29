"""Legacy reports should fail with a guide, without changing the input."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from pbi_retrofit.cli import main
from pbi_retrofit.core.project import LegacyReportError, Project


class TestLegacyReport(unittest.TestCase):
    def test_legacy_error_is_localized_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "Sample.Report"
            report.mkdir()
            legacy = report / "report.json"
            legacy.write_text("{}", encoding="utf-8")
            before = legacy.read_bytes()

            with self.assertRaises(LegacyReportError):
                Project.open(report)

            for lang, guide, phrase in (
                ("en", "docs/en/windows.md#legacy-pbir", "Legacy report format"),
                ("pt", "docs/pt-BR/windows.md#legacy-pbir", "Formato de relatório legado"),
            ):
                with self.subTest(lang=lang), contextlib.redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(main(["--lang", lang, "audit", str(report)]), 2)
                    self.assertIn(guide, err.getvalue())
                    self.assertIn(phrase, err.getvalue())
            self.assertEqual(legacy.read_bytes(), before)
            self.assertEqual(list(report.iterdir()), [legacy])

    def test_pbir_takes_precedence_over_legacy_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "Sample.Report"
            pages = report / "definition" / "pages"
            pages.mkdir(parents=True)
            (report / "report.json").write_text("{}", encoding="utf-8")
            (report / "definition" / "report.json").write_text("{}", encoding="utf-8")
            (pages / "pages.json").write_text('{"pageOrder": []}', encoding="utf-8")
            self.assertEqual(Project.open(report).pages, [])

    def test_missing_definition_is_not_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "Sample.Report"
            report.mkdir()
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main(["--lang", "en", "audit", str(report)]), 2)
            self.assertIn("no definition/report.json", err.getvalue())
            self.assertNotIn("#legacy-pbir", err.getvalue())
