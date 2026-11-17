import os
import shutil
from pathlib import Path

import pytest

from pbi_retrofit.cli import _migrate

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
TEMPLATE = EXAMPLES / "template-aurora"
REPORT = EXAMPLES / "report-sales"
LAYOUT = EXAMPLES / "sales-layout.yaml"
SCHEMAS = os.environ.get("PBI_RETROFIT_SCHEMAS")  # local clone of github.com/microsoft/json-schemas


@pytest.fixture(scope="session")
def migrated(tmp_path_factory):
    out = tmp_path_factory.mktemp("migrated") / "out"
    rep_dir, results = _migrate(TEMPLATE, REPORT, str(LAYOUT), out, "en")
    return out, rep_dir, results


@pytest.fixture
def report_copy(tmp_path):
    dst = tmp_path / "report"
    shutil.copytree(REPORT, dst)
    return dst
