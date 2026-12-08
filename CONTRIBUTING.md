# Contributing

Thanks for helping. Contributions in English or Portuguese are welcome.
*Contribuições em português ou inglês são bem-vindas.*

What to work on: see the [roadmap](ROADMAP.md) ([português](ROADMAP.pt-BR.md)). Open or comment on an
issue before starting something big, so two people do not build the same thing.

## The one rule

**Never commit a real report**, not even a small one, not even "without data". A PBIP holds server
names, internal URLs, people's names and saved filter values. Issues, pull requests and tests use
only the fictitious examples in `examples/` or new fictitious projects made by
`tools/make_examples.py`. If a bug needs a real report to show, describe its structure (visual
types, roles, sizes) or attach an inventory made with `--anonymize`, after reading it.

## Set up

```bash
git clone https://github.com/edneyroberto/pbi-retrofit && cd pbi-retrofit
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

To also check the official PBIR schemas:

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/microsoft/json-schemas ../ms-schemas
git -C ../ms-schemas sparse-checkout set fabric/item/report
PBI_RETROFIT_SCHEMAS=../ms-schemas pytest
```

## What a change needs

- **Determinism.** Same input, same bytes. New names come from `core.expr.uid`, never from
  `uuid4` or `random`.
- **No network code.** `tests/test_privacy.py` fails on imports such as `socket`, `urllib`,
  `http`, `requests`.
- **Messages in both languages.** New CLI messages go to `i18n/en.json` and `i18n/pt_BR.json`.
- **Docs in both languages** when behaviour visible to users changes (`docs/en`, `docs/pt-BR`, both
  READMEs).
- **A test.** Prefer extending the examples (`tools/make_examples.py`) over adding fixture files.
- **The examples still migrate with zero new problems:** `pbi-retrofit run examples/recipe.yaml --force`.

**A real report showed a gap?** Rebuild the structure that broke (never its content) in
`examples/report-hub`, the fictitious hand-made report in `tools/make_examples.py`, and add the
check to `tests/test_hub.py`. That is how the lessons of real reports stay fixed.

If you change `tools/make_examples.py`, regenerate the examples (`python tools/make_examples.py`)
and commit them; update the golden values in `tests/test_migration.py` if page sizes change.

## Writing a transformation

A transformation is a class with `name`, `describe(lang)`, `plan(project, config)` and
`apply(project, config)`. Both return a `transforms.base.Result` with `changes`, `decisions` and
`warnings`. `apply` changes the `Project` in memory; the CLI writes it.

```python
from pbi_retrofit.transforms.base import Result

class HideVisualHeaders:
    name = "hide-visual-headers"

    def describe(self, lang):
        return {"pt": "Esconde o cabeçalho dos visuais.", "en": "Hides visual headers."}[lang]

    def plan(self, project, config):
        return self.apply(project.copy(), config)

    def apply(self, project, config):
        res = Result(self.name)
        for page in project.pages:
            for v in page.visuals.values():
                if "visual" in v:
                    vco = v["visual"].setdefault("visualContainerObjects", {})
                    vco["visualHeader"] = [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}]
                    res.changes.append(f"{page.display_name}: {v['name']}")
        return res
```

Built-in transformations are listed in `transforms/base.py`. A transformation in another package
is registered in its `pyproject.toml`:

```toml
[project.entry-points."pbi_retrofit.transforms"]
hide-visual-headers = "my_package.module:HideVisualHeaders"
```

## Before a release: open in Power BI Desktop

Automated tests cannot open a report. Before tagging a version, on Windows:

1. `python tools/make_examples.py` and `pbi-retrofit run examples/recipe.yaml --force`.
2. Open `examples/template-aurora/Aurora.pbip`, `examples/template-boreal/Boreal.pbip`,
   `examples/report-sales/Sales.pbip`, `examples/report-hub/Hub.pbip` and
   `examples/out/report-sales-aurora/Sales.pbip`. No error on open.
3. In the migrated report: tabs navigate; "More filters" opens and closes the panel; slicers
   filter; the Region slicer is synced across pages; the date slicer has no fixed date; cards show
   one value each; the donut replaces the pie; the table keeps its columns.
4. Save in Desktop and run `pbi-retrofit validate` on the saved project.

## Releasing (maintainer)

Publishing uses PyPI Trusted Publishing (`.github/workflows/publish.yml`): no token lives in the
repository.

1. Run the Desktop checklist above.
2. Set the version in `pyproject.toml` and `src/pbi_retrofit/__init__.py`, date its section in
   `CHANGELOG.md`, commit and push. Wait for the tests to pass.
3. Optional: run the `publish` workflow by hand (Actions tab) to publish on TestPyPI, then
   `pipx install --index-url https://test.pypi.org/simple/ --pip-args="--extra-index-url https://pypi.org/simple/" pbi-retrofit`.
4. Create a GitHub release with tag `vX.Y.Z` (the workflow refuses a tag that differs from the
   version). The workflow tests, builds and publishes on PyPI.
