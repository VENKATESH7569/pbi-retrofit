# pbi-retrofit for coding agents (Codex, Cursor, Copilot, Gemini CLI and others)

Copy this file to the root of the folder where you migrate reports, or point your agent to it.

## Goal

Apply a designer's template to Power BI reports saved as PBIP (PBIR format) with the local CLI
`pbi-retrofit`. The agent writes one decisions file per report (`layout.yaml`); the tool does the
migration and validates it. The tool has no network code and never reads data.

## Rules

- Ask the user whether you may read titles and field names. If not, use
  `pbi-retrofit inventory --anonymize` and do not open the report files yourself.
- Never open `.pbi/cache.abf` or other data files.
- Never write into the template or report folders. Output always goes to a new folder.
- Never commit `*.pbip`, `*.Report/`, `*.SemanticModel/`, `inventory.json` or `layout.yaml`.
- Do not hand-edit generated PBIR JSON; change `layout.yaml` and run again.
- Use only visual aliases that appear in `inventory.json`.
- Reply in the user's language and pass `--lang pt` or `--lang en`.

## Commands

```bash
pbi-retrofit audit ./Report                                         # problems, nothing changed
pbi-retrofit inspect-template ./Template                           # tags found and missing
pbi-retrofit inventory ./Report --layout layout.yaml [--anonymize] # inventory + layout draft
pbi-retrofit migrate --template ./Template --report ./Report --layout layout.yaml --out ./Report-new [--dry-run]
pbi-retrofit validate ./Report-new --original ./Report
pbi-retrofit preview ./Report-new
```

## Writing layout.yaml

Schema: `src/pbi_retrofit/schemas/layout.schema.json` (also checked by the tool).
Reference: `docs/en/layout.md`.

- `filters.main`: up to 4 slicers; `filters.right`: the date range slicer; `filters.more`: the rest.
- `kpis`: the summary cards of the page.
- `rows`: lists of `{visual, width, height}`; widths in a row add up to 1; tables get their own
  row with `height: 450` or more.
- `drop`: old titles, decorative shapes, visuals listed in `problems`.
- `body: keep`: for pages drawn by hand (grids of cards, pop-ups, stacked visuals switched by
  bookmarks). The draft proposes it; the body keeps its composition under the template header.

## Done when

- `migrate` prints `0 new problems`;
- you summarized `RETROFIT-REPORT.md` (changes, decisions, warnings) for the user;
- the user was told to open the result in Power BI Desktop.
