"""Nameplate series — A4 portrait sheets: N007 (nameplate details) and N117 (nameplate list).

Geometry follows the approved golden drawing set (A4 portrait, 1190 x 1684 units):

* N007 — top half: eight engraved nameplate details (TYPE-A/B/C/D/E/F and
  selector plates G1–G4 / G5–G7) with holes, leaders, letter heights and
  dimensions; middle: the board nameplate register; bottom: notes.
* N117 — the nameplate schedule: 16 rows (1F1 … 9F4) with feeder type, rating,
  description, nameplate type, wiring scheme and cable size.
"""
from __future__ import annotations

import math
import re

from . import drafting as D
from . import golden_common as G
from .drafting import T, L, R, C, a4_sheet, wrap_svg


def sheets(project):
    conf = G.series_conf("np")
    return [{"n": 1, "kind": "np", "title": conf.get("title", "Nameplate details")}]


def sheets_list(project):
    return [{"n": 1, "kind": "nplist", "title": "Nameplate list"}]


def _ctx(project, key):
    conf = G.series_conf(key)
    ctx = G.meta_ctx(project, key, 1, 1, conf)
    item, work = G.sheet_meta_vals(project, conf)
    ctx["work"] = work
    ctx["details"] = conf.get("details", "")
    ctx["item"] = item
    return ctx, conf


def render(project, view=None, sheet_no=1):
    ctx, _ = _ctx(project, "np")
    body = _n007(project)
    return wrap_svg(D.A4_W, D.A4_H, a4_sheet(ctx, body), "Nameplate details")


def render_list(project, view=None, sheet_no=1):
    ctx, _ = _ctx(project, "nplist")
    body = _n117(project)
    return wrap_svg(D.A4_W, D.A4_H, a4_sheet(ctx, body), "Nameplate list")


# ---------------------------------------------------------------------------
# small drawing aids
# ---------------------------------------------------------------------------
def _hole(cx, cy, r=3.0):
    return C(cx, cy, r, 0.8)


def _dash_line(x1, y1, x2, y2):
    return L(x1, y1, x2, y2, 0.7, dash="7 3 1.5 3")


def _ang(x1, y1, x2, y2):
    return math.degrees(math.atan2(y2 - y1, x2 - x1))


def _circled(x, y, n, r=6.4):
    return C(x, y, r, 0.8) + T(x, y + 3.0, str(n), 8.0, "middle")


def _dimh(x1, x2, y, label, ext_from=None, size=8.2):
    s = []
    if ext_from is not None:
        s.append(L(x1, ext_from, x1, y + 5, 0.6))
        s.append(L(x2, ext_from, x2, y + 5, 0.6))
    s.append(L(x1, y, x2, y, 0.7))
    s.append(D.ah(x1, y, 180, 4.6) + D.ah(x2, y, 0, 4.6))
    s.append(T((x1 + x2) / 2, y + 12.5, label, size, "middle"))
    return "".join(s)


def _dimv(x, y1, y2, label, ext_from=None, size=8.2, side="right"):
    s = []
    if ext_from is not None:
        s.append(L(ext_from, y1, x + (5 if side == "right" else -5), y1, 0.6))
        s.append(L(ext_from, y2, x + (5 if side == "right" else -5), y2, 0.6))
    s.append(L(x, y1, x, y2, 0.7))
    s.append(D.ah(x, y1, 270, 4.6) + D.ah(x, y2, 90, 4.6))
    if side == "right":
        s.append(T(x + 7, (y1 + y2) / 2 + 3, label, size, "start"))
    else:
        s.append(T(x - 7, (y1 + y2) / 2 + 3, label, size, "end"))
    return "".join(s)


# ---------------------------------------------------------------------------
# N007 — nameplate details
# ---------------------------------------------------------------------------
def _plate_rect(x, y, w, h, holes, dash_y=None, hole_r=3.0):
    s = [R(x, y, w, h, 1.0)]
    for hx, hy in holes:
        s.append(_hole(hx, hy, hole_r))
    if dash_y is not None:
        s.append(_dash_line(x + 4, dash_y, x + w - 4, dash_y))
    return "".join(s)


