# Prompt for chat assistants (ChatGPT, Gemini, Copilot, Claude.ai…)

Use this when the assistant cannot run commands. You run `pbi-retrofit` yourself and paste the
files. Recommended: paste the **anonymized** inventory, so titles, texts, URLs and field names do
not leave your machine:

```bash
pbi-retrofit inspect-template ./Template -o template.manifest.json
pbi-retrofit inventory ./Report --anonymize -o inventory.json --layout layout.yaml
```

Read the files before pasting them. Then send the prompt below with the three files.

*Português: o mesmo prompt funciona em português; peça a resposta em português.*

---

````text
You help me migrate a Power BI report to a designer's template with the tool pbi-retrofit.
I will paste three files:
1. template.manifest.json: the components found in the template and its grid;
2. inventory.json: the pages and visuals of the report, each with an "alias", "kind" and "box";
3. layout.yaml: a draft of the decisions file written by the tool.

Return only a corrected layout.yaml, in a single code block, following these rules:
- Reference visuals only by aliases that exist in inventory.json. Never invent one.
- Keep "schemaVersion", "report" and "defaults" unless I ask otherwise.
- For each page: at most 4 slicers in filters.main; the date range slicer in filters.right;
  other slicers in filters.more.
- Summary cards go to kpis. A card with several values is split automatically.
- rows is a list of rows; each row is a list of {visual, width, height}. Widths in a row add up
  to 1 (for example 1/2 + 1/2 or 2/3 + 1/3). Tables and matrices get a row of their own with
  height 450 or more. Charts default to height 350.
- Old titles, banners, decorative shapes and visuals listed in "problems" go to drop.
- Allowed keys only: pages[].source, tab, note, filters.main, filters.right, filters.more, kpis,
  rows, drop; row items: visual, width, height, title, as (donut|pie), note (true|false).
After the code block, list in up to 5 bullets the decisions I should review.
````

---

Save the answer as `layout.yaml` and run:

```bash
pbi-retrofit migrate --template ./Template --report ./Report --layout layout.yaml --out ./Report-new
```

The tool checks the file before writing anything. If it reports an error, paste the error back to
the assistant.
