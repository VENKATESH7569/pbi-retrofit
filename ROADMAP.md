# Roadmap

[Português](ROADMAP.pt-BR.md)

Where pbi-retrofit is going and where help is welcome. Items move as real reports teach us
something; the order inside each section is the order we would do them in. To pick one up, open an
issue (or comment on the existing one) so two people do not build the same thing.

## Now: 0.2 (unreleased)

Done: `audit`, `body: keep` for pages drawn by hand, the Boreal template, the hand-made example
`examples/report-hub`, official schema checks of every example in CI.

Before tagging 0.2.0:

- [ ] Open `Hub.pbip` and `Boreal.pbip` in Power BI Desktop and run the checklist in
      [CONTRIBUTING](CONTRIBUTING.md#before-a-release-open-in-power-bi-desktop).
- [ ] Publish on PyPI, so `pipx install pbi-retrofit` works (today: install from GitHub).

## Next: 0.3, make the first migration easier

- [ ] **Windows guide.** Power BI Desktop runs on Windows: a step-by-step for installing and
      running there, folder layout and recipes included.
- [ ] **Restyle kept bodies (optional).** With `body: keep`, cards, buttons and shapes keep the old
      look. An opt-in `restyle: true` would give them the template's fonts, colors and corners
      while keeping positions.
- [ ] **Better layout draft.**
  - propose `lastUpdate` when the old header has an "updated on" card or text box;
  - recognize pages that are translations of each other (same visuals, other language) and
    propose `navigation: two-level` with one group per language;
  - offer a short explanation of every decision in the draft (why a visual was dropped, why a
    page is kept as designed).
- [ ] **One-shot `convert`** for simple reports: draft the layout, migrate, and stop to ask for a
      review only when the draft is unsure.
- [ ] **Calibrate text sizes** in `core/fit.py` against more Power BI Desktop exports.

## Later: 0.4 and beyond

- [ ] **`theme-swap`**: change only the theme of a report (colors and content defaults frozen
      first), without a template layout.
- [ ] **Local MCP server**, so an AI assistant can call `audit`, `inventory` and `migrate` as
      tools, still without any network access.
- [ ] **More `audit` checks**: hidden pages nobody can reach, buttons with no action, visuals
      without alt text, text with low contrast against its background, slicers synced on some
      pages and not on others.
- [ ] **HTML audit report** to share with a team.
- [ ] **Templates with several page layouts** (for example one for dashboards, one for detail
      tables), chosen per page in the layout file.
- [ ] **Custom visuals**: convert the formatting of the most common ones.
- [ ] **Reports in the old format** (single `report.json`): guide or converter to PBIR.

## Good first contributions

- A new `audit` check, with a test on a copy of an example ([audit](docs/en/audit.md) lists the
  current ones; `tests/test_audit.py` shows how to test one).
- A third example template with a different structure (for example tabs on the left).
- Messages and docs in another language (`src/pbi_retrofit/i18n/`, `docs/`).
- A structure from a real report that the tool handles badly, rebuilt with fictitious data in
  `examples/report-hub` (see [CONTRIBUTING](CONTRIBUTING.md)). Never the report itself.

## Will not do

- Read or send data. The tool works on metadata only and never connects to the network.
- Publish to the Power BI service. The output is a PBIP folder you open and publish yourself.
- Require an AI. Assistants can help write the layout file; the tool runs without them.