def _round_plate(cx, cy, label, rotate=0):
    """Selector nameplate: rings + slot feature + label (G1–G7)."""
    s = [C(cx, cy, 17.5, 1.0), C(cx, cy, 11.0, 0.8), C(cx, cy, 5.2, 0.8)]
    if rotate == 0:
        s.append(R(cx - 5.4, cy - 22.5, 10.8, 5.6, 0.8))
        s.append(L(cx - 3.0, cy - 22.5, cx - 3.0, cy - 16.9, 0.6))
        s.append(L(cx + 2.6, cy - 22.5, cx + 2.6, cy - 16.9, 0.6))
    elif rotate == 90:
        s.append(R(cx - 22.5, cy - 5.4, 5.6, 10.8, 0.8))
        s.append(L(cx - 22.5, cy - 3.0, cx - 16.9, cy - 3.0, 0.6))
        s.append(L(cx - 22.5, cy + 2.6, cx - 16.9, cy + 2.6, 0.6))
    else:
        s.append(R(cx + 16.9, cy - 5.4, 5.6, 10.8, 0.8))
        s.append(L(cx + 16.9, cy - 3.0, cx + 22.5, cy - 3.0, 0.6))
        s.append(L(cx + 16.9, cy + 2.6, cx + 22.5, cy + 2.6, 0.6))
    s.append(T(cx, cy + 3.0, label, 9.0, "middle"))
    return "".join(s)


