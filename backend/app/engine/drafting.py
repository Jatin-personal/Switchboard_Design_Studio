"""Drafting primitives for the ST031 drawing set.

These are the low-level rules extracted from the approved drawing set that is
used as the golden sample (GA + door layout + nameplate + SLD, 19 sheets):

* A3 landscape sheets 1680 x 1188 units with a 10-column / 5-row reference grid
  (1-10 across the top and bottom, A-E down both sides), an inner frame, the
  vertical copyright notice on the left and a full-width title block at the
  bottom (revision strip, date/prep/checked, client/project/consultant,
  description/work/details, P.O / S.O / item / QTY, segmented drawing number
  and SH box).
* A4 portrait sheets 1190 x 1684 units for the nameplate series with the
  portrait title block (client / project / consultant / P.O / item / qty / work
  / details / Drg. No. / Sh.no).
* Pure black line work on white paper: no colour fills, no shading gradients.
  Line weights: 1.6 outer outline, 1.0 frame, 0.9 symbols, 0.6 centre lines.

Every coordinate in the drawing set is computed from the design model; the
sheet furniture (frame, title block, grid, numbering) is identical on every
sheet so QA can compare sheet numbers and drawing numbers at a glance.
"""
from __future__ import annotations

import html
import math

FONT = "Arial, Helvetica, sans-serif"
INK = "#000000"
PAPER = "#ffffff"

A3_W, A3_H = 1680, 1188
A4_W, A4_H = 1190, 1684

# A3 frame geometry
A3_OUTER = (18, 18, 1662, 1170)      # x, y, w, h
A3_INNER = (40, 38, 1600, 1112)      # x, y, w, h
A3_TB = (40, 1068, 1600, 82)         # title block x, y, w, h

# A4 portrait frame geometry
A4_OUTER = (16, 16, 1158, 1652)
A4_INNER = (34, 34, 1122, 1616)
A4_TB = (34, 1498, 1122, 152)


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def T(x, y, text, size=11, anchor="start", weight="normal", spacing=None, rotate=None, fill=INK, italic=False):
    """Single-line text. `y` is the baseline."""
    if text is None:
        return ""
    attrs = [f'x="{x:.1f}"', f'y="{y:.1f}"', f'font-size="{size}"', f'fill="{fill}"',
             f'font-family="{FONT}"', f'text-anchor="{anchor}"']
    if weight != "normal":
        attrs.append(f'font-weight="{weight}"')
    if italic:
        attrs.append('font-style="italic"')
    if spacing:
        attrs.append(f'letter-spacing="{spacing}"')
    if rotate is not None:
        attrs.append(f'transform="rotate({rotate} {x:.1f} {y:.1f})"')
    return f'<text {" ".join(attrs)}>{esc(text)}</text>'


