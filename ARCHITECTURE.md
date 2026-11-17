# Architecture

pbi-retrofit transforms Power BI reports saved as projects (PBIP with the PBIR format) on the
user's machine. The first transformation is the **layout migration**: applying a designer's
template to an existing report while keeping its queries, filters and behaviour.

The project comes from migrations already carried out with scripts. In all of them the engine was
practically the same; only the layout decisions changed from one report to another. The tool
separates the two: a generic, deterministic engine, and one decisions file per report that a
person or an AI assistant fills in.

**For whom:** BI developers and data teams who need to bring many reports to a design system
without rebuilding each one in Power BI Desktop.

**What it is not:** it does not read data, does not publish to the Power BI service and does not
need any AI to work.

## Principles

When two of these conflict, the order below decides.

1. **Privacy first.** Nothing leaves the user's machine: no network, no telemetry, no external
   service. The public repository holds only code and fictitious examples.
2. **Determinism.** The same inputs always give the same output, byte for byte. Names of new
   visuals are derived from hashes, never random, so a Git diff shows only what changed.
3. **AI is optional.** The tool is complete without AI. An assistant can help fill in the
   decisions file; the tool validates everything before running.
4. **Keep behaviour.** A migration changes how the report looks, not what it does. Every change of
   behaviour (for example a pie chart turned into a donut) is explicit and listed in the report.
5. **Bilingual and extensible.** Documentation and messages in English and Portuguese; new
   transformations are plugins that do not touch the core.

## Layers

```
  user's machine
  ┌──────────────────────────────────────────────────────────────────────┐
  │  AI integrations (optional)   SKILL.md · AGENTS.md · PROMPT.md       │
  │            │ call the CLI like any person                            │
  │  CLI                          commands · recipes · pt/en · dry-run   │
  │            │                                                         │
  │  Transformations              layout-migration · freeze-theme-colors │
  │                               clean-orphan-bookmarks · ascii-names   │
  │            │                                                         │
  │  Core                         PBIR/TMDL read & write · template tags │
  │                               aliases · validation · preview         │
  └──────────────────────────────────────────────────────────────────────┘
```

Each layer uses only the one below. The core and the transformations do not know AI exists.

| Layer | Package | Responsibility |
| --- | --- | --- |
| Core | `core/`, `template/`, `validate/`, `preview/`, `inventory.py`, `contracts.py` | Read and write PBIR and TMDL, read template tags, give visuals aliases, validate, render the wireframe |
| Transformations | `transforms/` | Each change to a report, as a plugin with `describe`, `plan` and `apply` |
| CLI | `cli.py`, `i18n/` | Commands, recipes, messages in pt and en, `--dry-run` |
| AI integrations | `integrations/` | Step-by-step and rules for assistants; they only call the CLI |

## Data contracts

Four files connect the layers. Each has a JSON Schema in `src/pbi_retrofit/schemas/` (except the
inventory, which is output only) and the tool refuses a file that does not pass. That contract is
what makes the tool independent of any AI: any model that reads and writes JSON or YAML can take
part.

| File | Written by | Read by | Lives |
| --- | --- | --- | --- |
| `template.manifest.json` | `inspect-template`, from the tags in the template | person, AI | user's machine |
| `inventory.json` | `inventory`, from the original report | person, AI | user's machine |
| `layout.yaml` | person or AI (draft written by `inventory`) | engine | user's machine |
| `recipe.yaml` | person | CLI | may go to Git (holds no report content) |

### Template manifest

The engine knows no template in advance. The user tags the template components in Power BI
Desktop, in the *Alt text* of each visual or in the name of a group, with a tag between brackets
(`[header]`, `[kpi-card]`, …). `inspect-template` reads the tags and writes the manifest: for
each role, the visual, its type and its box, plus the page grid (width, margin, gap, content top)
and warnings (a saved selection in a sample slicer, a fixed date). Untagged elements of the header
and filter bar are decoration and are copied to every page. The full list is in
[docs/en/template-tags.md](docs/en/template-tags.md).

### Inventory

Describes the original report without interpreting it: pages, visuals with type, box, fields and
aliases, filters, bookmarks, interactions and problems found (fields that do not exist in the
model, orphan bookmarks, visuals hidden behind others). With `--anonymize`, titles, texts, URLs
and field names become placeholders and the map back is written to `.retrofit/anon-map.json`.

Every visual has two aliases, computed deterministically from the report:

- readable: `chart-sales-by-month` (type + title or first field);
- neutral: `chart-3` (type + order on the page), used by anonymized inventories.

### Layout decisions

The only file that changes from one report to another. Keys in English, comments in the user's
language. Reference: [docs/en/layout.md](docs/en/layout.md).

