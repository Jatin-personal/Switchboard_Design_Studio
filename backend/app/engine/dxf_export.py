"""DXF export via ezdxf (GA front view and SLD), generated from the design model.

Prototype fidelity: geometry and layer structure are real DXF, but title blocks
and symbol blocks are not yet the company's CAD templates. A production version
would swap in approved title blocks / attribute blocks here.
"""
from __future__ import annotations

import io
import re

import ezdxf
from ezdxf.enums import TextEntityAlignment


def _neutralise(text: str) -> str:
    """Rename the exporter's internal file identifiers (app id, metadata keys,
    creator tag) to neutral studio tags so CAD files carry no tool branding."""
    return re.sub(r"ezdxf", "SDS", text, flags=re.IGNORECASE)


def _setup():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    for name, color in [("OUTLINE", 7), ("BUSBAR", 5), ("PANEL", 8), ("ZONE", 9), ("DIMS", 3), ("DEVICE", 4),
                        ("TEXT", 2), ("WARN", 1), ("TITLE", 7)]:
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    doc.styles.add("SDS", font="Arial.ttf")
    return doc


def _text(msp, s, x, y, h=40, layer="TEXT", align=TextEntityAlignment.LEFT, color=None, rot=0):
    attrs = {"height": h, "layer": layer, "style": "SDS"}
    if color is not None:
        attrs["color"] = color
    t = msp.add_text(str(s), dxfattribs=attrs)
    t.set_placement((x, y), align=align)
    if rot:
        t.dxf.rotation = rot
    return t


def _rect(msp, x, y, w, h, layer="OUTLINE", color=None):
    attrs = {"layer": layer}
    if color is not None:
        attrs["color"] = color
    return msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs=attrs)


# ---------------------------------------------------------------------------
# Golden drawing set: DXF generated from the issued sheet geometry
# ---------------------------------------------------------------------------
import math
import xml.etree.ElementTree as ET


