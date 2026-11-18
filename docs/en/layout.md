# The layout file

The layout file holds the decisions for one report: which page goes to which tab, which slicers
stay in the bar, which visuals become KPI cards and how charts and tables are arranged in rows.
It is YAML (or JSON) and is checked against
[`layout.schema.json`](../../src/pbi_retrofit/schemas/layout.schema.json) before anything runs.

`pbi-retrofit inventory REPORT --layout layout.yaml` writes a draft. Start from it.

## Referring to pages and visuals

- **Pages**: page name, display name (`Overview`) or position (`page-2`).
- **Visuals**: any of
  - the readable alias from the inventory: `chart-sales-by-month`, `slicer-region`;
  - the neutral alias (type and order on the page, top to bottom): `chart-3`, `slicer-1`.
    Anonymized inventories use these;
  - the visual name (20 hexadecimal characters).

An unknown reference stops the migration with a clear message; nothing is written.

## Complete example

```yaml
schemaVersion: "1.0"
report:
  title: "Sales"                 # text of the [title] box
  navigation: tabs               # tabs | two-level
  note: "Synthetic data."        # text of the [note] box (pages can override)
  lastUpdate:                    # value of the [last-update] box
    table: Sales
    column: OrderDate            # or  measure: "Last Refresh"
    aggregation: max             # max | min (columns only)
    format: "dd/MM/yyyy"
    label: "Last order: "
defaults:
  pieToDonut: true               # pie charts become donuts
  splitMultiCards: true          # a card with 3 values becomes 3 KPI cards
  kpiTitleCase: asis             # asis | upper
  moreFiltersPerRow: 6           # slicers per row in the extra filters panel
grid:                            # optional: override what the template defines
  margin: 24
  gap: 24
pages:
  - source: Overview
    tab: "Overview"              # tab text; false = page without a tab
    filters:
      main: [slicer-region, slicer-channel, slicer-category, slicer-segment]
      right: slicer-order-date   # goes to the [slicer-date] position
      more: [slicer-product, slicer-customer]   # extra filters panel
    kpis:
      - card-total-sales                         # split into one card per value
      - { visual: card-units-sold, title: "Units" }
    rows:
      - [{ visual: chart-sales-by-month, width: 2/3 }, { visual: chart-sales-by-channel, width: 1/3 }]
      - [{ visual: table-top-products, width: 1, height: 450, title: "Best sellers" }]
    drop: [text-sales-overview, shape-7773b2]    # old header elements
```

## Keys

### `report`

| Key | Meaning |
| --- | --- |
| `title` | Text of the `[title]` box |
| `navigation` | `tabs` (one tab per page) or `two-level` (tabs for groups, sub-tabs for pages) |
| `groups` | With `two-level`: `[{label, pages: [page or {source, label}]}]` |
| `note` | Text of the `[note]` box |
| `lastUpdate` | `{table, column \| measure, aggregation, format, label, suffix}` |
| `tabWidth`, `tabsRight`, `tabsAlign` | Tab width, right edge of the last tab, `right` or `left` alignment |
| `subtabs` | `{width, height}` of the sub-tabs (two-level navigation) |

### `pages[]`

| Key | Meaning |
| --- | --- |
| `source` | The page in the original report |
| `tab` | Tab text, or `false` for a page reached only by links |
| `note` | Overrides `report.note` on this page |
| `body` | `rows` (default): KPI row and rows of charts. `keep`: the body keeps its original composition (see below) |
| `filters.main` | Slicers spread across the template slicer area, left to right |
| `filters.right` | The slicer placed where the template has `[slicer-date]`. A list slicer is also accepted |
| `filters.more` | Slicers placed in the extra filters panel, opened by `[more-filters]` |
| `kpis` | Cards placed in the KPI row. Items: a reference, or `{visual, title, titles, split}` |
| `rows` | List of rows. Each row is a list of `{visual, width, height, title, as, note}` |
| `drop` | Visuals that are intentionally left out (silences the warning) |

Row items:

- `width`: a fraction of the row, `1/2`, `2/3`, `0.25`. Default: equal parts.
- `height`: in pixels. Default: 350 for charts, 450 for tables and matrices. The row takes the
  tallest item.
- `title`: replaces the visual title.
- `as`: `donut` or `pie`, to override `pieToDonut` for one chart.
- `note`: `false` to leave out the `[table-note]` under a table.

## Hand-made pages (`body: keep`)

Some pages are drawn by hand rather than laid out in rows: a grid of cards with text boxes as labels, a flow of
status cards with buttons that open pop-ups, several tables stacked in one place and switched by
bookmarks. Moving them into rows would break them. With `body: keep` the template changes the
header, tabs, filter bar and theme, and the body below keeps its composition: positions, hidden
pop-ups, buttons and bookmarks keep working. The body is moved under the filter bar and fitted to
the template width (it grows at most 1.25 times, for example when an old side panel of slicers went
to the filter bar). `kpis` and `rows` are ignored; `drop` lists the old header and background.

The layout draft proposes `body: keep` when a page has many cards that are not KPIs, data visuals
stacked on top of each other, or several buttons that open bookmarks.

## What happens to visuals not listed

Pages not listed in `pages` are kept unchanged (a warning says so). On a listed page, a **data
visual** (chart, table, card, slicer) that is neither placed nor in `drop` is removed **with a
warning**, so nothing disappears silently. Shapes, images and text boxes of the old layout are
removed without a warning.

## What is always kept

Queries, sorts, filters of the report, page and visual (`filterConfig`), slicer mode, selection
settings, saved selection, sync groups, visual interactions between kept visuals, custom visual
packages, and the names of the data visuals. Bookmarks that only showed or hid parts of the old
layout, and that no button uses any more, are removed and listed in `RETROFIT-REPORT.md`.

The template decides how things look; the report keeps what decides how a value reads: the
number format of KPI cards (display units, decimals), titles that were hidden (unless the layout
gives a `title`), content defaults of the old theme such as "value (percent)" labels on donuts,
and images of the report that a kept visual still uses (icons in a card). When the template was
saved without a Microsoft base theme, the report keeps its own, so Power BI's defaults stay the
same.