def _n007(project):
    o = []
    # ------------------------------------------------------------------ top band: TYPE A C E
    heads = [(25.0, 286.1, "NAME PLATE TYPE - A"), (345.6, 606.2, "NAME PLATE TYPE - C"),
             (651.4, 912.0, "NAME PLATE TYPE - E"), (923.5, 1184.2, "NAME PLATE TYPE G1-G4")]
    for x0, x1, label in heads:
        o.append(L(x0, 33.6, x1, 33.6, 1.0))
        o.append(T(x0, 26.5, label, 11.4))
    # cell dividers
    o.append(L(8.2, 287.0, 1184.2, 287.0, 1.0))
    for x in (325.4, 620.2, 919.7):
        o.append(L(x, 5.3, x, 579.4, 0.8))
    for x0, x1, label in [(30.7, 291.4, "NAME PLATE TYPE - B"), (351.4, 612.0, "NAME PLATE TYPE - D"),
                          (645.6, 906.2, "NAME PLATE TYPE - F"), (923.5, 1183.7, "NAME PLATE TYPE G5-G7")]:
        o.append(L(x0, 316.0, x1, 316.0, 1.0))
        o.append(T(x0, 309.0, label, 11.4))

    # ---------------- TYPE-A : 225 x 55, 4 holes, board description + 4
    ax, ay, aw, ah = 33.6, 114.9, 222.7, 55.0
    hx1, hx2 = ax + 14.0, ax + aw - 14.0
    hy = ay + ah / 2
    o.append(_plate_rect(ax, ay, aw, ah, [(hx1, hy - 2), (hx1, hy + 2), (hx2, hy - 2), (hx2, hy + 2)], dash_y=ay + 24))
    o.append(T(40, 70, "4.0 mm Dia(4x)", 8.4))
    o.append(T(40, 81, "HOLES", 8.4))
    o.append(L(96, 82, hx1, 128, 0.8) + D.ah(hx1, 128, 80, 5.0))
    o.append(T(150, 70, "BOARD DESCRIPTION", 8.4, "middle"))
    o.append(_circled(234, 67, 4))
    o.append(L(188, 76, 168, 100, 0.8) + D.ah(168, 100, 287, 5.0))
    o.append(_dimv(265, ay, ay + ah, "55", ext_from=ax + aw))
    o.append(T(270, ay + ah + 12, "0", 8.2))
    o.append(_dimh(ax, hx1 + 6, 198, "8", ext_from=ax + ah))
    o.append(_dimh(ax, ax + aw, 206, "225", ext_from=ax + ah))
    o.append(T(hx2 - 8, 199, "217", 8.0))
    o.append(T(ax, 231, "LETTER HEIGHT – 10mm", 8.8))
    o.append(T(ax, 249, "MATERIAL – AL. ANODISED", 8.8))

    # ---------------- TYPE-C : 74 x 18, 2 holes
    cx0, cy0, cw, ch = 361.9, 138.0, 154.1, 31.4
    o.append(_plate_rect(cx0, cy0, cw, ch, [(cx0 + 12, cy0 + ch / 2), (cx0 + cw - 12, cy0 + ch / 2)]))
    o.append(T(352, 92, "4.0 mm Dia(2x)", 8.4))
    o.append(T(352, 103, "HOLES", 8.4))
    o.append(L(400, 105, cx0 + 12, cy0 + 9, 0.8) + D.ah(cx0 + 12, cy0 + 9, 68, 5.0))
    o.append(T(482, 92, "DESCRIPTION", 8.4, "middle"))
    o.append(_circled(566, 89, 4))
    o.append(L(470, 98, 440, 124, 0.8) + D.ah(440, 124, 303, 5.0))
    o.append(_dimv(532, cy0, cy0 + ch, "18", ext_from=cx0 + cw))
    o.append(T(537, cy0 + ch + 12, "0", 8.2))
    o.append(_dimh(cx0, cx0 + 6, 206, "5", ext_from=cy0 + ch))
    o.append(T(cx0 + 70, 197, "69", 8.0))
    o.append(T(cx0 + 120, 197, "74", 8.0))
    o.append(T(cx0, 231, "LETTER HEIGHT", 8.8))
    o.append(T(cx0, 249, "MATERIAL – AL.ANODISED", 8.8))

    # ---------------- TYPE-E : 37 x 18, 2 holes
    ex0, ey0, ew, eh = 676.0, 138.0, 86.7, 31.4
    o.append(_plate_rect(ex0, ey0, ew, eh, [(ex0 + 12, ey0 + eh / 2), (ex0 + ew - 12, ey0 + eh / 2)]))
    o.append(T(660, 92, "4.0 mm Dia(2x)", 8.4))
    o.append(T(660, 103, "HOLES", 8.4))
    o.append(L(708, 105, ex0 + 12, ey0 + 9, 0.8) + D.ah(ex0 + 12, ey0 + 9, 68, 5.0))
    o.append(T(812, 92, "DESCRIPTION", 8.4, "middle"))
    o.append(_circled(890, 89, 4))
    o.append(L(792, 98, 770, 124, 0.8) + D.ah(770, 124, 302, 5.0))
    o.append(_dimv(793, ey0, ey0 + eh, "18", ext_from=ex0 + ew))
    o.append(T(798, ey0 + eh + 12, "0", 8.2))
    o.append(T(ex0 - 2, 199, "0", 8.0))
    o.append(T(ex0 + 26, 199, "35", 8.0))
    o.append(T(ex0 + 56, 199, "33.5", 8.0))
    o.append(T(ex0 + 62, 236, "37", 8.0))
    o.append(L(ex0, ey0 + eh, ex0, 211, 0.6) + L(ex0 + ew, ey0 + eh, ex0 + ew, 211, 0.6) + L(ex0, 211, ex0 + ew, 211, 0.7))
    o.append(T(ex0, 252, "LETTER HEIGHT", 8.8))
    o.append(T(ex0, 270, "MATERIAL – AL.ANODISED", 8.8))

    # ---------------- TYPE G1–G4 (3SA)
    o.append(T(1100, 58, "( 3SA )", 9.0))
    o.append(T(1090, 86, "( 3SL )", 9.0))
    o.append(_round_plate(1052, 112, "G1", 0))
    o.append(T(1012, 108, "G1", 9.4, "end"))
    o.append(_round_plate(1006, 172, "G2", 90))
    o.append(T(968, 182, "G2", 9.4, "end"))
    o.append(_round_plate(1122, 172, "G3", -90))
    o.append(T(1160, 165, "G3", 9.4))
    o.append(_round_plate(1068, 212, "G4", 0))
    o.append(T(1030, 222, "G4", 9.4, "end"))
    o.append(_circled(953, 72, 4))
    o.append(T(967, 84, "DESCRIPTION", 8.4))
    o.append(T(978, 69, "4.0 mm Dia(2x)", 8.4))
    o.append(L(966, 84, 992, 150, 0.8) + D.ah(992, 150, 76, 5.0))
    o.append(T(929, 258, "LETTER HEIGHT–", 8.8))
    o.append(T(929, 276, "MATERIAL – AL.ANODISED", 8.8))

    # ================================================================== second band: B D F G5–G7
    # ---------------- TYPE-B : 105 x 37, 2 holes, feeder details
    bx0, by0, bw, bh = 48.5, 430.0, 194.9, 57.2
    o.append(R(bx0, by0, bw, bh, 1.0))
    o.append(R(bx0 + 22, by0 + 10, bw - 44, bh - 20, 0.7))
    o.append(L(bx0 + 22, by0 + bh - 10, bx0 + bw - 22, by0 + bh - 10, 0.7))
    o.append(_hole(bx0 + 11, by0 + bh / 2, 3.0))
    o.append(_dash_line(bx0 + 28, by0 + 21, bx0 + bw - 28, by0 + 21))
    o.append(_dash_line(bx0 + 28, by0 + 35, bx0 + bw - 28, by0 + 35))
    o.append(T(32, 372, "4.0 mm Dia(2x)", 8.4))
    o.append(T(32, 383, "HOLES", 8.4))
    o.append(L(82, 385, bx0 + 11, by0 + 22, 0.8) + D.ah(bx0 + 11, by0 + 22, 68, 5.0))
    o.append(T(125, 365, "FEEDER NO", 8.4, "middle") + _circled(186, 363, 1))
    o.append(L(140, 369, 112, 404, 0.8) + D.ah(112, 404, 296, 5.0))
    o.append(T(156, 412, "FEEDER DESCRIPTION", 7.4, "middle"))
    o.append(_circled(224, 398, 4))
    o.append(L(210, 402, 150, 426, 0.8) + D.ah(150, 426, 319, 5.0))
    o.append(T(214, 377, "FEEDER TYPE", 8.4))
    o.append(_circled(296, 374, 2))
    o.append(L(278, 382, 208, 420, 0.8) + D.ah(208, 420, 313, 5.0))
    o.append(T(44, 531, "FEEDER RATING", 8.0))
    o.append(_circled(128, 524, 3))
    o.append(L(112, 518, 86, 466, 0.8) + D.ah(86, 466, 262, 5.0))
    o.append(_dimv(265, by0, by0 + bh, "37", ext_from=bx0 + bw))
    o.append(T(271, by0 + bh + 12, "0", 8.2))
    o.append(T(bx0, 496, "6", 8.0))
    o.append(T(bx0 + 40, 496, "99", 8.0))
    o.append(T(bx0 + 130, 496, "105", 8.0))
    o.append(L(bx0, by0 + bh, bx0, 506, 0.6) + L(bx0 + bw, by0 + bh, bx0 + bw, 506, 0.6) + L(bx0, 506, bx0 + bw, 506, 0.7))
    o.append(T(bx0, 553, "LETTER HEIGHT – 3mm", 8.8))
    o.append(T(bx0, 569, "MATERIAL – AL. ANODISED", 8.8))

    # ---------------- TYPE-D : 52 x 18, 2 holes
    dx0, dy0, dw, dh = 369.1, 421.0, 148.8, 55.6
    o.append(_plate_rect(dx0, dy0, dw, dh, [(dx0 + 12, dy0 + 30), (dx0 + dw - 12, dy0 + 30)], dash_y=dy0 + 42))
    o.append(T(352, 388, "4.0 mm Dia(2x)", 8.4))
    o.append(T(352, 399, "HOLES", 8.4))
    o.append(L(400, 401, dx0 + 12, dy0 + 20, 0.8) + D.ah(dx0 + 12, dy0 + 20, 63, 5.0))
    o.append(T(486, 388, "DESCRIPTION", 8.4, "middle"))
    o.append(_circled(560, 385, 4))
    o.append(L(470, 394, 440, 426, 0.8) + D.ah(440, 426, 297, 5.0))
    o.append(_dimv(530, dy0, dy0 + dh, "18", ext_from=dx0 + dw))
    o.append(T(536, dy0 + dh + 12, "0", 8.2))
    o.append(T(dx0 - 6, dy0 + dh + 15, "0", 8.0))
    o.append(T(dx0 + 40, dy0 + dh + 15, "4", 8.0))
    o.append(T(dx0 + 70, dy0 + dh + 15, "48", 8.0))
    o.append(T(dx0 + 108, dy0 + dh + 15, "52", 8.0))
    o.append(L(dx0, dy0 + dh, dx0, dy0 + dh + 18, 0.6) + L(dx0 + dw, dy0 + dh, dx0 + dw, dy0 + dh + 18, 0.6) + L(dx0, dy0 + dh + 18, dx0 + dw, dy0 + dh + 18, 0.7))
    o.append(T(dx0, 521, "LETTER HEIGHT– 3 mm", 8.8))
    o.append(T(dx0, 545, "MATERIAL – AL.ANODISED", 8.8))

    # ---------------- TYPE-F : 105 x 37, 2 holes, board description
    fx0, fy0, fw, fh = 663.4, 430.0, 182.8, 57.2
    o.append(R(fx0, fy0, fw, fh, 1.0))
    o.append(_hole(fx0 + 11, fy0 + fh / 2, 3.0))
    o.append(_hole(fx0 + fw - 11, fy0 + fh / 2, 3.0))
    o.append(_dash_line(fx0 + 26, fy0 + fh / 2, fx0 + fw - 26, fy0 + fh / 2))
    o.append(T(640, 372, "4.0 mm Dia(2x)", 8.4))
    o.append(T(640, 383, "HOLES", 8.4))
    o.append(L(692, 385, fx0 + 11, fy0 + 22, 0.8) + D.ah(fx0 + 11, fy0 + 22, 68, 5.0))
    o.append(T(790, 360, "BOARD DESCRIPTION", 8.4, "middle"))
    o.append(_circled(880, 352, 4))
    o.append(L(830, 364, 760, 410, 0.8) + D.ah(760, 410, 318, 5.0))
    o.append(_dimv(858, fy0, fy0 + fh, "37", ext_from=fx0 + fw))
    o.append(T(864, fy0 + fh + 12, "0", 8.2))
    o.append(T(fx0, 496, "6", 8.0))
    o.append(T(fx0 + 40, 496, "99", 8.0))
    o.append(T(fx0 + 130, 496, "105", 8.0))
    o.append(L(fx0, fy0 + fh, fx0, 506, 0.6) + L(fx0 + fw, fy0 + fh, fx0 + fw, 506, 0.6) + L(fx0, 506, fx0 + fw, 506, 0.7))
    o.append(T(fx0, 536, "LETTER HEIGHT– 4 mm", 8.8))
    o.append(T(fx0, 554, "MATERIAL –AL.ANODISED", 8.8))

    # ---------------- TYPE G5–G7 (3SB1)
    o.append(T(1100, 342, "(3SB1)", 9.0))
    o.append(_round_plate(1058, 372, "G5", 0))
    o.append(T(1018, 368, "G5", 9.4, "end"))
    o.append(_round_plate(1004, 434, "G6", 90))
    o.append(T(966, 444, "G6", 9.4, "end"))
    o.append(_round_plate(1104, 434, "G7", -90))
    o.append(T(1150, 427, "G7", 9.4))
    o.append(_circled(953, 336, 4))
    o.append(T(962, 346, "DESCRIPTION", 8.4))
    o.append(T(978, 333, "4.0 mm Dia(2x)", 8.4))
    o.append(L(964, 348, 986, 413, 0.8) + D.ah(986, 413, 76, 5.0))
    o.append(T(940, 494, "LETTER HEIGHT 2.5 mm", 8.6))
    o.append(T(929, 517, "MATERIAL – AL.ANODISED", 8.8))

    # ================================================================== nameplate register table
    tb_top, tb_hdr, tb_bot = 579.4, 701.3, 1287.8
    cols = [5.8, 82.6, 204.5, 326.4, 447.8, 787.2, 847.7, 908.6, 995.5, 1185.6]
    o.append(L(5.8, tb_top, 1185.6, tb_top, 1.2))
    o.append(L(5.8, tb_hdr, 1185.6, tb_hdr, 1.0))
    o.append(L(5.8, tb_bot, 1185.6, tb_bot, 1.2))
    for x in cols:
        o.append(L(x, tb_top, x, tb_bot, 0.9))
    hdrs = [["SR.", "NO."], ["FEEDER", "NO."], ["FEEDER", "TYPE"], ["FEEDER", "RATING"],
            ["DESCRIPTION", "IN CAPITALS"], ["N.P.", "TYPE"], ["QTY."], ["EQ.", "DESIG."], ["REMARKS"]]
    for i, lines in enumerate(hdrs):
        cx = (cols[i] + cols[i + 1]) / 2
        if len(lines) == 1:
            o.append(T(cx, 653, lines[0], 10.0, "middle"))
        else:
            o.append(T(cx, 625, lines[0], 10.0, "middle"))
            o.append(T(cx, 653, lines[1], 10.0, "middle"))
        if i == 4:
            o.append(_circled(cx, 678, 4, 6.6))
        if i in (1, 2, 3):
            o.append(_circled(cx + 22, 664, {1: 1, 2: 2, 3: 3}[i], 6.2))
    o.append(T(35, 733, "1", 10.5))
    o.append(T(615, 735, "REFER THE ATTACHED LIST", 11.0, "middle", spacing="0.6"))

    # notes
    o.append(T(20, 1306, "NOTES:-1.NAME PLATES TYPE G1-G8 ARE MOUNTED EXACTLY AS SHOWN ABOVE. ENGRAVING IS DONE TO SUIT THIS POSITION.", 8.4))
    o.append(T(96, 1329, "2.NAME PLATES ARE ENGRAVED EXACTLY AS SHOWN UNLESS OTHERWISE MENTIONED.", 8.4))
    o.append(T(96, 1352, "3.ALL DIMENSIONS ARE IN mm, UNLESS OTHERWISE SPECIFIED.", 8.4))
    return "".join(o)