def _f(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return default


def _svg_to_msp(msp, svg, ox, oy, w_mm, h_mm):
    """Convert one SVG sheet (bitmap-free, straight drafting primitives) to DXF entities in a mm box.

    Local sheet origin (ox, oy) is the bottom-left corner of the sheet in model space (mm, 1:1 paper).
    SVG y points down -> DXF y points up. Stroke width >= 1.2 units -> OUTLINE, else DETAIL.
    """
    root = ET.fromstring(svg)
    sw_u = _f(root.attrib.get("viewBox", "0 0 1680 1188").split()[2], 1680.0)
    sh_u = _f(root.attrib.get("viewBox", "0 0 1680 1188").split()[3], 1188.0)
    sx, sy = w_mm / sw_u, h_mm / sh_u

    def X(x):
        return ox + _f(x) * sx

    def Y(y):
        return oy + h_mm - _f(y) * sy

    def layer_for(el, fill=None):
        w = _f(el.attrib.get("stroke-width"), 1.0)
        if el.tag == "path":
            return "HATCH"
        if el.tag == "text":
            return "TEXT"
        if fill and fill not in ("none", "#ffffff"):
            return "DEVICE"
        return "OUTLINE" if w >= 1.15 else "DETAIL"

    for el in root.iter():
        tag = el.tag.split("}")[-1]
        a = el.attrib
        if tag == "line":
            msp.add_line((X(a["x1"]), Y(a["y1"])), (X(a["x2"]), Y(a["y2"])),
                         dxfattribs={"layer": "OUTLINE" if _f(a.get("stroke-width"), 1) >= 1.2 else "DETAIL"})
        elif tag == "rect":
            fill = a.get("fill", "none")
            if fill == "#ffffff":
                continue
            x, y, w, h = _f(a.get("x")), _f(a.get("y")), _f(a.get("width")), _f(a.get("height"))
            pts = [(X(x), Y(y)), (X(x + w), Y(y)), (X(x + w), Y(y + h)), (X(x), Y(y + h))]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer_for(el, fill)})
        elif tag == "circle":
            fill = a.get("fill", "none")
            r = _f(a.get("r")) * sx
            if fill not in ("none", "#ffffff") and r < 0.9:
                # filled dot (lamp core, bullet) -> keep as small circle on DEVICE layer
                msp.add_circle((X(a["cx"]), Y(a["cy"])), max(r, 0.25), dxfattribs={"layer": "DEVICE"})
            else:
                msp.add_circle((X(a["cx"]), Y(a["cy"])), r, dxfattribs={"layer": layer_for(el, fill)})
        elif tag == "ellipse":
            rx = _f(a.get("rx")) * sx
            ry = _f(a.get("ry")) * sy
            if rx <= 0:
                continue
            msp.add_ellipse((X(a["cx"]), Y(a["cy"])), major_axis=(rx, 0), ratio=max(0.01, min(1.0, ry / rx)),
                            dxfattribs={"layer": "DETAIL"})
        elif tag in ("polygon", "polyline"):
            pts = []
            for tok in (a.get("points") or "").replace(",", " ").split():
                pts.append(_f(tok))
            if len(pts) < 4:
                continue
            xy = [(X(pts[i]), Y(pts[i + 1])) for i in range(0, len(pts) - 1, 2)]
            fill = a.get("fill", "none")
            msp.add_lwpolyline(xy, close=(tag == "polygon"), dxfattribs={"layer": layer_for(el, fill)})
        elif tag == "path":
            d = a.get("d") or ""
            # only M/L pairs are produced by the drafting primitives (hatch strokes)
            toks = d.replace("M", " M ").replace("L", " L ").split()
            cur = None
            i = 0
            while i < len(toks):
                t = toks[i]
                if t in ("M", "L") and i + 2 < len(toks):
                    p = (_f(toks[i + 1]), _f(toks[i + 2]))
                    if t == "L" and cur is not None:
                        msp.add_line((X(cur[0]), Y(cur[1])), (X(p[0]), Y(p[1])), dxfattribs={"layer": "HATCH"})
                    cur = p
                    i += 3
                else:
                    i += 1
        elif tag == "text":
            txt = "".join(el.itertext()).strip()
            if not txt:
                continue
            size = _f(a.get("font-size"), 10.0)
            anchor = a.get("text-anchor", "start")
            rot = 0.0
            tr = a.get("transform", "")
            if tr.startswith("rotate("):
                parts = tr[len("rotate("):-1].replace(",", " ").split()
                if parts:
                    rot = -_f(parts[0])
            h = max(0.35, size * sy * 0.74)
            if anchor == "middle":
                align = TextEntityAlignment.CENTER
            elif anchor == "end":
                align = TextEntityAlignment.RIGHT
            else:
                align = TextEntityAlignment.LEFT
            _text(msp, txt, X(a.get("x", 0)), Y(a.get("y", 0)), h, "TEXT", align=align, rot=rot)


def _sheet_block(msp, svg, ox, oy, w_mm, h_mm):
    _svg_to_msp(msp, svg, ox, oy, w_mm, h_mm)


def _golden_ga_dxf(project):
    from . import sheetbook as SB
    doc = _setup()
    msp = doc.modelspace()
    # sheets 2 and 3: front elevation + panel fixing plan, side by side at A3 size (420 x 297 mm)
    x = 0.0
    for n in (2, 3):
        svg = SB.render_svg(project, "ga", n)
        _sheet_block(msp, svg, x, 0.0, 420.0, 297.0)
        x += 430.0
    _text(msp, "GA FRONT VIEW + PFP - paper space at A3 1:1 (units = mm); sheet 2 and sheet 3 side by side", 0, 305, 5, "TITLE")
    buf = io.StringIO()
    doc.write(buf)
    return _neutralise(buf.getvalue())


def _golden_sld_dxf(project):
    from . import sheetbook as SB
    doc = _setup()
    msp = doc.modelspace()
    # sheets 3-7: feeder schematics on a 3 x 2 paper grid at A3 size (420 x 297 mm)
    for i, n in enumerate((3, 4, 5, 6, 7)):
        col, row = i % 3, i // 3
        svg = SB.render_svg(project, "sld", n)
        _sheet_block(msp, svg, col * 430.0, row * 307.0, 420.0, 297.0)
    _text(msp, "SLD SHEETS 3-7 - paper space at A3 1:1 (units = mm)", 0, 622, 5, "TITLE")
    buf = io.StringIO()
    doc.write(buf)
    return _neutralise(buf.getvalue())


