# pbi-retrofit

**Apply a designer's template to existing Power BI reports, on your own machine.**
Header, tabs, filter bar, KPI cards, containers and theme change. Queries, filters, slicer
behaviour and interactions stay the same. Nothing is sent anywhere.

[Português](https://github.com/edneyroberto/pbi-retrofit/blob/main/README.pt-BR.md) · [Roadmap](https://github.com/edneyroberto/pbi-retrofit/blob/main/ROADMAP.md) · [Contributing](https://github.com/edneyroberto/pbi-retrofit/blob/main/CONTRIBUTING.md) · [Architecture](https://github.com/edneyroberto/pbi-retrofit/blob/main/ARCHITECTURE.md) · [Template tags](https://github.com/edneyroberto/pbi-retrofit/blob/main/docs/en/template-tags.md) · [Layout file](https://github.com/edneyroberto/pbi-retrofit/blob/main/docs/en/layout.md)

---

## Why

A designer delivers a new standard for your reports (the *template*). You have dozens of
reports to bring to it. Doing it by hand in Power BI Desktop means rebuilding every page and
re-checking every slicer, bookmark and interaction.

pbi-retrofit splits the work in two:

- a **generic, deterministic engine** that knows how to move a report into a template without
  breaking it;
- a short **layout file** per report, with the decisions only a person (or an AI assistant you
  choose) can make: which slicers stay in the bar, which charts share a row, what to drop.

## What stays private

- **No network.** The tool has no network code at all; a test fails if any module imports
  `socket`, `urllib`, `http` or `requests`.
- **No data.** Only metadata is read (PBIR JSON and TMDL). The data cache (`.pbi/cache.abf`) is
  never opened and never copied to the output. DAX and M are never evaluated.
- **Your original is never changed.** The output always goes to another folder.
- **Nothing goes to Git by accident.** The `.gitignore` blocks `*.pbip`, `*.Report/`,
  `*.SemanticModel/`, inventories and layout files. Only the fictitious examples are allowed.
- **AI is optional.** If you want an assistant to draft the layout file, `inventory --anonymize`
  replaces titles, texts, URLs and field names with placeholders. The map back stays in
  `.retrofit/anon-map.json` on your machine. What you paste into an assistant goes to its
  provider: that part is your choice, not the tool's.

## Install

Python 3.10 or newer. **On Windows**, next to Power BI Desktop, follow the step-by-step
[Windows guide](https://github.com/edneyroberto/pbi-retrofit/blob/main/docs/en/windows.md): Python without
administrator rights, PowerShell commands, a folder layout and the pitfalls (long paths, OneDrive).

```bash
pipx install pbi-retrofit                # or: uv tool install pbi-retrofit
pipx install "pbi-retrofit[validate]"    # with layout and official PBIR schema validation
```

The latest code, before a release: `pipx install git+https://github.com/edneyroberto/pbi-retrofit`.

From a clone: `python -m venv .venv && .venv/bin/pip install -e ".[dev]"`.

## Quick start with the examples (5 minutes)

The repository ships two fictitious templates (`examples/template-aurora`, dark header; and
`examples/template-boreal`, light header, 3 filter slots, 1366 px wide) and an old-style sales
report with synthetic data (`examples/report-sales`). Swap `template-aurora` for `template-boreal`
below to see the same report in the other design. `examples/report-hub` is a report drawn by hand
(hidden pages, pop-ups, stacked tables, a grid of cards): try `audit` and `inventory` on it.

```bash
cd examples
pbi-retrofit inspect-template template-aurora          # 1. read the template tags
pbi-retrofit inventory report-sales --layout my.yaml   # 2. describe the report, draft a layout
pbi-retrofit migrate --template template-aurora --report report-sales \
                     --layout sales-layout.yaml --out out/sales    # 3-4. migrate and validate
pbi-retrofit preview out/sales                          # 5. wireframe in out/sales/preview.html
```

Open `out/sales/Sales.pbip` in Power BI Desktop. `out/sales/RETROFIT-REPORT.md` lists every change,
every decision to review and the validation result.

## Check a report first: `audit`

No template, no layout file: point it at a report and it lists what is broken or probably wrong,
without changing anything.

```bash
pbi-retrofit audit ./MyReport            # add --json for tools, -o audit.txt to keep it
```

*Problems* are broken references (fields, links, bookmarks, images). *Warnings* are text that does
not fit, cards that show their name twice, visuals crossing the page edge, hidden slicers that still
filter, bookmarks pointing nowhere, visible buttons with missing or disabled actions. *Notes* are
worth knowing before a change: visuals covered by others, pages drawn by hand, content that depends
on the theme, independent slicers whose field is synced on other pages. The exit code is 1 when
there are problems. See [audit](https://github.com/edneyroberto/pbi-retrofit/blob/main/docs/en/audit.md).

## Your own reports

1. **Save both projects as PBIP with the PBIR format** (Power BI Desktop: *File > Save as >
   Power BI project*). For an older report, see [converting legacy reports](docs/en/windows.md#legacy-pbir).
2. **Tag the template once.** In Power BI Desktop, write a tag between brackets in the
   *Alt text* of each component (or in the name of a group): `[header]`, `[title]`,
   `[tab-active]`, `[tab]`, `[filter-bar]`, `[slicer]`, `[kpi-bg]`, `[kpi-card]`, `[container]`…
   See [template tags](https://github.com/edneyroberto/pbi-retrofit/blob/main/docs/en/template-tags.md). Untagged elements of the header and filter bar
   (logos, lines, backgrounds) are copied as they are.
3. `pbi-retrofit inspect-template ./MyTemplate` tells you what it found and what is missing.
4. `pbi-retrofit inventory ./MyReport --layout layout.yaml` writes `inventory.json` and a layout
   draft. Every visual gets a readable alias such as `chart-sales-by-region`.
5. Review `layout.yaml` ([reference](https://github.com/edneyroberto/pbi-retrofit/blob/main/docs/en/layout.md)), then run `migrate`.
6. Open the result in Power BI Desktop and check it. The preview is only a wireframe.

## Commands

| Command | What it does |
| --- | --- |
| `inspect-template TEMPLATE` | Reads the tags and writes `template.manifest.json` |
| `inventory REPORT [--layout FILE] [--anonymize]` | Describes the report and drafts the layout file |
| `migrate --template --report --layout --out` | Applies the template, writes `RETROFIT-REPORT.md` and validates |
| `audit REPORT [--json] [-o FILE]` | Points out problems without changing anything |
| `validate PATH [--original] [--schemas]` | References (fields, resources, links, bookmarks, interactions) and, optionally, the official schemas |
| `preview PATH [--page NAME]` | Wireframe HTML of the pages |
| `transform NAME --report --out` | Runs one transformation on its own |
| `run recipe.yaml` | Runs a chain of transformations |
| `list-transforms` | Lists the transformations, including plugins |

Global options: `--lang pt|en` (default: `PBI_RETROFIT_LANG`, `LANG`, then the language of the system), `--version`. `migrate` and `transform`
accept `--dry-run` and refuse to replace a non-empty output folder without `--force`.

**Official schemas.** `validate --schemas DIR` checks every file against a local copy of
[microsoft/json-schemas](https://github.com/microsoft/json-schemas) (MIT). Clone it once; the
tool never downloads anything.

## Transformations

| Name | What it does |
| --- | --- |
| `layout-migration` | Applies a designer's template to a report |
| `freeze-theme-colors` | Turns theme color references into hex, so a theme change does not change colors |
| `freeze-theme-defaults` | Writes the theme's content defaults (label styles, display units) into the visuals, so a theme change does not change what they show |
| `clean-orphan-bookmarks` | Removes bookmarks that point to pages or visuals that no longer exist |
| `ascii-file-names` | Removes accents from file and folder names and fixes the paths in `.pbip` and `definition.pbir` |

New transformations are Python plugins registered in the entry point group
`pbi_retrofit.transforms`. See [CONTRIBUTING](https://github.com/edneyroberto/pbi-retrofit/blob/main/CONTRIBUTING.md).

## Using an AI assistant

The tool works fully without AI. If you want help writing the layout file:

- **Claude** (Claude Code, Claude desktop with skills): [integrations/claude/SKILL.md](https://github.com/edneyroberto/pbi-retrofit/blob/main/integrations/claude/SKILL.md)
- **Codex, Cursor and other coding agents**: [integrations/agents/AGENTS.md](https://github.com/edneyroberto/pbi-retrofit/blob/main/integrations/agents/AGENTS.md)
- **Any chat assistant** (ChatGPT, Gemini, Copilot…): [integrations/generic/PROMPT.md](https://github.com/edneyroberto/pbi-retrofit/blob/main/integrations/generic/PROMPT.md)

All of them follow the same rule: the assistant writes the layout file, the tool validates and
runs it.

## Limits

- PBIR only. Reports in the old format (a single `report.json`) must be saved as PBIR first.
- The template is read from one page: the first page that has tags.
- Custom visuals are moved and get the template's title and background, but their own formatting
  is not converted.
- The preview is a wireframe, not the real rendering. Always check the result in Power BI Desktop.

## Contributors

Thank you to everyone who helps pbi-retrofit grow:

- [@VENKATESH7569](https://github.com/VENKATESH7569): audit checks for slicers synced on some pages
  only ([#23](https://github.com/edneyroberto/pbi-retrofit/pull/23)) and for buttons without an action ([#24](https://github.com/edneyroberto/pbi-retrofit/pull/24)).

Want to help? Pick an item in the [roadmap](https://github.com/edneyroberto/pbi-retrofit/blob/main/ROADMAP.md) and read
[CONTRIBUTING](https://github.com/edneyroberto/pbi-retrofit/blob/main/CONTRIBUTING.md).

## License

[MIT](https://github.com/edneyroberto/pbi-retrofit/blob/main/LICENSE). Power BI is a trademark of Microsoft; this project is not affiliated with Microsoft.