# ---------------------------------------------------------------------------
# N117 — nameplate list
# ---------------------------------------------------------------------------
COLS = [11.5, 79.7, 164.6, 266.4, 368.6, 731.0, 884.2, 985.9, 1178.4]


def _desc_lines(desc, width=36):
    """Wrap the feeder description the way the nameplate list does (max 2 lines)."""
    d = re.sub(r"\s*\+\s*", "+", str(desc or "").strip())
    if len(d) <= width:
        return [d]
    parts = d.split("+")
    line1 = parts[0]
    for idx, p in enumerate(parts[1:], start=1):
        cand = line1 + "+" + p
        if len(cand) <= width:
            line1 = cand
        else:
            rest = "+".join([p] + parts[idx + 1:])
            if len(rest) > width:
                sp = rest.rfind(" ", 0, width + 4)
                if sp > 0:
                    return [line1 + "+" + rest[:sp].strip(), rest[sp + 1:].strip()]
            return [line1, "+" + rest]
    return [d]


def _n117(project):
    o = [T(28, 28, "NAMEPLATE:-", 14.5)]
    top, hbot, bot = 67.7, 158.4, 1221.6
    o.append(L(COLS[0], top, COLS[-1], top, 1.1))
    o.append(L(COLS[0], hbot, COLS[-1], hbot, 1.0))
    o.append(L(COLS[0], bot, COLS[-1], bot, 1.1))
    for x in COLS:
        o.append(L(x, top, x, bot, 0.9))
    hdr = [("SL", "NO"), ("FEEDER", "LOC"), ("FEEDER", "TYPE"), ("FEEDER", "RATING"),
           ("DESCRIPTION", None), ("NP", "TYPE"), ("WIRING", "SCHEME"), ("CABLE SIZE", "IN SQ.MM")]
    for i, (a, b) in enumerate(hdr):
        cx = (COLS[i] + COLS[i + 1]) / 2
        if b is None:
            o.append(T(cx, 118, a, 10.5, "middle"))
        else:
            o.append(T(cx, 105, a, 10.5, "middle"))
            o.append(T(cx, 129, b, 10.5, "middle"))
    o.append(T(733.5, 186, "TYPE-A(BOARD NP)", 9.8))
    feeders = [f for f in G.all_feeders(project) if not G.is_empty(f)]
    n = len(feeders)
    y_base = 241.0
    # 16 feeders use the measured 62.33 row pitch; other counts share the table height evenly
    step = 62.33 if n <= 16 else max(40.0, (bot - y_base - 25.0) / n)
    for i, f in enumerate(feeders):
        yb = y_base + i * step
        tag = G.location_tag(f)
        ftype = G.comp(f)
        rating = "2KVA" if (f.get("type") == "CT") else (f"{int(f.get('ratingA'))}A" if f.get("ratingA") is not None else "TBC")
        o.append(T(36 if i < 9 else 31, yb, str(i + 1), 9.6, "middle"))
        o.append(T(108, yb, tag, 9.6))
        o.append(T(198, yb, ftype, 9.6))
        o.append(T(295, yb, rating, 9.6))
        lines = _desc_lines(f.get("description"))
        if len(lines) == 1:
            o.append(T(374, yb, lines[0], 9.6))
        else:
            o.append(T(374, yb - 6, lines[0], 9.6))
            o.append(T(374, yb + 13, lines[1], 9.6))
        o.append(T(733.5, yb, "TYPE-B(FDR NP)", 9.2))
        o.append(T(914, yb, str(f.get("wiring") or ""), 9.6))
        o.append(T(1032, yb, G.short_cable(f), 9.6))
    return "".join(o)