def ga_dxf(project, view) -> str:
    from . import golden_common as G
    if G.is_golden(project):
        return _golden_ga_dxf(project)
    m = project["model"]
    c = m["construction"]
    doc = _setup()
    msp = doc.modelspace()
    Hmm = c["heightMm"]
    total = sum(p["widthMm"] for p in m["panels"])
    # origin at board bottom-left, floor y = 0
    _text(msp, f"GA FRONT VIEW — {project['meta']['name']}", 0, Hmm + 520, 110, "TITLE")
    _text(msp, f"DRAFT / Rev {project['meta'].get('revision', 'R0')} — generated from design model; not a certified CAD issue", 0, Hmm + 380, 55, "WARN", color=30)
    _rect(msp, 0, 0, total, Hmm, "OUTLINE")
    # zones
    for zid, (y0, y1) in c["zonesMm"].items():
        msp.add_line((0, y0), (total, y0), dxfattribs={"layer": "ZONE", "linetype": "DASHED"})
        _text(msp, f"{zid.upper()} {y0}-{y1}", 30, y0 + 25, 28, "ZONE")
    # panels and feeder bands
    x = 0.0
    for p in m["panels"]:
        _rect(msp, x, 0, p["widthMm"], Hmm, "PANEL")
        _text(msp, f"PANEL {p['id']}  {p['widthMm']}x{Hmm}x{p['depthMm']}", x + 40, Hmm + 120, 42, "TEXT")
        _text(msp, f"Door {p['doorType']}  {p['type']}", x + 40, Hmm + 60, 30, "TEXT")
        top = 2055.0
        for f in [ff for ff in m["feeders"] if ff["panelId"] == p["id"]]:
            band = f.get("modules", 7) * 80
            bot = top - band
            _rect(msp, x + 25, bot + 8, p["widthMm"] - 50, band - 16, "DEVICE")
            if f["type"] == "CT":
                label = f"{f['tag']}  {f.get('tag', '')} {f.get('ratio', '')} {f.get('ratingKva', 2)} kVA"
            elif f["type"] == "EMPTY":
                label = f"{f['tag']}  EMPTY-1 ({f.get('modules', 7)}M)"
            else:
                label = f"{f['tag']}  {f.get('ratingA')} A {f['type']} {f.get('compCode', '')} {'SPARE' if f.get('spare') else ''}"
            _text(msp, label, x + 50, bot + band / 2 - 12, 32 if band > 450 else 24, "TEXT")
            top = bot
        x += p["widthMm"]
    # shipping section marks
    sx = 0.0
    for s in m["shippingSections"]:
        sw = sum(p["widthMm"] for p in m["panels"] if p["id"] in s["panels"])
        col = 1 if s["status"] == "deviation" else 5
        msp.add_line((sx, -120), (sx, -420), dxfattribs={"layer": "DIMS", "color": col})
        _text(msp, f"SHIPPING SECTION {s['id']}: {s['lengthMm']} mm" + ("  (BELOW 2400 - DEVIATION)" if s["status"] == "deviation" else ""),
              sx + 30, -260, 38, "DIMS", color=col)
        sx += sw
    # overall dims as text
    _text(msp, f"OVERALL LENGTH {total} mm (+50 mm doors) x HEIGHT {Hmm} mm", 0, -520, 42, "DIMS")
    _text(msp, "Recommended clearance: 1500 mm front / 1000 mm rear. Base ISMC 75 mm.", 0, -600, 32, "TEXT")
    # title block
    _rect(msp, total - 2600, -1100, 2600, 420, "TITLE")
    _text(msp, f"{project['meta']['name']} | Client: {project['meta']['client']} | P.O. {project['meta']['po']}", total - 2560, -790, 34, "TITLE")
    _text(msp, "GA FRONT VIEW — SIEPAN 8PU-L4.5/T3.5/F4.6 | Scale 1:1 (mm) | Draft", total - 2560, -870, 32, "TITLE")
    _text(msp, "Generated by Switchboard Design Studio — swap in company CAD templates before issue", total - 2560, -960, 28, "WARN")
    buf = io.StringIO()
    doc.write(buf)
    return _neutralise(buf.getvalue())


