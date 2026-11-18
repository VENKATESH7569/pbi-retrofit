# Template tags

pbi-retrofit does not know any template in advance. You tell it which element is which by
writing a **tag between brackets**:

- for a visual (text box, button, shape, slicer, card, chart, table): *Format > General >
  Alt text*, for example `[kpi-card]`;
- for a group: its name in the *Selection* pane, for example `Header [header]`.

The template is read from **one page**: the first page that has tags. Run
`pbi-retrofit inspect-template ./MyTemplate` to see what was found.

## Tags

| Tag | Element | Required | What the engine does with it |
| --- | --- | --- | --- |
| `[header]` | group with the header | yes | copied to every page with all its untagged children (logo, lines, background) |
| `[title]` | text box inside the header | yes | gets the report title (`report.title` in the layout); keeps its font |
| `[tab-active]` | page button, active state | yes¹ | one copy per tab, with a page link; used for the current page |
| `[tab]` | page button, inactive state | yes¹ | same, for the other pages. Tag every sample tab: they are replaced, not copied |
| `[filter-bar]` | group with the filter bar | yes | copied with its untagged children (background, separators) |
| `[slicer]` | list slicer inside the bar | yes | its formatting is applied to the report slicers; its position and the positions of the other `[slicer]` elements define the slicer area |
| `[slicer-date]` | date slicer | no | position and formatting of the "right" filter (`filters.right`), usually a date range |
| `[slicer-date-label]` | text box above the date slicer | no | gets the label of the right filter |
| `[more-filters]` | button "more filters" | no | opens the extra filters panel (bookmarks are created) |
| `[less-filters]` | button "fewer filters" | no | closes the panel; if missing, `[more-filters]` is reused |
| `[more-filters-panel]` | group with the extra filters | no | hidden panel; grows to fit the extra slicers. A `[slicer]` inside it is the sample for those slicers |
| `[apply-filters]` | "apply all slicers" button | no | copied as is |
| `[note]` | text box in the filter bar | no | gets `report.note` or the page `note` |
| `[last-update]` | text box in the filter bar | no | gets a "last update" value from `report.lastUpdate` |
| `[kpi-bg]` | background shape of a KPI card | yes | one per KPI; the space between two `[kpi-bg]` side by side is the grid gap |
| `[kpi-card]` | KPI card (card or new card) | yes | one per KPI value, placed over its background with the same padding |
| `[container]` | background of charts and tables (shape or group) | yes | one per chart or table; groups are copied with their decorations |
| `[chart]` | sample chart inside a container | no | axis, label and legend style, background, border and title style copied to charts; its padding inside the container is reused |
| `[table]` | sample table inside a container | no | header, values, grid and totals style copied to tables and matrices |
| `[table-note]` | text box under the sample table | no | copied under every table (turn it off per table with `note: false`) |
| `[drop]` | anything | no | never copied (sample texts, instructions for the designer) |

¹ At least one of `[tab-active]` or `[tab]`.

## Grid

The engine reads the grid from the template:

- **page width**: the template page width;
- **margin**: the smallest x of the `[container]` and `[kpi-bg]` elements;
- **gap**: the horizontal space between two `[kpi-bg]` side by side;
- **content top**: the top of the first `[kpi-bg]` or `[container]`.

A visual that takes a fraction `f` of a row is `f × (full width + gap) − gap` wide, where
`full width = page width − 2 × margin`. You can override margin and gap in the layout file
(`grid:`).

## Good to know

- **Sample state is ignored.** A saved selection in a sample slicer, or a fixed start date in the
  sample date slicer, is never copied. `inspect-template` warns about it.
- **Leave room for the text.** Power BI shows a scroll bar and cuts the text when a text box is
  shorter than its font needs (about 34px for 9pt, 38px for 11pt, 50px for 18pt on one line).
  A new card that shows both the visual title and its own label pushes the value out of the box:
  turn one of them off. `inspect-template` warns about both, and `migrate` warns when the report's
  words (a long title, for example) no longer fit the template's text box.
- **Theme colors.** The template theme replaces the report theme. Before that, colors of the
  report that point to the old theme are turned into hex so they do not change.
- **Links in decorative buttons** that point to template pages or bookmarks are removed.
- **Images** in the header (logos) come from the template's `StaticResources`, which replace the
  report's. Custom visual packages of the report are kept.
- Two complete tagged templates are in `examples/template-aurora` and `examples/template-boreal`.
