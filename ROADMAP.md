# Roadmap

[Português](ROADMAP.pt-BR.md)

Where pbi-retrofit is going and where help is welcome. Items move as real reports teach us
something; the order inside each section is the order we would do them in. Every item has an issue:
comment on it before starting, so two people do not build the same thing. Ideas that are not here
are welcome as [new issues](https://github.com/edneyroberto/pbi-retrofit/issues/new/choose).

## Done: 0.2.0 (on PyPI since 2026-12-08)

In it: `audit`, `body: keep` for pages drawn by hand, the Boreal template, the hand-made example
`examples/report-hub`, official schema checks of every example in CI.

Release checks:

- [x] Open `Hub.pbip` and `Boreal.pbip` in Power BI Desktop and run the checklist in
      [CONTRIBUTING](CONTRIBUTING.md#before-a-release-open-in-power-bi-desktop) ([#1](https://github.com/edneyroberto/pbi-retrofit/issues/1)).
      Desktop refused the example model twice (a measure named like a column; a bare table name
      DAX reads as a keyword); `validate` and the tests now catch both.
- [x] Publish on PyPI, so `pipx install pbi-retrofit` works ([#2](https://github.com/edneyroberto/pbi-retrofit/issues/2)).

## Next: 0.3, make the first migration easier

- [x] **Windows guide.** Power BI Desktop runs on Windows: a step-by-step for installing and
      running there, folder layout and recipes included ([#3](https://github.com/edneyroberto/pbi-retrofit/issues/3)).
      [docs/en/windows.md](docs/en/windows.md); a CI job runs its commands on Windows. Still welcome:
      someone following it from a fresh Windows, installer included.
- [ ] **Restyle kept bodies (optional).** With `body: keep`, cards, buttons and shapes keep the old
      look. An opt-in `restyle: true` would give them the template's fonts, colors and corners
      while keeping positions ([#4](https://github.com/edneyroberto/pbi-retrofit/issues/4)).
- [ ] **Better layout draft.**
  - propose `lastUpdate` when the old header has an "updated on" card or text box ([#5](https://github.com/edneyroberto/pbi-retrofit/issues/5));
  - recognize pages that are translations of each other (same visuals, other language) and
    propose `navigation: two-level` with one group per language ([#6](https://github.com/edneyroberto/pbi-retrofit/issues/6));
  - offer a short explanation of every decision in the draft (why a visual was dropped, why a
    page is kept as designed) ([#7](https://github.com/edneyroberto/pbi-retrofit/issues/7)).
- [ ] **One-shot `convert`** for simple reports: draft the layout, migrate, and stop to ask for a
      review only when the draft is unsure ([#8](https://github.com/edneyroberto/pbi-retrofit/issues/8)).
- [ ] **Calibrate text sizes** in `core/fit.py` against more Power BI Desktop exports ([#9](https://github.com/edneyroberto/pbi-retrofit/issues/9)).

## Later: 0.4 and beyond

- [ ] **`theme-swap`**: change only the theme of a report (colors and content defaults frozen
      first), without a template layout ([#10](https://github.com/edneyroberto/pbi-retrofit/issues/10)).
- [ ] **Local MCP server**, so an AI assistant can call `audit`, `inventory` and `migrate` as
      tools, still without any network access ([#11](https://github.com/edneyroberto/pbi-retrofit/issues/11)).
- [ ] **More `audit` checks**: hidden pages nobody can reach, buttons with no action, visuals
      without alt text, text with low contrast against its background, slicers synced on some
      pages and not on others ([#12](https://github.com/edneyroberto/pbi-retrofit/issues/12), [#13](https://github.com/edneyroberto/pbi-retrofit/issues/13), [#14](https://github.com/edneyroberto/pbi-retrofit/issues/14), [#15](https://github.com/edneyroberto/pbi-retrofit/issues/15), [#16](https://github.com/edneyroberto/pbi-retrofit/issues/16)).
- [ ] **HTML audit report** to share with a team ([#17](https://github.com/edneyroberto/pbi-retrofit/issues/17)).
- [ ] **Templates with several page layouts** (for example one for dashboards, one for detail
      tables), chosen per page in the layout file ([#18](https://github.com/edneyroberto/pbi-retrofit/issues/18)).
- [ ] **Custom visuals**: convert the formatting of the most common ones ([#19](https://github.com/edneyroberto/pbi-retrofit/issues/19)).
- [ ] **Reports in the old format** (single `report.json`): guide or converter to PBIR ([#20](https://github.com/edneyroberto/pbi-retrofit/issues/20)).

## Good first contributions

- A new `audit` check, with a test on a copy of an example ([audit](docs/en/audit.md) lists the
  current ones; `tests/test_audit.py` shows how to test one): [#12](https://github.com/edneyroberto/pbi-retrofit/issues/12), [#13](https://github.com/edneyroberto/pbi-retrofit/issues/13), [#14](https://github.com/edneyroberto/pbi-retrofit/issues/14), [#16](https://github.com/edneyroberto/pbi-retrofit/issues/16).
- A third example template with a different structure (for example tabs on the left) ([#21](https://github.com/edneyroberto/pbi-retrofit/issues/21)).
- Messages and docs in another language (`src/pbi_retrofit/i18n/`, `docs/`) ([#22](https://github.com/edneyroberto/pbi-retrofit/issues/22)).
- A structure from a real report that the tool handles badly, rebuilt with fictitious data in
  `examples/report-hub` (see [CONTRIBUTING](CONTRIBUTING.md)). Never the report itself.

## Will not do

- Read or send data. The tool works on metadata only and never connects to the network.
- Publish to the Power BI service. The output is a PBIP folder you open and publish yourself.
- Require an AI. Assistants can help write the layout file; the tool runs without them.