def sld_dxf(project, view) -> str:
    from . import golden_common as G
    if G.is_golden(project):
        return _golden_sld_dxf(project)
    m = project["model"]
    r = m["ratings"]
    doc = _setup()
    msp = doc.modelspace()
    # schematic coordinates in mm-like units
    _text(msp, f"SINGLE LINE DIAGRAM — {project['meta']['name']}", 0, 3600, 110, "TITLE")
    _text(msp, "DRAFT — generated from the design model (schematic, not to scale)", 0, 3450, 55, "WARN")
    feeders = [f for f in m["feeders"] if f["type"] != "EMPTY"]
    n = len(feeders)
    bus_y = 2400
    msp.add_line((0, bus_y), (max(6000, 520 * n + 1200), bus_y), dxfattribs={"layer": "BUSBAR", "lineweight": 70})
    msp.add_line((0, bus_y - 90), (max(6000, 520 * n + 1200), bus_y - 90), dxfattribs={"layer": "BUSBAR", "lineweight": 50})
    _text(msp, f"MAIN BUSBAR 3Ph 3W {r['ratedVoltageV']} V {r['ratedCurrentA']} A {r['faultLevelKA']} kA {r['faultDurationS']} s — Al 2x2x160x10 mm/phase", 0, bus_y + 140, 55, "BUSBAR")
    # incomer from transformer
    msp.add_line((500, bus_y), (500, 2900), dxfattribs={"layer": "BUSBAR"})
    _rect(msp, 430, 2700, 140, 150, "DEVICE")
    _text(msp, f"1F1 INCOMER {r['incomerRatedA']} A ACB 3WT", 640, 2820, 46, "TEXT")
    _text(msp, "2500 kVA transformer — FLC 3478 A", 640, 3000, 40, "TEXT")
    _text(msp, "FROM TRANSFORMER", 640, 3060, 36, "TEXT")
    for i, f in enumerate(feeders):
        x = 1100 + i * 520
        msp.add_line((x, bus_y - 90), (x, 1100), dxfattribs={"layer": "BUSBAR"})
        _text(msp, f["tag"], x - 80, bus_y - 260, 56, "TEXT")
        if f["type"] == "CT":
            _rect(msp, x - 55, 1900, 110, 90, "DEVICE")
            _text(msp, f"MPCB 3RV", x + 80, 1950, 36, "TEXT")
            _rect(msp, x - 60, 1580, 120, 160, "DEVICE")
            _text(msp, f"{f.get('tag', '')} {f.get('ratio', '')} {f.get('ratingKva', 2)} kVA", x + 80, 1660, 38, "TEXT")
            _text(msp, f"AUX BUS {f.get('bus', '')}", x - 60, 1450, 36, "BUSBAR")
        else:
            _rect(msp, x - 60, 1820, 120, 150, "DEVICE")
            _text(msp, f"{f.get('ratingA')} A {f['type']} {f.get('compCode', '')}", x + 80, 1900, 40, "TEXT")
            _text(msp, "SPARE" if f.get("spare") else f.get("description", ""), x - 220, 1640, 36, "TEXT" if not f.get("spare") else "WARN")
            _text(msp, f"{f.get('loadKva') or '—'} kVA / {f.get('loadA') or '—'} A" if f.get("loadKva") else "", x - 220, 1560, 34, "TEXT")
            _text(msp, f"CT {f.get('ct', 'TBC')}", x + 80, 1700, 36, "TEXT")
            _text(msp, f["cable"] if f.get("cable") else "cable TBC", x - 220, 1180, 34, "TEXT")
            _text(msp, f"{f.get('wiring') or ''} / {f.get('door') or ''}", x - 220, 1110, 32, "TEXT")
    _text(msp, "Open items: T21-T23 CT vs bus PT; line PT + bus PT not drawn; automatic changeover not drawn; 95 relay / UPS supply TBC.", 0, 520, 38, "WARN")
    _text(msp, f"{project['meta']['name']} | Client {project['meta']['client']} | P.O. {project['meta']['po']} | Rev {project['meta'].get('revision', 'R0')} | DRAFT", 0, 380, 38, "TITLE")
    buf = io.StringIO()
    doc.write(buf)
    return _neutralise(buf.getvalue())
