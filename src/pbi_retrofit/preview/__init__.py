"""Wireframe preview of a project as one local HTML file. It is not the real Power BI rendering."""
from __future__ import annotations

import base64
import html
import mimetypes

from ..core.expr import color_value, literal_value
from ..core.project import Project


def _img(project: Project, name: str) -> str:
    for p in (project.report_dir / "StaticResources").rglob(name):
        mime = mimetypes.guess_type(p.name)[0] or "image/png"
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
    return ""


_PALETTE: list[str] = []


def _color(val) -> str | None:
    """Hex of a color property, resolving theme colors (0 = background, 1 = foreground, 2+ = palette)."""
    c = color_value(val)
    if c:
        return c
    try:
        tdc = val["solid"]["color"]["expr"]["ThemeDataColor"]
    except (KeyError, TypeError):
        return None
    cid = tdc.get("ColorId", 0)
    if cid == 0:
        return "#FFFFFF"
    if cid == 1:
        return "#252423"
    return _PALETTE[cid - 2] if cid - 2 < len(_PALETTE) else "#888888"


def _prop(objs: dict, key: str, prop: str, sel: str | None = None):
    for e in objs.get(key, []):
        if e.get("selector", {}).get("id") in (sel, None) and prop in e.get("properties", {}):
            val = e["properties"][prop]
            return _color(val) or literal_value(val)
    return None


def render(project: Project, pages: list[str] | None = None) -> str:
    _PALETTE[:] = project.theme().get("dataColors", [])
    blocks = []
    for page in project.pages:
        if pages and page.display_name not in pages and page.name not in pages:
            continue
        bg = _prop(page.meta.get("objects", {}), "background", "color") or "#fff"
        vs = page.visuals

        def hidden(v):
            if v.get("isHidden"):
                return True
            p = v.get("parentGroupName")
            return hidden(vs[p]) if p in vs else False

        def zkey(v):
            chain, c = [], v
            while c:
                chain.insert(0, c["position"].get("z", 0))
                c = vs.get(c.get("parentGroupName"))
            return chain

        els = []
        for v in sorted(vs.values(), key=zkey):
            if "visual" not in v or hidden(v):
                continue
            x, y = page.absolute(v)
            w, h = v["position"].get("width", 0), v["position"].get("height", 0)
            vis = v["visual"]
            t = vis.get("visualType", "")
            o = vis.get("objects", {})
            vco = vis.get("visualContainerObjects", {})
            tp = (vco.get("title") or [{}])[0].get("properties", {})
            title = literal_value(tp.get("text")) if literal_value(tp.get("show")) != "false" else None
            st = f"left:{x}px;top:{y}px;width:{w}px;height:{h}px;"
            inner = ""
            if t in ("shape", "basicShape"):
                fc = _prop(o, "fill", "fillColor", "default") or "transparent"
                r = str(_prop(o, "shape", "roundEdge") or "0").rstrip("LD")
                st += f"background:{fc};border-radius:{r}px;"
            elif t == "image":
                try:
                    n = o["general"][0]["properties"]["imageUrl"]["expr"]["ResourcePackageItem"]["ItemName"]
                    inner = f'<img src="{_img(project, n)}" style="width:100%;height:100%;object-fit:contain">'
                except (KeyError, IndexError):
                    pass
            elif t == "actionButton":
                fc = _prop(o, "fill", "fillColor", "default")
                txt = _prop(o, "text", "text", "default") or ""
                col = _prop(o, "text", "fontColor", "default") or "#333"
                st += f"background:{fc or 'transparent'};color:{col};border-radius:8px;display:flex;align-items:center;justify-content:center;font-size:12px;text-align:center;"
                inner = html.escape(str(txt))
            elif t == "textbox":
                if title:
                    inner = f'<div style="font-size:16px;font-weight:bold;color:{_color(tp.get("fontColor")) or "#333"}">{html.escape(str(title))}</div>'
                for para in (o.get("general") or [{}])[0].get("properties", {}).get("paragraphs", []):
                    runs = "".join(html.escape(r["value"]) if isinstance(r.get("value"), str) else "<b>&lt;value&gt;</b>"
                                   for r in para.get("textRuns", []))
                    fs = (para.get("textRuns") or [{}])[0].get("textStyle", {}).get("fontSize", "10pt")
                    fc = (para.get("textRuns") or [{}])[0].get("textStyle", {}).get("color", "#555")
                    inner += f'<div style="font-size:{fs};color:{fc}">{runs}</div>'
            elif t == "slicer":
                hdr = _prop(o, "header", "text") or "" if _prop(o, "header", "show") != "false" else ""
                mode = _prop(o, "data", "mode")
                inner = (f'<div class="h">{html.escape(str(hdr))}</div>'
                         f'<div class="dd">{"[ date range ]" if mode in ("Between", "Relative") else "All ▾"}</div>')
                st += "background:#fff;"
            else:
                fields = [p.get("queryRef", "") for r in vis.get("query", {}).get("queryState", {}).values()
                          for p in r.get("projections", [])]
                if t in ("cardVisual", "card"):
                    inner = f'<div class="h">{html.escape(str(title or ""))}</div><div class="kpi">123</div>'
                else:
                    inner = (f'<div class="h">{html.escape(str(title or ""))}</div><div class="ph">{t}<br>'
                             f'<small>{html.escape(", ".join(fields)[:160])}</small></div>')
            els.append(f'<div class="v" style="{st}">{inner}</div>')
        blocks.append(f'<h2>{html.escape(page.display_name)}</h2>'
                      f'<div class="pg" style="width:{page.meta.get("width")}px;height:{page.meta.get("height")}px;background:{bg}">'
                      + "".join(els) + "</div>")
    css = ("body{font-family:Segoe UI,Arial,sans-serif;margin:16px;background:#8a8f98}h2{color:#fff}"
           ".pg{position:relative;overflow:hidden;margin-bottom:32px}.v{position:absolute;box-sizing:border-box;overflow:hidden}"
           ".h{font-size:14px;color:#555}.dd{border:1px solid #bbb;padding:4px 6px;font-size:11px;margin-top:6px;color:#555}"
           ".kpi{font-size:28px;font-weight:bold;color:#555;text-align:right}"
           ".ph{margin-top:8px;height:calc(100% - 40px);background:repeating-linear-gradient(45deg,#eef1f6,#eef1f6 10px,#f7f9fc 10px,#f7f9fc 20px);"
           "border:1px dashed #b8c2d6;color:#3a4a6a;font-size:12px;padding:8px;overflow:hidden}")
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(project.name)} - preview</title>'
            f"<style>{css}</style></head><body>" + "".join(blocks) + "</body></html>")
