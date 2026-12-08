# CLAUDE.md

pbi-retrofit applies a designer's template to existing Power BI reports (PBIP, PBIR format), on the
user's machine. A generic, deterministic engine does the work; a short `layout.yaml` per report holds
the decisions only a person can make. Start with [README.md](README.md),
[ARCHITECTURE.md](ARCHITECTURE.md) and [CONTRIBUTING.md](CONTRIBUTING.md); the layout file is in
[docs/en/layout.md](docs/en/layout.md) and the template tags in
[docs/en/template-tags.md](docs/en/template-tags.md).

The maintainer writes in Portuguese (pt-BR): reply in Portuguese. Code, comments, commit messages and
the English docs stay in English.

## Rules that are never bent

- **No network code.** `tests/test_privacy.py` fails on `socket`, `urllib`, `http`, `requests`.
- **No data.** Read only PBIR JSON and TMDL. Never open `.pbi/cache.abf`; never evaluate DAX or M.
- **Inputs are read-only.** Output always goes to a new folder.
- **No real report in the repository**, and nothing *from* one either: no page names, titles,
  field names, server names, company or people names in code, tests, docs, commit messages or
  issues. Real reports live outside this folder. To reproduce a bug, rebuild its structure with
  fictitious data (`tools/make_examples.py`) or edit a copy of the example in a test (see
  `test_report_content_survives_the_template` in `tests/test_migration.py`).
- **Determinism.** Same input, same bytes. New names come from `core.expr.uid`.
- **Bilingual.** New CLI messages go to `i18n/en.json` and `i18n/pt_BR.json`; user-visible
  behaviour changes go to `docs/en` and `docs/pt-BR`, and a line in `CHANGELOG.md`.

## Design rule learned from the pilot

The template decides how things look; the report keeps what decides how a value reads: number
formats of KPI cards, titles that were hidden, content defaults of the old theme (often in the
Microsoft base theme under `StaticResources/SharedResources/BaseThemes`), images a kept visual
still uses. When something in a migrated report reads differently from the original, look for a
property the engine replaced wholesale.

## Commands

The machine is macOS with Homebrew Python (externally managed): use the project venv.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"   # once
.venv/bin/pytest -q                                          # tests
.venv/bin/python tools/make_examples.py                      # regenerate examples/ (then commit them)
.venv/bin/pbi-retrofit run examples/recipe.yaml --force      # migrate the example into examples/out/
```

Before asking for a check in Power BI Desktop, run the tests against the official schemas: Desktop
refuses a file that does not match them, and that is cheaper to find here.

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/microsoft/json-schemas ../ms-schemas
git -C ../ms-schemas sparse-checkout set fabric/item/report
PBI_RETROFIT_SCHEMAS=../ms-schemas .venv/bin/pytest -q
```

CI (`.github/workflows/tests.yml`) also checks the official PBIR schemas, that `examples/` matches
`tools/make_examples.py` byte for byte, and the example recipe. If template sizes change, update
the page heights in `test_golden_layout`.

## Power BI Desktop is not available here

Desktop runs on the maintainer's Windows machine. Rendering can only be checked from the PDFs
they export. Size estimates (the constants in `src/pbi_retrofit/core/fit.py`, text box heights in
the Aurora and Boreal templates) are calibrated from those PDFs; say so when a fix depends on them.

Diagnosing a real report: run `audit`, `inventory` and `migrate` into a separate work folder outside
the repository, compare the original and migrated `visual.json` files, fix the engine generically,
then rebuild the structure that broke (never its content) in `examples/report-hub` and check it in
`tests/test_hub.py`.

## Git

- Branch `main`, remote `github.com/edneyroberto/pbi-retrofit` (public: everything committed is visible to anyone).
- Commit or push only when asked. Commits carry no `Co-Authored-By: Claude` line and PRs no
  "Generated with Claude Code" line.
- Before committing, check that `git status` shows no report, inventory or layout file.

## Where things stand

Version 0.2.0 is on PyPI (`pipx install pbi-retrofit`), published by `.github/workflows/publish.yml`
when a GitHub release is created; see "Releasing" in [CONTRIBUTING.md](CONTRIBUTING.md). Work after it
goes under a new `Unreleased` section of the CHANGELOG. The repository is public and open to
contributions: [ROADMAP.md](ROADMAP.md) holds what comes next and in which order; keep it up to date
when an item is done or a real report teaches something new. Issue templates ask for structure,
never for a real report.
