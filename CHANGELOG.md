# Changelog

## 0.1.0 (unreleased)

- First version: `inspect-template`, `inventory` (with `--anonymize`), `migrate`, `validate`,
  `preview`, `transform`, `run`, `list-transforms`.
- Transformations: `layout-migration`, `freeze-theme-colors`, `clean-orphan-bookmarks`,
  `ascii-file-names`.
- Navigation in tabs or in two levels (groups and sub-tabs).
- JSON Schemas for the layout file, the recipe and the template manifest.
- Fictitious examples: the Aurora template and a sales report with synthetic data.
- Messages and documentation in English and Portuguese.
- Size checks: `inspect-template` warns about text boxes shorter than their font and new cards
  that show both a title and a label; `migrate` warns when replaced text no longer fits.
- Examples: text boxes of the Aurora template are tall enough for their font (filter bar is now
  120px), its KPI card hides the card label, and each synthetic customer has one segment.
- Layout draft: page names are quoted (all-digit names were read by YAML as numbers), tooltip
  pages are left out (kept unchanged) and old page/bookmark navigators go to `drop`.
- Validation says when fields were not checked because the report has no local semantic model
  (live connection).
- Migration keeps what decides how a value reads: KPI number formats, hidden titles, the old
  theme's content defaults (new transform `freeze-theme-defaults`, e.g. donut "value (percent)"
  labels from the Microsoft base theme) and report images still used by kept visuals.
- Date slicer label comes from the text box above the slicer when its header has no text.
- The report keeps its Microsoft base theme when the template has none (card image size, label
  styles and other Power BI defaults stay the same).
- Layout draft: up to 3 visuals per row with widths in proportion to the original; visible
  slicers go to the bar and the hidden ones to the extra filters panel, tall
  cards go to the rows instead of the KPI row, rows keep the original height when it is larger,
  and visuals covered by another data visual (within a few pixels) go to `drop`.