### Recipe

Chains transformations; each step receives the result of the previous one:

```yaml
template: ./Template
report: ./MyReport
out: ./MyReport-new
steps:
  - clean-orphan-bookmarks
  - layout-migration: { layout: layout.yaml }
  - ascii-file-names
```

## Layout migration flow

Six steps. Only the third needs judgement; the others are mechanical and repeatable.

1. **Inspect the template** (`inspect-template`): read the tags, write the manifest, warn about
   what is missing or could leak into reports. Once per template.
2. **Inventory the report** (`inventory --layout`): write `inventory.json` and a layout draft.
   The draft applies heuristics: date slicers to the date position, cards to the KPI row, wide
   tables at full width, broken visuals in `drop`.
3. **Decide** (person or AI): review the draft. Tabs or two-level navigation, which slicers stay
   in the bar, the position of each chart, new titles, what is dropped.
4. **Migrate** (`migrate`): the engine writes a new project. The original is never changed.
5. **Validate** (runs after `migrate`, or `validate`): official PBIR schemas (local copy),
   fields against the semantic model, page links, bookmarks, interactions, resources and groups.
   The result is compared with the original: a problem that already existed is marked
   *inherited*, not *new*.
6. **Preview and report** (`preview`, `RETROFIT-REPORT.md`): a local wireframe of each page, and
   the changes, decisions and warnings the person must check in Power BI Desktop.

### Ways of working

The tool behaves the same in all three; only what reaches an assistant changes.

| Mode | Who does step 3 | What leaves the machine |
| --- | --- | --- |
| Local | the person, editing `layout.yaml` | nothing |
| Anonymized AI | an assistant, from `inventory --anonymize` | structure: visual types, sizes, number of fields |
| Full AI | an assistant, with the full inventory | metadata: table and field names, titles, texts, URLs |

In the AI modes, data leaves through the assistant, not through the tool.

## Rules built into the engine

Each rule fixes a problem found in the migrations carried out. They always run.

| Rule | Problem it avoids |
| --- | --- |
| Turn theme colors (`ThemeDataColor` 2+) into hex with the **old** theme palette, before the theme changes | "Color 8" of one theme is white in another and status bars disappear |
| From the original slicer keep query, mode, selection settings, saved selection, `syncGroup` and visual filters; from the template only formatting | The slicer changes behaviour or inherits a sample filter of the template |
| Ignore sample state of the template: saved selections, fixed dates | The migrated report opens filtered |
| Keep the names of data visuals | Visual interactions are lost silently |
| Keep `filterConfig` of report, page and visual, sorts and projections | Business filters and custom labels disappear |
| Keep `CustomVisual` packages and `publicCustomVisuals` while replacing resources with the template's | Custom visuals stop loading |
| Remove bookmarks of the old layout that only showed or hid visuals and that no button uses; prune references to removed visuals in the others | Bookmarks point to visuals that no longer exist |
| New bookmarks only for what the template needs (open and close "More filters"), with `applyOnlyToTargetVisuals` and `suppressData` | A layout bookmark changes the user's filters |
| File and folder names without accents (default) and fixed paths in `.pbip` and `definition.pbir` | "Required artifact is missing" when opening the `.pbip` on Windows |
| Scale table column widths to the new width | Tables with unnecessary horizontal scroll |
| Compare with the original in the validation | Blaming the migration for old problems, or hiding new ones |

Type changes that change the shape but not the data are defaults that can be turned off per
report: pie to donut, a card with several values split into several cards.

## Transformations and the plugin interface

Every transformation implements the same small interface, so it can run alone, in a recipe or as
a dry run.

```python
class Transform(Protocol):
    name: str                                                   # "layout-migration"
    def describe(self, lang: str) -> str: ...                   # text in pt or en
    def plan(self, project: Project, config: dict) -> Result: ...   # what would change, writes nothing
    def apply(self, project: Project, config: dict) -> Result: ...  # changes the project in memory
```

`Result` carries `changes`, `decisions` (to review) and `warnings`. The CLI writes the project to
the output folder only after all steps ran. Third-party plugins are found through the Python
entry point group `pbi_retrofit.transforms`.

| Transformation | What it does | Version |
| --- | --- | --- |
| `layout-migration` | Applies a designer's template to a report | v0.1 |
| `freeze-theme-colors` | Turns theme colors into hex, to change themes without changing colors | v0.1 |
| `clean-orphan-bookmarks` | Removes bookmarks that point to pages or visuals that do not exist | v0.1 |
| `ascii-file-names` | Removes accents from file and folder names and fixes the paths | v0.1 |
| `audit` | Only reports problems: broken references, overlapping or hidden visuals, slicers without labels | v0.2 |
| `theme-swap` | Changes the theme keeping semantic colors | v0.2 |
| `standardize-titles` | Standardizes titles (case, size, color) from rules | v0.3 |
| `accessibility` | Fills alt text and checks contrast and tab order | v0.3 |
| `rename-fields` | Updates the report when tables or columns are renamed in the model | later |

