---
name: pbi-retrofit
description: Apply a designer's template to existing Power BI reports (PBIP/PBIR) with the local pbi-retrofit CLI, keeping queries, filters and interactions. Use when someone wants to migrate, restyle or standardize Power BI reports to a new template or design standard. Aplica o modelo de um designer a relatórios Power BI existentes.
---

# pbi-retrofit

pbi-retrofit is a local command line tool. It never uses the network and never reads report data.
Your job is step 3 of its flow: writing the **layout file** with the decisions for one report.
The tool does everything else and validates what you write.

Answer in the user's language. Pass `--lang pt` or `--lang en` to every command accordingly.

## Before you start

1. Check the tool: `pbi-retrofit --version`. If missing: `pipx install pbi-retrofit` (or
   `pip install pbi-retrofit`). Add `jsonschema` for layout validation.
2. You need two **PBIP projects saved in the PBIR format**: the template and the report. If a
   report has a single `report.json` and no `definition/pages/` folder, ask the user to save it as
   PBIR in Power BI Desktop first.
3. **Privacy.** Ask once whether you may read the report's titles and field names, or should
   work only from the anonymized inventory. If the user prefers anonymized, always add
   `--anonymize` to `inventory` and never open the report's files directly.
4. Never open `.pbi/cache.abf` or any data file. Never write into the original folders. Never
   commit PBIP projects, `inventory.json` or `layout.yaml` to a public repository.

## Flow

```bash
pbi-retrofit --lang en audit ./Report                              # 0  (what is broken, nothing changed)
pbi-retrofit --lang en inspect-template ./Template                 # 1
pbi-retrofit --lang en inventory ./Report --layout layout.yaml     # 2  (add --anonymize if asked)
# 3: you review and edit layout.yaml
pbi-retrofit --lang en migrate --template ./Template --report ./Report \
             --layout layout.yaml --out ./Report-new --dry-run     # check
pbi-retrofit --lang en migrate --template ./Template --report ./Report \
             --layout layout.yaml --out ./Report-new               # 4-5
pbi-retrofit --lang en preview ./Report-new                        # 6
```

1. If `inspect-template` reports missing required tags, explain which components must be tagged
   (see `docs/en/template-tags.md`): the user adds the tag to the *Alt text* of the visual, or to
   the group name, in Power BI Desktop, and saves.
2. Read `inventory.json` (pages, visuals with `alias`, `kind`, `box`, fields, `problems`) and the
   draft `layout.yaml`.
3. Edit `layout.yaml`. Reference visuals by the aliases in the inventory. Guidelines:
   - at most 4 slicers in `filters.main` (the template slot count); the date range slicer in
     `filters.right`; the rest in `filters.more`;
   - cards that summarize the page go to `kpis`; a card with several values is split by default;
   - charts side by side in a row should add up to width 1 (`1/2 + 1/2`, `2/3 + 1/3`); wide
     tables and matrices get a row of their own with `height: 450` or more;
   - visuals listed in `problems` (fields that do not exist) go to `drop`, and you tell the user;
   - old titles, banners and decorative shapes go to `drop`;
   - with many pages, consider `navigation: two-level` with `groups`;
   - a page drawn by hand (grids of cards, pop-ups, stacked visuals switched by bookmarks) gets
     `body: keep`: the draft proposes it; keep it unless the user wants the page rebuilt in rows.
   Run with `--dry-run` until there are no errors.
4. After `migrate`, read `RETROFIT-REPORT.md`. Report to the user: changes, decisions to review
   (for example pie to donut), warnings, and the validation line. "New problems" must be 0; if
   not, fix the layout and run again. "Inherited" problems already existed in the original.
5. Tell the user to open the new `.pbip` in Power BI Desktop and check it. The preview is only a
   wireframe.

## Do not

- Do not edit the PBIR JSON files of the output by hand to "fix" something: change the layout or
  report a bug.
- Do not invent visual aliases. Use only those in `inventory.json`.
- Do not paste report contents into other tools or services.
