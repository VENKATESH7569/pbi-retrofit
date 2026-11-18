"""Describe a report (inventory.json) and draft its layout decisions (layout.yaml).

The inventory is a plain description: pages, visuals, fields, filters, bookmarks and problems found.
With anonymize=True every title, text, URL, e-mail, table and field name becomes a placeholder; the
map back to the real values stays on the user's machine.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .core.aliases import kind, label_of, page_aliases, title_of
from .core.expr import literal_value
from .core.project import Project
from .core.tmdl import data_type, has_field, read_model
from .transforms.clean_orphan_bookmarks import orphan_bookmarks, used_bookmarks

DATE_MODES = {"Between", "Relative", "Before", "After"}
URL_RE = re.compile(r"https?://\S+")
MAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


class Anonymizer:
    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.map: dict[str, str] = {}
        self.counts: dict[str, int] = {}

    def __call__(self, value, kind_: str = "text"):
        if not self.enabled or value is None or value == "":
            return value
        key = f"{kind_}:{value}"
        if key not in self.map:
            self.counts[kind_] = self.counts.get(kind_, 0) + 1
            self.map[key] = f"<{kind_}-{self.counts[kind_]}>"
        return self.map[key]

    def field(self, query_ref: str) -> str:
        if not self.enabled:
            return query_ref
        m = re.match(r"^(\w+)\((.*)\)$", query_ref)
        if m:
            return f"{m.group(1)}({self.field(m.group(2))})"
        table, _, col = query_ref.partition(".")
        return f"{self(table, 'table')}.{self(col, 'field')}" if col else self(table, "field")


def _fields(v: dict, anon: Anonymizer) -> dict:
    out = {}
    for role, r in v.get("visual", {}).get("query", {}).get("queryState", {}).items():
        out[role] = [anon.field(p.get("queryRef", "")) for p in r.get("projections", [])]
    return out


def _columns(v: dict) -> list[tuple[str, str]]:
    out = []
    for r in v.get("visual", {}).get("query", {}).get("queryState", {}).values():
        for p in r.get("projections", []):
            f = p.get("field", {})
            for k in ("Column", "Measure"):
                if k in f:
                    out.append((f[k].get("Expression", {}).get("SourceRef", {}).get("Entity"), f[k].get("Property")))
    return out


def is_date_slicer(v: dict, model: dict | None = None) -> bool:
    e = (v.get("visual", {}).get("objects", {}).get("data") or [{}])[0]
    if literal_value(e.get("properties", {}).get("mode")) in DATE_MODES:
        return True
    refs = [p.get("queryRef", "") for r in v.get("visual", {}).get("query", {}).get("queryState", {}).values()
            for p in r.get("projections", [])]
    if any(x in ref for ref in refs for x in ("Hierarquia de datas", "Date Hierarchy", ".Variation.")):
        return True
    cols = _columns(v)
    return bool(model) and len(cols) == 1 and data_type(model, *cols[0]) == "dateTime"


def broken(v: dict, model: dict) -> bool:
    """True when the visual uses a table or field that does not exist in the model."""
    return bool(model) and any(t and not has_field(model, t, c) for t, c in _columns(v))


def build(project: Project, anonymize: bool = False) -> tuple[dict, dict]:
    anon = Anonymizer(anonymize)
    orphans = orphan_bookmarks(project)
    used = used_bookmarks(project)
    inv = {"schemaVersion": "1.0", "report": anon(project.name, "report"), "anonymized": anonymize,
           "theme": {"palette": len(project.theme().get("dataColors", []))},
           "customVisuals": project.report.get("publicCustomVisuals", []),
           "pages": [], "bookmarks": [], "problems": []}
    for page in project.pages:
        readable, neutral = page_aliases(page)
        alias = {n: a for a, n in (neutral if anonymize else readable).items()}
        visuals = []
        for v in sorted(page.visuals.values(), key=lambda v: (round(page.absolute(v)[1]), page.absolute(v)[0])):
            x, y = page.absolute(v)
            pos = v["position"]
            k = kind(v)
            item = {"alias": alias[v["name"]], "name": v["name"] if not anonymize else None, "kind": k,
                    "type": v.get("visual", {}).get("visualType") if "visual" in v else "group",
                    "box": [round(x), round(y), round(pos.get("width", 0)), round(pos.get("height", 0))]}
            if v.get("isHidden"):
                item["hidden"] = True
            if v.get("parentGroupName"):
                item["group"] = alias.get(v["parentGroupName"])
            t = title_of(v) if k != "text" else None
            if t:
                item["title"] = anon(t)
            if k in ("slicer", "text", "group"):
                item["label"] = anon(label_of(v))
            f = _fields(v, anon)
            if f:
                item["fields"] = f
            if k == "slicer":
                e = (v["visual"].get("objects", {}).get("data") or [{}])[0]
                item["mode"] = literal_value(e.get("properties", {}).get("mode"))
                item["date"] = is_date_slicer(v)
                if v["visual"].get("syncGroup"):
                    item["syncGroup"] = anon(v["visual"]["syncGroup"].get("groupName"), "sync")
            if v.get("filterConfig"):
                item["filters"] = len(v["filterConfig"].get("filters", []))
            link = v.get("visual", {}).get("visualContainerObjects", {}).get("visualLink")
            if link:
                lp = link[0].get("properties", {})
                item["link"] = {"type": literal_value(lp.get("type")),
                                "target": anon(literal_value(lp.get("webUrl")), "url") or literal_value(lp.get("navigationSection"))
                                or literal_value(lp.get("bookmark"))}
            visuals.append(item)
        inv["pages"].append({"name": page.name if not anonymize else None,
                             "displayName": anon(page.display_name, "page"),
                             "hidden": page.meta.get("visibility") == "HiddenInViewMode",
                             "size": [page.meta.get("width"), page.meta.get("height")],
                             "filters": len(page.meta.get("filterConfig", {}).get("filters", [])),
                             "interactions": len(page.meta.get("visualInteractions", [])),
                             "visuals": visuals})
    for name, b in project.bookmarks.items():
        inv["bookmarks"].append({"displayName": anon(b.get("displayName", name)), "orphan": name in orphans,
                                 "used": name in used})
    model = read_model(project.model_dir) if project.model_dir else {}
    for page in project.pages:
        for v in page.visuals.values():
            if "visual" in v and broken(v, model):
                inv["problems"].append(f"page '{anon(page.display_name, 'page')}': a {v['visual']['visualType']} uses a field that does not exist")
    if orphans:
        inv["problems"].append(f"{len(orphans)} orphan bookmarks (pages or visuals that do not exist)")
    return inv, anon.map


def _hidden_behind(page, v) -> bool:
    x, y = page.absolute(v)
    w, h = v["position"].get("width", 0), v["position"].get("height", 0)
    z = v["position"].get("z", 0)
    for o in page.visuals.values():
        if o is v or "visual" not in o or o.get("isHidden"):
            continue
        ox, oy = page.absolute(o)
        ow, oh = o["position"].get("width", 0), o["position"].get("height", 0)
        t = 4  # px: hand-placed visuals rarely line up exactly
        if o["position"].get("z", 0) > z and ox <= x + t and oy <= y + t and ox + ow >= x + w - t and oy + oh >= y + h - t \
                and kind(o) in ("chart", "table", "matrix", "card", "visual"):
            return True
    return False


def draft_layout(project: Project, anonymize: bool = False, lang: str = "en") -> str:
    """A first layout.yaml, with comments, built from simple rules. A person or an AI reviews it."""
    pt = lang == "pt"
    L = []
    c = (lambda en, ptxt: ptxt if pt else en)
    L.append(c("# Layout decisions for pbi-retrofit. Review before running 'migrate'.",
               "# Decisões de layout do pbi-retrofit. Revise antes de rodar 'migrate'."))
    L.append(c("# Visuals are referenced by alias (see inventory.json) or by their name.",
               "# Os visuais são referenciados por apelido (veja o inventory.json) ou pelo nome."))
    L.append('schemaVersion: "1.0"')
    L.append("report:")
    if anonymize:
        L.append(c("  # title: the report name is kept", "  # title: o nome do relatório é mantido"))
    else:
        L.append(f"  title: {json.dumps(project.display_name, ensure_ascii=False)}")
    L.append("  navigation: tabs            # tabs | two-level")
    L.append(c("  # note: \"Footer text of the filter bar\"", "  # note: \"Texto do rodapé da barra de filtros\""))
    L.append(c("  # lastUpdate: { table: \"Refresh\", column: \"Date\", format: \"dd/MM/yyyy\", label: \"Last update: \" }",
               "  # lastUpdate: { table: \"Atualizacao\", column: \"Data\", format: \"dd/MM/yyyy\", label: \"Última atualização: \" }"))
    L.append("defaults:")
    L.append("  pieToDonut: true")
    L.append("  splitMultiCards: true")
    L.append("  kpiTitleCase: asis          # asis | upper")
    L.append("pages:")
    model = read_model(project.model_dir) if project.model_dir else {}
    for page in project.pages:
        if page.meta.get("type") == "Tooltip":
            label = "" if anonymize else f" '{page.display_name.strip()}'"
            L.append(c(f"  # tooltip page{label} is not listed: it is kept unchanged",
                       f"  # página de dica de ferramenta{label} fica fora do layout: é mantida como está"))
            continue
        readable, neutral = page_aliases(page)
        alias = {n: a for a, n in (neutral if anonymize else readable).items()}
        vs = sorted(page.visuals.values(), key=lambda v: (round(page.absolute(v)[1] / 20), page.absolute(v)[0]))
        bad = [v for v in vs if "visual" in v and broken(v, model)]
        slicers = [v for v in vs if kind(v) == "slicer" and v not in bad]
        dates = [v for v in slicers if is_date_slicer(v, model)]
        others = [v for v in slicers if not is_date_slicer(v, model)]
        others = [v for v in others if not _is_hidden(page, v)] + [v for v in others if _is_hidden(page, v)]
        shown = sum(1 for v in others if not _is_hidden(page, v))
        right = dates[0] if dates else (others.pop(4) if len(others) > 4 else None)
        n_main = min(4, shown) if shown else min(4, len(others))
        main, more = others[:n_main], others[n_main:] + dates[1:]
        composed = _composed(page, vs)
        if composed:
            name = page.name if not anonymize else f"page-{project.pages.index(page) + 1}"
            L.append(f"  - source: {json.dumps(name)}" + ("" if anonymize else f"          # {page.display_name.strip()}"))
            if page.meta.get("visibility") == "HiddenInViewMode":
                L.append(c("    tab: false                # hidden page: no tab", "    tab: false                # página oculta: sem aba"))
            elif anonymize:
                L.append(c("    # tab: the page name is kept", "    # tab: o nome da página é mantido"))
            else:
                L.append(f"    tab: {json.dumps(page.display_name.strip(), ensure_ascii=False)}")
            why = {"grid": c("many cards", "muitos cards"), "stack": c("visuals stacked and toggled", "visuais sobrepostos e alternados"),
                   "bookmarks": c("buttons that open bookmarks", "botões que abrem bookmarks")}
            L.append(c(f"    body: keep                # composed page ({', '.join(why[r] for r in composed)}): body kept as designed",
                       f"    body: keep                # tela montada ({', '.join(why[r] for r in composed)}): corpo mantido como desenhado"))
            L.append("    filters:")
            L.append(f"      main: [{', '.join(alias[v['name']] for v in main)}]")
            L.append(f"      right: {alias[right['name']] if right else 'null'}")
            L.append(f"      more: [{', '.join(alias[v['name']] for v in more)}]")
            drops = _keep_drops(page, vs, project.bookmarks)
            L.append(c("    drop:                     # old header and page background",
                       "    drop:                     # cabeçalho antigo e fundo da página"))
            if drops:
                L += [f"      - {alias[v['name']]}" for v in drops]
            else:
                L[-1] = "    drop: []"
            continue
        cards = [v for v in vs if kind(v) == "card" and not _is_header_card(page, v) and v not in bad
                 and v["position"].get("height", 0) <= KPI_MAX_HEIGHT]
        data = [v for v in vs if (kind(v) in ("chart", "table", "matrix", "visual") or kind(v) == "card" and v not in cards
                                  and not _is_header_card(page, v)) and "visual" in v and v not in bad]
        navs = [v for v in data if v["visual"].get("visualType") in NAVIGATORS]
        drop = navs + [v for v in data if v not in navs and _hidden_behind(page, v)]
        data = [v for v in data if v not in drop]
        rows, cur, cur_y = [], [], None
        for v in data:
            if kind(v) in ("table", "matrix"):
                if cur:
                    rows.append(cur)
                    cur = []
                rows.append([v])
                continue
            y = page.absolute(v)[1]
            if cur and (len(cur) == MAX_PER_ROW or cur_y is None or abs(y - cur_y) > 60):
                rows.append(cur)
                cur = []
            if not cur:
                cur_y = y
            cur.append(v)
        if cur:
            rows.append(cur)
        rows = [sorted(r, key=lambda v: page.absolute(v)[0]) for r in rows]
        rest = [v for v in vs if v not in slicers + cards + data + drop + bad]
        name = page.name if not anonymize else f"page-{project.pages.index(page) + 1}"
        L.append(f"  - source: {json.dumps(name)}" + ("" if anonymize else f"          # {page.display_name.strip()}"))
        if page.meta.get("visibility") == "HiddenInViewMode":
            L.append(c("    tab: false                # hidden page: no tab", "    tab: false                # página oculta: sem aba"))
        else:
            if anonymize:
                L.append(c("    # tab: the page name is kept", "    # tab: o nome da página é mantido"))
            else:
                L.append(f"    tab: {json.dumps(page.display_name.strip(), ensure_ascii=False)}")
        L.append("    filters:")
        L.append(f"      main: [{', '.join(alias[v['name']] for v in main)}]")
        L.append(f"      right: {alias[right['name']] if right else 'null'}")
        L.append(f"      more: [{', '.join(alias[v['name']] for v in more)}]")
        L.append(f"    kpis: [{', '.join(alias[v['name']] for v in cards)}]")
        L.append("    rows:")
        for r in rows:
            parts = []
            need = max((h for h in map(_row_height, r) if h), default=None)
            widths = _row_widths(r)
            for v, w in zip(r, widths):
                extra = f", height: {need}" if need else ""
                parts.append(f"{{ visual: {alias[v['name']]}, width: {w}{extra} }}")
            L.append(f"      - [{', '.join(parts)}]")
        if not rows:
            L[-1] = "    rows: []"
        drops = [alias[v["name"]] + (c("   # uses a field that does not exist", "   # usa campo que não existe") if v in bad
                                     else c("   # old page navigation: the tabs replace it",
                                            "   # navegação antiga: as abas substituem") if v in navs else "")
                 for v in bad + drop + rest if "visual" in v]
        L.append(c("    drop:                     # not migrated: old header, images, shapes, hidden duplicates",
                   "    drop:                     # não migram: cabeçalho antigo, imagens, formas, duplicados escondidos"))
        if drops:
            for d in drops:
                L.append(f"      - {d}")
        else:
            L[-1] = "    drop: []"
    return "\n".join(L) + "\n"


NAVIGATORS = {"pageNavigator", "bookmarkNavigator"}
GRID_CARDS = 8            # this many cards (not KPIs) means a hand-made grid of cards
STACKED = 3               # this many data visuals on top of each other means views toggled by bookmarks
BOOKMARK_BUTTONS = 4      # this many buttons opening bookmarks means pop-ups or toggled views
DECORATION = ("shape", "image")
HEADER_START = 40         # the old header band starts with elements this close to the top
HEADER_MAX = 120          # ... that are not taller than this
HEADER_ITEM = 60          # and grows with low elements that touch it


def _area(page, v):
    x, y = page.absolute(v)
    return x, y, x + v["position"].get("width", 0), y + v["position"].get("height", 0)


def _composed(page, vs) -> list[str]:
    """Why a page is hand-composed (its body should be kept as designed), or [] when it is a plain page."""
    why = []
    cards = [v for v in vs if kind(v) == "card" and not _is_header_card(page, v)]
    if len(cards) >= GRID_CARDS:
        why.append("grid")
    data = [v for v in vs if kind(v) in ("chart", "table", "matrix")]
    stacked = 0
    for v in data:
        ax0, ay0, ax1, ay1 = _area(page, v)
        a = max((ax1 - ax0) * (ay1 - ay0), 1)
        for o in data:
            if o is v:
                continue
            bx0, by0, bx1, by1 = _area(page, o)
            inter = max(0, min(ax1, bx1) - max(ax0, bx0)) * max(0, min(ay1, by1) - max(ay0, by0))
            if inter >= 0.8 * a:
                stacked += 1
                break
    if stacked >= STACKED:
        why.append("stack")
    buttons = [v for v in vs if v.get("visual", {}).get("visualType") == "actionButton"
               and '"Bookmark"' in json.dumps(v["visual"].get("visualContainerObjects", {}).get("visualLink", []))]
    if len(buttons) >= BOOKMARK_BUTTONS:
        why.append("bookmarks")
    return why


def _decorative(page, v) -> bool:
    if "visualGroup" in v:
        desc = page.descendants(v["name"])
        return bool(desc) and all("visualGroup" in d or kind(d) in DECORATION for d in desc)
    return kind(v) in DECORATION


def _is_hidden(page, v) -> bool:
    """Hidden itself or inside a hidden group (an old filter panel behind a button)."""
    seen = set()
    while v and v["name"] not in seen:
        if v.get("isHidden"):
            return True
        seen.add(v["name"])
        v = page.visuals.get(v.get("parentGroupName"))
    return False


def _toggles_data(page, v, bookmarks) -> bool:
    """A button whose bookmark shows or hides data visuals of the page (views switched by buttons)."""
    link = (v.get("visual", {}).get("visualContainerObjects", {}).get("visualLink") or [{}])[0].get("properties", {})
    if literal_value(link.get("type")) != "Bookmark":
        return False
    b = bookmarks.get(literal_value(link.get("bookmark")) or "")
    if not b:
        return False
    names = set(b.get("options", {}).get("targetVisualNames") or [])
    for sec in b.get("explorationState", {}).get("sections", {}).values():
        names |= set(sec.get("visualContainers", {})) | set(sec.get("visualContainerGroups", {}))
    for n in names:
        o = page.visuals.get(n)
        if o and any(kind(t) in ("chart", "table", "matrix", "card", "visual")
                     for t in [o] + (page.descendants(n) if "visualGroup" in o else [])):
            return True
    return False


def _keep_drops(page, vs, bookmarks) -> list:
    """For a kept body: the old header band at the top of the page, visible full-page backgrounds and
    the old apply-filters button. Hidden elements stay (pop-ups), and so do buttons that switch data
    visuals through bookmarks, even when they sit right under the header."""
    top = [v for v in vs if not v.get("parentGroupName") and not v.get("isHidden")]
    pw, ph = float(page.meta.get("width") or 1280), float(page.meta.get("height") or 720)
    backgrounds = [v for v in top if _decorative(page, v)
                   and v["position"].get("width", 0) * v["position"].get("height", 0) >= 0.8 * pw * ph]
    cands = [v for v in top if v not in backgrounds and kind(v) != "slicer" and not _toggles_data(page, v, bookmarks)]
    band = max((_area(page, v)[3] for v in cands if page.absolute(v)[1] < HEADER_START
                and v["position"].get("height", 0) <= HEADER_MAX), default=0)
    grown = True
    while grown:                      # low elements touching the band belong to it (navigators, "updated on")
        grown = False
        for v in cands:
            x0, y0, x1, y1 = _area(page, v)
            if y0 < band < y1 and y1 - y0 <= HEADER_ITEM:
                band, grown = y1, True
    header = [v for v in cands if _area(page, v)[3] <= band + 2]
    apply = [v for v in top if v not in header and "'ApplyAllSlicers'" in
             json.dumps(v.get("visual", {}).get("visualContainerObjects", {}).get("visualLink", []))]
    return backgrounds + header + apply     # the template has its own apply-filters button
KPI_MAX_HEIGHT = 150      # taller cards are panels of content: they go to the rows
CONTAINER_PAD = 48        # room the template container takes around a visual, top + bottom
DEFAULT_ROW = {"table": 450, "matrix": 450, "card": 200}


MAX_PER_ROW = 3


def _row_widths(row) -> list[str]:
    """Widths in twelfths, in proportion to the original widths, adding up to 1."""
    if len(row) == 1:
        return ["1"]
    ws = [max(v["position"].get("width", 0), 1) for v in row]
    parts = [max(1, round(w / sum(ws) * 12)) for w in ws]
    parts[parts.index(max(parts))] += 12 - sum(parts)
    out = []
    for n in parts:
        g = math.gcd(n, 12)
        out.append("1" if n == 12 else f"{n // g}/{12 // g}")
    return out


def _row_height(v) -> int | None:
    """Row height for the draft: the default, or the original height when the visual needs more."""
    default = DEFAULT_ROW.get(kind(v), 350)
    need = int(-(-(v["position"].get("height", 0) + CONTAINER_PAD) // 10) * 10)
    if need > default:
        return need
    return default if kind(v) in ("table", "matrix") else None


def _is_header_card(page, v) -> bool:
    """Cards in the old header (for example 'last update') are not KPIs."""
    return page.absolute(v)[1] < 60 and v["position"].get("height", 0) < 50


def write(project: Project, out: Path, layout_out: Path | None, anonymize: bool, lang: str,
          force: bool = False) -> dict:
    if layout_out and layout_out.exists() and not force:
        raise FileExistsError(f"{layout_out} already exists: it may hold your decisions (use --force to replace it)")
    inv, amap = build(project, anonymize)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(inv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if anonymize:
        mp = out.parent / ".retrofit" / "anon-map.json"
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps({v: k for k, v in amap.items()}, ensure_ascii=False, indent=2), encoding="utf-8")
    if layout_out:
        layout_out.write_text(draft_layout(project, anonymize, lang), encoding="utf-8")
    return inv