## Privacy and security

The guarantee can be checked in the code, not only read in the documentation.

- **No network:** a test fails if any module imports `socket`, `urllib`, `http`, `requests` or
  similar. The official PBIR schemas are read from a local copy the user cloned.
- **Never reads data:** `.pbi/cache.abf` is never opened and is excluded from the output. A test
  plants a fake cache and checks that it is not copied.
- **Original untouched:** the output always goes to another folder; the engine refuses `--out`
  equal to the source.
- **Nothing goes to Git by accident:** the `.gitignore` blocks `*.pbip`, `*.Report/`,
  `*.SemanticModel/`, `cache.abf`, `inventory.json`, `layout.yaml` and work folders; only
  `examples/` is allowed.
- **Anonymization:** `inventory --anonymize` replaces titles, texts, URLs and field names with
  placeholders and keeps a local map (`.retrofit/anon-map.json`, never shared).
- **No execution of report code:** JSON and TMDL are read as text; no DAX or M expression is
  evaluated.
- **Honest limit of the AI modes:** what an assistant reads goes to its provider. The tool does
  not control that; it offers the anonymized mode and says so in the documentation.

What a PBIP exposes even without data, and why it never goes to a public repository: servers and
paths in `expressions.tmdl` and partitions, URLs of forms and internal sites in buttons, e-mails
and people's names in text boxes, and saved filter values.

## Repository

Python 3.10+, MIT license. Dependencies: `PyYAML`; `jsonschema` and `referencing` are optional
(contract and PBIR schema validation). No dependency accesses the network.

```
pbi-retrofit/
├── README.md · README.pt-BR.md · ARCHITECTURE.md · CONTRIBUTING.md · CHANGELOG.md · LICENSE
├── src/pbi_retrofit/
│   ├── core/          # Project, Page, PBIR/TMDL read & write, aliases, expressions
│   ├── template/      # tags, manifest, grid
│   ├── transforms/    # layout_migration, freeze_theme_colors, clean_orphan_bookmarks, ascii_file_names
│   ├── validate/      # references, official schemas, comparison with the original
│   ├── preview/       # wireframe HTML
│   ├── i18n/          # en.json, pt_BR.json
│   ├── schemas/       # JSON Schemas of the contracts
│   ├── inventory.py · contracts.py · cli.py
├── integrations/      # claude/SKILL.md · agents/AGENTS.md · generic/PROMPT.md
├── docs/              # en/ and pt-BR/: template tags, layout file
├── examples/          # fictitious: template-aurora, report-sales, sales-layout.yaml, recipe.yaml
├── tools/make_examples.py
└── tests/
```

**Tests:** golden migration of the examples (page sizes, element counts), preservation
(queries, sync groups, interactions), template sample state ignored, frozen colors, bookmarks,
determinism (two runs, identical bytes), privacy (no network imports, cache never copied,
anonymized inventory), ASCII names, CLI smoke tests. Set `PBI_RETROFIT_SCHEMAS` to a local clone
of microsoft/json-schemas to also check the official schemas.

## Limits and risks

**Limits of v0.1**

- PBIR only; reports in the old format must be saved as PBIR first.
- Metadata only: no data is read or generated.
- The preview is a wireframe; the final check is always in Power BI Desktop.
- Custom visuals are repositioned and get the template's title and background, but their own
  formatting is not converted.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Microsoft changes the PBIR schema | Generated files stop opening | Pin supported schema versions, always validate, open in Desktop before each release |
| Templates very different from what is expected | The engine has nowhere to place components | Optional roles; clear errors for missing required tags |
| An AI fills the layout with visuals that do not exist | Broken migration | Layout schema check plus alias resolution before anything is written |
| A user pushes a PBIP to Git by mistake | Internal metadata exposed | Default `.gitignore`, documented in the README |

## Roadmap

- **v0.1** core, layout migration, four transformations, examples, tests, docs in en and pt.
  Exit criterion: examples migrate with zero new problems and open in Power BI Desktop.
- **v0.2** `audit` and `theme-swap`; local MCP server (stdio) exposing the commands as tools;
  PyPI release. Integrations depend on stable contracts, so they come after v0.1 is used.
- **v0.3** `standardize-titles`, `accessibility`; templates read from more than one page.
