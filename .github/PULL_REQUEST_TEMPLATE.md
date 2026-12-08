## What changes / O que muda

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] No real report, and nothing from one (names, titles, fields, servers), in code, tests, docs or this description
- [ ] `pytest` passes (and, if you changed examples or PBIR output, with `PBI_RETROFIT_SCHEMAS` set: see CONTRIBUTING)
- [ ] `python tools/make_examples.py` leaves `examples/` unchanged, or the regenerated examples are committed
- [ ] New CLI messages in `i18n/en.json` and `i18n/pt_BR.json`; user-visible changes in `docs/en`, `docs/pt-BR` and `CHANGELOG.md`
- [ ] Same input, same output: new names come from `core.expr.uid`
