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
