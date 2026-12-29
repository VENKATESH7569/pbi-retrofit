# Changelog

## Unreleased

- Legacy reports: a localized error points to the Windows guide for saving and checking a separate
  enhanced PBIR copy (#20).

- New audit note `partial_sync`: an independent slicer whose field is synced on other pages, with the
  names of those pages (#23, by @VENKATESH7569).
- New audit warning `button_no_action`: a visible button with no action, or with its action turned
  off (#24, by @VENKATESH7569).

## 0.2.1 (2026-12-14)

Windows: a step-by-step guide, checked by CI on Windows.

- Windows guide (`docs/en/windows.md`, `docs/pt-BR/windows.md`): install without administrator
  rights, PowerShell commands, folder layout, long paths and OneDrive. CI runs its commands on
  Windows, from a folder with a space and an accent.
- Messages follow the language of the system when `--lang`, `PBI_RETROFIT_LANG` and `LANG` are not
  set (Windows does not set `LANG`).
- `python -m pbi_retrofit` (`py -m pbi_retrofit` on Windows) runs the tool when the command is not on
  PATH.

## 0.2.0 (2026-12-08)

First version on PyPI: `pipx install pbi-retrofit`.


- New command `audit`: points out problems in a report without changing anything (broken
  references; text that does not fit, one-value cards showing their name twice, visuals crossing
  the page edge, hidden slicers that still filter, orphan bookmarks; covered visuals, hand-made
  pages, content that depends on the theme). Text or `--json`; exit code 1 on problems.
- New fictitious example `examples/report-hub`, a report drawn by hand that holds every structure a
  real report broke so far; `tests/test_hub.py` keeps the layout draft and the migration of it right.
- Layout draft: slicers inside a hidden group count as hidden; buttons that switch data visuals
  through bookmarks are never taken for the old header; the old header is the band at the top of
  the page, not everything above the first chart.
- A hidden slicer header no longer wins over the visible label above the slicer.
- Text height estimate: trailing empty paragraphs are not lines, unsized runs follow their
  paragraph, field values count as short text. Multi-value cards are not reported for showing a
  title and labels.
- The apply-filters button of a migrated report always applies the slicers, even when the
  template's sample button has no action.
- Examples: filter values are written as the official schema expects (Power BI Desktop refused
  report-hub); every example and the migration of each report with each template are now checked
  against the official schemas in CI.
- `validate` and `audit` report a measure named like a column of its table or like another measure:
  Power BI Desktop refuses to open such a model. The report-hub example had one and did not open.
- Examples: DAX measures quote table names (`'Work'[Hours]`); Power BI Desktop read the bare name of
  the report-hub table as a keyword and every measure failed.

## 0.1.0 (not released; its changes ship in 0.2.0)

- First version: `inspect-template`, `inventory` (with `--anonymize`), `migrate`, `validate`,
  `preview`, `transform`, `run`, `list-transforms`.
- Transformations: `layout-migration`, `freeze-theme-colors`, `clean-orphan-bookmarks`,
  `ascii-file-names`.
- Navigation in tabs or in two levels (groups and sub-tabs).
- JSON Schemas for the layout file, the recipe and the template manifest.
- Fictitious examples: the Aurora and Boreal templates (Boreal: light header, 3 slicer slots,
  1366 px page) and a sales report with synthetic data.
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
- `body: keep` page mode for hand-made pages (card grids, pop-ups, views switched by bookmarks):
  only header, filter bar and theme change; the draft proposes it and drops the old header,
  page background and old apply-filters button.
- The text fit check of `migrate` no longer reports the report's own untouched text boxes.
- Sub-tabs (two-level navigation) shrink to fit the page instead of running off its edge.
- The report keeps its Microsoft base theme when the template has none (card image size, label
  styles and other Power BI defaults stay the same).
- Layout draft: up to 3 visuals per row with widths in proportion to the original; visible
  slicers go to the bar and the hidden ones to the extra filters panel, tall
  cards go to the rows instead of the KPI row, rows keep the original height when it is larger,
  and visuals covered by another data visual (within a few pixels) go to `drop`.