def L(x1, y1, x2, y2, w=1.0, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{INK}" stroke-width="{w}"{d}/>'


def R(x, y, w, h, sw=1.0, fill="none", dash=None, rx=0):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    r = f' rx="{rx}"' if rx else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" stroke="{INK}" stroke-width="{sw}"{d}{r}/>'


def C(cx, cy, r, sw=1.0, fill="none"):
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{INK}" stroke-width="{sw}"/>'


def E(cx, cy, rx, ry, sw=1.0, fill="none"):
    return f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" stroke="{INK}" stroke-width="{sw}"/>'


def POLY(points, sw=1.0, fill="none", close=False, dash=None):
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    tag = "polygon" if close else "polyline"
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<{tag} points="{pts}" fill="{fill}" stroke="{INK}" stroke-width="{sw}"{d}/>'


def PATH(d, sw=1.0, fill="none", dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="{sw}"{da}/>'


def ah(x, y, ang_deg, size=7.0):
    """Filled arrowhead with its tip at (x, y); `ang_deg` is the direction the tip points."""
    a = math.radians(ang_deg)
    bx, by = x - size * math.cos(a), y - size * math.sin(a)
    nx, ny = -math.sin(a) * size * 0.36, math.cos(a) * size * 0.36
    return f'<polygon points="{x:.1f},{y:.1f} {bx + nx:.1f},{by + ny:.1f} {bx - nx:.1f},{by - ny:.1f}" fill="{INK}" stroke="none"/>'


def dim_h(x1, x2, y, label, above=True, size=9.5, ext_from=None, arrows=True):
    """Horizontal dimension line with arrowheads and optional extension lines."""
    s = []
    if ext_from is not None:
        s.append(L(x1, ext_from, x1, y, 0.5))
        s.append(L(x2, ext_from, x2, y, 0.5))
    s.append(L(x1, y, x2, y, 0.7))
    if arrows and x2 - x1 > 14:
        s.append(ah(x1, y, 180, 6.5))
        s.append(ah(x2, y, 0, 6.5))
    if label not in (None, ""):
        ty = y - 4 if above else y + 11
        s.append(T((x1 + x2) / 2, ty, label, size, "middle"))
    return "".join(s)


def dim_v(x, y1, y2, label, side="left", size=9.5, ext_from=None, arrows=True):
    s = []
    if ext_from is not None:
        s.append(L(ext_from, y1, x, y1, 0.5))
        s.append(L(ext_from, y2, x, y2, 0.5))
    s.append(L(x, y1, x, y2, 0.7))
    if arrows and abs(y2 - y1) > 14:
        s.append(ah(x, y1, -90, 6.5))
        s.append(ah(x, y2, 90, 6.5))
    if label not in (None, ""):
        if side == "left":
            s.append(T(x - 6, (y1 + y2) / 2 + 3, label, size, "end"))
        else:
            s.append(T(x + 6, (y1 + y2) / 2 + 3, label, size, "start"))
    return "".join(s)


def _clip_seg(x1, y1, x2, y2, xmin, ymin, xmax, ymax):
    """Liang-Barsky segment clip. Returns clipped (x1, y1, x2, y2) or None."""
    dx, dy = x2 - x1, y2 - y1
    p = (-dx, dx, -dy, dy)
    q = (x1 - xmin, xmax - x1, y1 - ymin, ymax - y1)
    u1, u2 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if pi == 0:
            if qi < 0:
                return None
            continue
        t = qi / pi
        if pi < 0:
            if t > u2:
                return None
            if t > u1:
                u1 = t
        else:
            if t < u1:
                return None
            if t < u2:
                u2 = t
    return x1 + u1 * dx, y1 + u1 * dy, x1 + u2 * dx, y1 + u2 * dy


def hatch(x, y, w, h, spacing=5.5, angle=45.0, sw=0.55, both=False):
    """Diagonal hatch inside a rectangle (no SVG patterns, so it survives PDF/DXF conversion)."""
    if w <= 0 or h <= 0:
        return ""
    out = []
    directions = (angle, -angle) if both else (angle,)
    diag = math.hypot(w, h)
    for a_deg in directions:
        a = math.radians(a_deg)
        dx, dy = math.cos(a), math.sin(a)
        nx, ny = -dy, dx          # normal to the hatch direction
        cx, cy = x + w / 2, y + h / 2
        corners = [(x, y), (x + w, y), (x, y + h), (x + w, y + h)]
        proj = [((px - cx) * nx + (py - cy) * ny) for px, py in corners]
        lo, hi = min(proj), max(proj)
        k = math.floor(lo / spacing) * spacing
        while k <= hi:
            px, py = cx + nx * k, cy + ny * k
            seg = _clip_seg(px - dx * diag, py - dy * diag, px + dx * diag, py + dy * diag, x, y, x + w, y + h)
            if seg:
                out.append(f"M{seg[0]:.1f} {seg[1]:.1f}L{seg[2]:.1f} {seg[3]:.1f}")
            k += spacing
    if not out:
        return ""
    return f'<path d="{" ".join(out)}" fill="none" stroke="{INK}" stroke-width="{sw}"/>'


def oval_door(cx, cy, text, rx=25, ry=13, size=11):
    """Door / feeder type bubble (oval with the D-code)."""
    return E(cx, cy, rx, ry, 1.0) + T(cx, cy + 4, text, size, "middle")


def lamp_square(cx, cy, size=13, sw=0.8):
    h = size / 2
    return R(cx - h, cy - h, size, size, sw) + L(cx - h, cy - h, cx + h, cy + h, sw * 0.8) + L(cx + h, cy - h, cx - h, cy + h, sw * 0.8)


def earth_symbol(cx, cy, s=1.0):
    return (L(cx, cy, cx, cy + 12 * s, 1.0) + L(cx - 11 * s, cy + 12 * s, cx + 11 * s, cy + 12 * s, 1.1) +
            L(cx - 7 * s, cy + 17 * s, cx + 7 * s, cy + 17 * s, 1.0) + L(cx - 3 * s, cy + 22 * s, cx + 3 * s, cy + 22 * s, 0.9))


def wrap(text, width):
    words = str(text or "").split()
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if len(cand) <= width:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


# ---------------------------------------------------------------------------
# Sheet furniture — geometry measured from the approved ST031 drawing set
# ---------------------------------------------------------------------------
COPYRIGHT = [
    "The reproduction, transmission or use of this document or its",
    "contents is not permitted without express written authority,",
    "offenders will be liable for damages. All rights, including rights",
    "created by patent grant or registration of a utility model or design, are reserved.",
]

# A3 frame geometry
A3_OUTER = (20.2, 21.1, 1644.0, 1149.6)     # x, y, w, h
A3_INNER = (40.3, 40.8, 1604.2, 1109.8)
A3_GRID_X0, A3_GRID_STEP = 40.3, 160.42
A3_GRID_Y0, A3_GRID_STEP_Y = 40.8, 221.96
A3_TB_TOP, A3_TB_BOTTOM = 1086.2, 1150.6

# A4 portrait frame geometry
A4_OUTER = (5.8, 5.3, 1179.8, 1670.1)
A4_TB_TOP, A4_TB_BOTTOM = 1472.8, 1675.4
A4_LEFT, A4_RIGHT = 5.8, 1185.1

GRID_ROWS = ["A", "B", "C", "D", "E"]


def _grid_a3():
    s = []
    ox, oy, ow, oh = A3_OUTER
    ix, iy, iw, ih = A3_INNER
    for i in range(10):
        gx = A3_GRID_X0 + i * A3_GRID_STEP
        cx = gx + A3_GRID_STEP / 2
        if i > 0:
            s.append(L(gx, oy, gx, iy, 0.8))
            s.append(L(gx, iy + ih, gx, oy + oh, 0.8))
        s.append(T(cx, oy + 13.5, str(i + 1), 8.5, "middle"))
        s.append(T(cx, oy + oh - 3.5, str(i + 1), 8.5, "middle"))
    for j, ch in enumerate(GRID_ROWS):
        gy = A3_GRID_Y0 + j * A3_GRID_STEP_Y
        cy = gy + A3_GRID_STEP_Y / 2
        if j > 0:
            s.append(L(ox, gy, ix, gy, 0.8))
            s.append(L(ix + iw, gy, ox + ow, gy, 0.8))
        s.append(T(ox + 10.5, cy + 3, ch, 8.5, "middle"))
        s.append(T(ox + ow - 10.5, cy + 3, ch, 8.5, "middle"))
    return "".join(s)


def _copyright(x_left, y_bottom):
    """Vertical copyright notice in the left margin, reading bottom-to-top."""
    s = []
    for i, line in enumerate(COPYRIGHT):
        s.append(f'<text x="{x_left + i * 4.6:.1f}" y="{y_bottom:.1f}" font-size="6.6" fill="{INK}" '
                 f'font-family="{FONT}" transform="rotate(-90 {x_left + i * 4.6:.1f} {y_bottom:.1f})">{esc(line)}</text>')
    return "".join(s)


def _tb_text(x, y, text, size=9.5, anchor="start", weight="normal"):
    return T(x, y, text, size, anchor, weight)


def _title_block_a3(ctx):
    """Golden A3 title block: revision strip | date-prep-ckd | client/project/consultant |
    description/work/details | P.O/S.O/item | segmented drawing number | SH box."""
    s = []
    top, bot = A3_TB_TOP, A3_TB_BOTTOM
    xl, xr = 40.3, 1644.5
    # --- borders
    s.append(L(xl, top, xr, top, 1.0))
    s.append(L(xl, top, xl, bot, 1.0))
    s.append(L(xr, top, xr, bot, 1.0))
    # --- revision strip: x 40.3 .. 441.1
    rx = 441.1
    s.append(L(rx, top, rx, bot, 1.0))
    for y in (1102.6, 1118.4):
        s.append(L(xl, y, rx, y, 0.7))
    for x in (84.5, 229.0, 280.8, 328.8, 381.1):
        s.append(L(x, top, x, bot, 0.7))
    s.append(_tb_text(62.4, 1130.5, ctx.get("issue", "0"), 10.5, "middle"))
    s.append(_tb_text(156.7, 1130.5, ctx.get("remark", "DRAFT — FOR APPROVAL"), 10.0, "middle"))
    s.append(_tb_text(254.9, 1130.5, ctx.get("date", ""), 9.5, "middle"))
    s.append(_tb_text(304.8, 1130.5, ctx.get("name", ""), 8.5, "middle"))
    s.append(_tb_text(355.0, 1120.0, "Date", 9.5, "middle"))
    s.append(_tb_text(411.1, 1120.0, ctx.get("date", ""), 8.5, "middle"))
    s.append(_tb_text(355.0, 1097.5, "Prep", 9.5, "middle"))
    s.append(_tb_text(411.1, 1097.5, ctx.get("prep", "SDS"), 9.0, "middle"))
    s.append(_tb_text(355.0, 1114.5, "Ckd.", 9.5, "middle"))
    s.append(_tb_text(411.1, 1114.5, ctx.get("ckd", "—"), 9.0, "middle"))
    for x, lab in ((62.4, "Issue"), (156.7, "Remarks"), (254.9, "Date"), (304.8, "Name"), (355.0, "Norm")):
        s.append(_tb_text(x, 1143.5, lab, 9.2, "middle"))
    # --- client / project / consultant : x 441.1 .. 974.4
    cx1 = 974.4
    s.append(L(rx, 1134.7, cx1, 1134.7, 0.8))
    s.append(_tb_text(446, 1094.5, "CLIENT :", 9.5))
    s.append(_tb_text(494, 1094.5, ctx.get("client", ""), 9.5))
    s.append(_tb_text(446, 1110.0, "PROJECT:", 9.5))
    s.append(_tb_text(500, 1110.0, ctx.get("project", ""), 9.0))
    s.append(_tb_text(446, 1127.5, "CONSULTANT :", 9.5))
    s.append(_tb_text(528, 1127.5, ctx.get("consultant", ""), 9.0))
    s.append(_tb_text(540, 1131.0, "Original/Replacement for/Replaced by:-", 8.2))
    # --- description / work / details : x 974.4 .. 1205.3
    ex = 1205.3
    s.append(L(cx1, top, cx1, bot, 1.0))
    s.append(_tb_text(978, 1094.5, "Descr :", 9.5))
    s.append(_tb_text(1005, 1094.5, ctx.get("descr", ""), 9.2))
    s.append(_tb_text(978, 1114.5, "Work :", 9.5))
    s.append(_tb_text(1020, 1114.5, ctx.get("work", ""), 9.2))
    s.append(_tb_text(976, 1138.5, "Details:", 9.5))
    s.append(_tb_text(1020, 1138.5, ctx.get("details", ""), 9.2))
    # --- P.O / S.O / item / qty / drg no : x 1205.3 .. 1644.5
    s.append(L(ex, top, ex, bot, 1.0))
    s.append(L(ex, 1122.7, xr, 1122.7, 0.8))
    s.append(L(1561.9, top, 1561.9, 1122.7, 0.8))
    s.append(_tb_text(1210, 1094.5, "P.O :", 9.3))
    s.append(_tb_text(1238, 1094.5, f"{ctx.get('po', '')}, Release Date - {ctx.get('releaseDate', '')}", 8.6))
    s.append(_tb_text(1210, 1110.0, "S.O :", 9.3))
    s.append(_tb_text(1210, 1138.5, f"QTY: {ctx.get('qty', '1X')}", 9.2))
    s.append(_tb_text(1452, 1110.0, "Item No. :", 9.3))
    s.append(_tb_text(1502, 1110.0, str(ctx.get("item", "")), 9.2))
    s.append(_tb_text(1571, 1098.0, "=", 10, "middle"))
    s.append(_tb_text(1571, 1120.0, "*", 11, "middle"))
    # segmented drawing number
    s.append(_tb_text(1434, 1143.0, ctx.get("prefix", "(3)"), 9.5, "middle"))
    chars = list(str(ctx.get("set", "ST031"))) + ["-"] + list(str(ctx.get("area", ""))) + ["-"] + [str(ctx.get("rev", "0"))]
    bx = 1452.0
    widths = [12.0] * 5 + [8.2, 12.0, 12.0, 12.0, 12.0, 8.0, 8.1, 8.1, 8.1]
    for ch, w in zip(chars, widths):
        s.append(R(bx, 1130.4, w, 16.3, 0.7))
        s.append(_tb_text(bx + w / 2, 1142.5, ch, 9.5, "middle"))
        bx += w
    # SH box
    s.append(R(1597.9, 1122.7, 46.6, 27.9, 1.0))
    s.append(_tb_text(1601, 1133.0, "SH", 7.5))
    s.append(_tb_text(1628, 1146.0, str(ctx.get("sheet", "1")), 12, "middle"))
    return "".join(s)


def a3_sheet(ctx, body):
    """Compose a complete A3 landscape sheet: border + grid + copyright + body + title block."""
    ox, oy, ow, oh = A3_OUTER
    ix, iy, iw, ih = A3_INNER
    tb_cover = R(40.3, A3_TB_TOP, 1604.2, A3_TB_BOTTOM - A3_TB_TOP, 0.1, fill=PAPER)
    parts = [f'<rect x="0" y="0" width="{A3_W}" height="{A3_H}" fill="{PAPER}"/>',
             f'<rect x="{ox}" y="{oy}" width="{ow}" height="{oh}" fill="none" stroke="{INK}" stroke-width="1.3"/>',
             R(ix, iy, iw, ih, 1.1),
             _grid_a3(), _copyright(24.8, 432),
             body, tb_cover, _title_block_a3(ctx)]
    return "".join(parts)


def _title_block_a4(ctx):
    """Golden A4 portrait title block for the nameplate series."""
    s = []
    xl, xr, top, bot = A4_LEFT, A4_RIGHT, A4_TB_TOP, A4_TB_BOTTOM
    # horizontal rules
    for y in (top, 1495.4, 1518.0, 1540.5, 1652.9):
        s.append(L(xl, y, xr, y, 1.0))
    s.append(L(xl, 1563.1, 645.8, 1563.1, 0.8))
    s.append(L(xl, 1585.2, 645.8, 1585.2, 0.8))
    s.append(L(xl, 1607.7, 645.8, 1607.7, 0.8))
    s.append(L(xl, 1630.3, 466.3, 1630.3, 0.8))
    # vertical rules
    s.append(L(xl, top, xl, bot, 1.1))
    s.append(L(xr, top, xr, bot, 1.1))
    s.append(L(466.3, top, 466.3, bot, 0.9))
    s.append(L(555.1, 1540.5, 555.1, 1607.7, 0.8))
    s.append(L(645.8, 1540.5, 645.8, bot, 0.9))
    s.append(L(934.6, top, 934.6, 1540.5, 0.8))
    s.append(L(1112.1, 1540.5, 1112.1, bot, 0.9))
    s.append(L(67.6, 1540.5, 67.6, 1652.9, 0.8))
    s.append(L(277.8, 1540.5, 277.8, 1652.9, 0.8))
    s.append(L(368.5, 1540.5, 368.5, 1652.9, 0.8))
    s.append(L(1112.1, 1596.7, xr, 1596.7, 0.8))
    # top rows
    s.append(_tb_text(20, 1487.5, "Client :", 9.8))
    s.append(_tb_text(84, 1487.5, ctx.get("client", ""), 9.8))
    s.append(_tb_text(20, 1510.0, "Project :", 9.8))
    s.append(_tb_text(84, 1510.0, ctx.get("project", ""), 9.8))
    s.append(_tb_text(20, 1532.5, "Consultant :", 9.8))
    s.append(_tb_text(114, 1532.5, ctx.get("consultant", ""), 9.8))
    s.append(_tb_text(480, 1487.5, "P.O :-", 9.8))
    s.append(_tb_text(533, 1487.5, f"{ctx.get('po', '')}, Release Date - {ctx.get('releaseDate', '')}", 9.8))
    s.append(_tb_text(480, 1532.5, "Item No. :-", 9.8))
    s.append(_tb_text(890, 1532.5, str(ctx.get("item", "")), 9.8, "end"))
    s.append(_tb_text(949, 1532.5, "Qty :-", 9.8))
    s.append(_tb_text(1000, 1532.5, str(ctx.get("qty", "1X")), 9.8))
    # revision rows
    s.append(_tb_text(512, 1556.0, "Date", 9.6, "middle"))
    s.append(_tb_text(600, 1556.0, ctx.get("date", ""), 9.0, "middle"))
    s.append(_tb_text(512, 1578.5, "Prep", 9.6, "middle"))
    s.append(_tb_text(600, 1578.5, ctx.get("prep", "SDS"), 9.0, "middle"))
    s.append(_tb_text(512, 1601.0, "Ckd.", 9.6, "middle"))
    s.append(_tb_text(600, 1601.0, ctx.get("ckd", "—"), 9.0, "middle"))
    s.append(_tb_text(36.9, 1624.0, ctx.get("issue", "0"), 9.8, "middle"))
    s.append(_tb_text(172.7, 1624.0, ctx.get("remark", "DRAFT — FOR APPROVAL"), 9.6, "middle"))
    s.append(_tb_text(322.4, 1624.0, ctx.get("date", ""), 9.6, "middle"))
    s.append(_tb_text(36.9, 1646.5, "Issue", 9.6, "middle"))
    s.append(_tb_text(172.7, 1646.5, "Remarks", 9.6, "middle"))
    s.append(_tb_text(323.1, 1646.5, "Date", 9.6, "middle"))
    s.append(_tb_text(417.4, 1646.5, "Name", 9.6, "middle"))
    # description / work / details
    s.append(_tb_text(657, 1553.0, "Description.:-", 9.8))
    s.append(_tb_text(657, 1596.0, "Work,:-", 9.8))
    s.append(_tb_text(770, 1596.0, ctx.get("work", ""), 9.8))
    s.append(_tb_text(657, 1634.0, "Details.:-", 9.8))
    s.append(_tb_text(770, 1634.0, ctx.get("details", ""), 9.8))
    s.append(_tb_text(657, 1663.5, "Drg. No.:-", 9.8))
    drg = f"{ctx.get('prefix', '(4)')}-{ctx.get('set', 'ST031')}-{ctx.get('area', '')}"
    s.append(_tb_text(770, 1663.5, drg, 9.8))
    # Sh.no boxes
    s.append(_tb_text(1129, 1557.0, "Sh.no", 9.0))
    s.append(_tb_text(1149, 1587.0, str(ctx.get("sheet", 1)), 11.5, "middle"))
    s.append(_tb_text(1129, 1613.0, "Sh.no", 9.0))
    s.append(_tb_text(1149, 1644.0, str(ctx.get("total", 1)), 11.5, "middle"))
    return "".join(s)


def a4_sheet(ctx, body):
    ox, oy, ow, oh = A4_OUTER
    parts = [f'<rect x="0" y="0" width="{A4_W}" height="{A4_H}" fill="{PAPER}"/>',
             f'<rect x="{ox}" y="{oy}" width="{ow}" height="{oh}" fill="none" stroke="{INK}" stroke-width="1.3"/>',
             body, _title_block_a4(ctx)]
    return "".join(parts)


def wrap_svg(w, h, body, label=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'preserveAspectRatio="xMidYMid meet" role="img" aria-label="{esc(label)}" '
            f'style="width:100%;height:auto;display:block" font-family="{FONT}">{body}</svg>')
