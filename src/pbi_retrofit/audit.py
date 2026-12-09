"""Point out problems in a report without changing anything.

The easiest way to try pbi-retrofit on a report of your own: no template, no layout file. It brings
together the checks the migration already relies on (references, text that does not fit, cards that
show their title twice) and a few that only matter to whoever maintains the report (visuals outside
the page, filters hidden in slicers nobody sees, visuals covered by others).

Three levels: a *problem* is broken (a field, a link or an image that does not exist); a *warning*
is probably not what the author wanted; a *note* is worth knowing before changing the report.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .core.aliases import kind, page_aliases
from .core.expr import literal_value
from .core.fit import card_shows_title_and_label, textbox_too_short
from .core.project import Project
from .inventory import _composed, _hidden_behind, _is_hidden
from .transforms.clean_orphan_bookmarks import orphan_bookmarks
from .transforms.freeze_theme_defaults import pending
from .validate import references

LEVELS = ("problem", "warning", "note")
TEXT_SLACK = 0.85           # report a text box only when clearly too short: the estimate is rough
EDGE = 2                    # px a visual may cross the page edge before it counts


@dataclass
class Finding:
    level: str              # problem | warning | note
    code: str               # key of the message in i18n: audit.<code>
    page: str | None = None
    visual: str | None = None
    detail: dict | None = None


def _slicer_has_selection(v: dict) -> bool:
    return any("filter" in e.get("properties", {}) for e in v.get("visual", {}).get("objects", {}).get("general", []))


def _button_has_action(v: dict) -> bool:
    objects = v["visual"].get("visualContainerObjects")
    links = objects.get("visualLink") if isinstance(objects, dict) else None
    if not isinstance(links, list):
        return False
    for link in links:
        props = link.get("properties") if isinstance(link, dict) else None
        if isinstance(props, dict) and props.get("type") and literal_value(props.get("show")) not in ("false", False):
            return True
    return False


def audit(project: Project) -> list[Finding]:
    out: list[Finding] = []
    pages = {p.name: p for p in project.pages}
    names = {p.name: {n: a for a, n in page_aliases(p)[0].items()} for p in project.pages}

    def where(page_name, visual_name):
        return (pages[page_name].display_name if page_name in pages else page_name,
                names.get(page_name, {}).get(visual_name, visual_name))

    # problems: references that do not resolve
    by_display = {p.display_name: p.name for p in project.pages}
    for prob in references(project):
        page, _, visual = prob.where.partition(" / ")
        page = page.removeprefix("page ")
        if visual and page in by_display:
            visual = names[by_display[page]].get(visual, visual)
        out.append(Finding("problem", "ref", page, visual or None, {"detail": prob.detail}))

    synced_pages: dict[str, set[str]] = {}
    unsynced_slicers = []
    for p in project.pages:
        width, height = float(p.meta.get("width") or 1280), float(p.meta.get("height") or 720)
        for v in p.visuals.values():
            if "visual" not in v:
                continue
            page, alias = where(p.name, v["name"])
            short = textbox_too_short(v, TEXT_SLACK)
            if short:
                out.append(Finding("warning", "textbox", page, alias, {"need": short[0], "have": round(short[1])}))
            if card_shows_title_and_label(v):
                out.append(Finding("warning", "card_label", page, alias))
            hidden = _is_hidden(p, v)
            if kind(v) == "slicer":
                visual = v["visual"]
                roles = visual.get("query", {}).get("queryState", {})
                values = roles.get("Values", roles.get("Data", {}))
                fields = {proj["queryRef"] for proj in values.get("projections", []) if proj.get("queryRef")}
                if visual.get("syncGroup", {}).get("groupName"):
                    for field in fields:
                        synced_pages.setdefault(field, set()).add(p.name)
                elif fields:
                    unsynced_slicers.append((p.name, page, alias, fields))
            if not hidden:
                if kind(v) == "button" and not _button_has_action(v):
                    out.append(Finding("warning", "button_no_action", page, alias))
                x, y = p.absolute(v)
                w, h = v["position"].get("width", 0), v["position"].get("height", 0)
                if x < -EDGE or y < -EDGE or x + w > width + EDGE or y + h > height + EDGE:
                    out.append(Finding("warning", "outside", page, alias,
                                       {"right": round(x + w), "bottom": round(y + h),
                                        "width": round(width), "height": round(height)}))
            if kind(v) == "slicer" and hidden and _slicer_has_selection(v):
                out.append(Finding("warning", "hidden_filter", page, alias))
            if not hidden and kind(v) in ("chart", "table", "matrix", "visual") and _hidden_behind(p, v):
                out.append(Finding("note", "covered", page, alias))
        reasons = _composed(p, sorted(p.visuals.values(), key=lambda v: p.absolute(v)[1]))
        if reasons and p.meta.get("type") != "Tooltip":
            out.append(Finding("note", "composed", p.display_name, None, {"reasons": reasons}))

    for page_id, page, alias, fields in unsynced_slicers:
        synced = set().union(*(synced_pages.get(field, set()) for field in fields))
        other_pages = [p.display_name for p in project.pages if p.name != page_id and p.name in synced]
        if other_pages:
            out.append(Finding("note", "partial_sync", page, alias, {"pages": ", ".join(other_pages)}))

    broken = {f.page for f in out if f.level == "problem" and f.page}
    for name in orphan_bookmarks(project):
        label = project.bookmarks.get(name, {}).get("displayName", name)
        if f"bookmark {label}" not in broken:                 # already a problem above
            out.append(Finding("warning", "orphan", None, None, {"bookmark": label}))

    themed = {(pg.name, v["name"]) for pg, v, _, _ in pending(project)}
    if themed:
        out.append(Finding("note", "theme", None, None, {"count": len(themed)}))
    if not (project.model_dir and project.model_dir.is_dir()):
        out.append(Finding("note", "nofields"))
    order = {lv: i for i, lv in enumerate(LEVELS)}
    return sorted(out, key=lambda f: (order[f.level], f.page or "", f.code, f.visual or ""))


def as_dicts(findings: list[Finding]) -> list[dict]:
    return [{k: v for k, v in asdict(f).items() if v is not None} for f in findings]
