"""GA series — ST031-F14: index sheet + front view with panel fixing plan (PFP).

Geometry follows the approved golden drawing set (A3 landscape, 1680 x 1188 units):
  SH 1  index (summary of amendments)
  SH 2  front view panels 1-5, panel fixing plan, feeder table, notes, bottom cable entry, legend
  SH 3  front view panels 6-9, panel fixing plan, feeder table, bottom cable entry, legend
"""
from __future__ import annotations

import re

from . import drafting as D
from . import golden_common as G
from . import golden_ga_detail as GD
from .drafting import T, L, R, C, POLY, a3_sheet, hatch, wrap_svg

# measured front-view / plan geometry (units per mm)
S = 0.1910
X0 = 283.2
Y_FLOOR = 636.0
BUS_TOP_MM = 2375.0
DEV_HI_MM = 2055.0
DEV_LO_MM = 295.0
BASE_MM = 75.0
TOP_HATCH_U = 10.6              # hatched top cap drawn above the 2375 outline
PLAN_TOP = 812.0
PLAN_H = 213.8                  # 1120 mm plan depth
PLAN_S = PLAN_H / 1120.0
HATCH_Y0, HATCH_Y1 = 59.0, 476.0   # mm from plan top (rear hatched block)
DOOR_Y0, DOOR_Y1 = 512.0, 929.0    # mm from plan top (front door block)
RX0, RX1 = 1155.4, 1644.5


def Y(mm):
    return Y_FLOOR - mm * S


# ---------------------------------------------------------------------------
# Sheet plan
# ---------------------------------------------------------------------------
def ga_pages(project):
    panels = project["model"]["panels"]
    ids = [p["id"] for p in panels]
    conf = G.series_conf("ga")
    if G.is_pcc2(project):
        pages = [[pid for pid in pg if pid in ids] for pg in conf.get("pages", [])]
        covered = {pid for pg in pages for pid in pg}
        if pages and all(pages) and covered == set(ids):
            return pages
    # generic: split the board into front-view sheets of up to 4400 mm — the width of the
    # sample's first sheet (1000 + 4 x 850), which ends just before the right-hand column
    out, cur, w = [], [], 0
    for p in panels:
        if cur and w + p["widthMm"] > 4400:
            out.append(cur)
            cur, w = [], 0
        cur.append(p["id"])
        w += p["widthMm"]
    if cur:
        out.append(cur)
    return out or [[]]


def sheets(project):
    out = [{"n": 1, "kind": "index", "title": "Index — summary of amendments"}]
    for i, pg in enumerate(ga_pages(project)):
        label = f"Panels {pg[0]}–{pg[-1]}" if pg else "Front view"
        out.append({"n": i + 2, "kind": "front", "title": f"Front view + PFP — {label}", "panels": pg})
    return out


def render(project, view, sheet_no):
    conf = G.series_conf("ga")
    sh = sheets(project)
    sheet_no = max(1, min(len(sh), int(sheet_no or 1)))
    ctx = G.meta_ctx(project, "ga", sheet_no, len(sh))
    item, work = G.sheet_meta_vals(project, conf)
    ctx.update({"work": work, "details": conf.get("details", ""), "item": item})
    if sheet_no == 1:
        ctx["descr"] = "INDEX"
        body = G.index_body(G.INDEX_LETTERS_GA)
        return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), "GA index sheet")
    page = ga_pages(project)[sheet_no - 2]
    body = _front_page(project, view, page, sheet_no, len(sh), conf)
    return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), f"GA front view and panel fixing plan, sheet {sheet_no}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _plan_groups(project, page_ids, conf):
    panels = G.panel_map(project)
    if G.is_pcc2(project):
        groups = []
        for grp in conf.get("planGroups", []):
            keep = [pid for pid in grp if pid in page_ids]
            if keep:
                groups.append(keep)
        covered = {pid for grp in groups for pid in grp}
        if not covered.symmetric_difference(set(page_ids)):
            # keep page order; merge consecutive single groups only if config says so
            order = {pid: i for i, pid in enumerate(page_ids)}
            return sorted(groups, key=lambda g: order[g[0]])
    return [[pid] for pid in page_ids]


def ga_tag(f):
    """Location tag shown on the front view: CT feeders carry their panel location (7F3, 8F3)."""
    return G.location_tag(f)


def _feeder_table_rows(project, page_ids, sheet_no):
    by_code = {}
    order = []
    for pid in page_ids:
        for f in G.panel_feeders(project, pid):
            code = G.comp(f)
            if code in by_code:
                by_code[code]["qty"] += 1
                continue
            by_code[code] = {"type": code, "rating": G.feeder_type_label(f), "module": G.module_size(f), "qty": 1}
            order.append(code)
    conf_order = (G.series_conf("ga").get("feederTableOrder") or {}).get(str(sheet_no)) or []
    if conf_order:
        rank = {c: i for i, c in enumerate(conf_order)}
        order.sort(key=lambda c: (rank.get(c, 999), order.index(c)))
    return [by_code[c] for c in order]


def _dim_chain(segs, y, above=True, size=9.0, tick=6.0, ext=None):
    """Chain dimension: segs = [(x_left, x_right, label), ...] contiguous."""
    s = []
    if not segs:
        return ""
    s.append(L(segs[0][0], y, segs[-1][1], y, 0.8))
    for xl, xr, lab in segs:
        s.append(L(xl, y - tick, xl, y + 2.5, 0.8))
        if xr - xl >= 16:
            s.append(D.ah(xl, y, 180, 6.2))
            s.append(D.ah(xr, y, 0, 6.2))
        if lab not in (None, ""):
            ty = y - 3.5 if above else y + 12.5
            s.append(T((xl + xr) / 2, ty, lab, size, "middle"))
    s.append(L(segs[-1][1], y - tick, segs[-1][1], y + 2.5, 0.8))
    if ext is not None:
        for x in sorted({round(a, 2) for a, _, _ in segs} | {round(segs[-1][1], 2)}):
            yy0, yy1 = ext(x) if callable(ext) else ext
            if yy0 is not None:
                s.append(L(x, yy0, x, yy1, 0.5))
    return "".join(s)


def _plan_groups_and_segs(project, page_ids, conf):
    return _plan_groups(project, page_ids, conf)


# ---------------------------------------------------------------------------
# Front view + PFP page
# ---------------------------------------------------------------------------
def _front_page(project, view, page_ids, sheet_no, total, conf):
    m = project["model"]
    c = m["construction"]
    panels = G.panel_map(project)
    page_panels = [panels[pid] for pid in page_ids]
    widths = [p["widthMm"] for p in page_panels]
    groups = _plan_groups(project, page_ids, conf)

    xs = [X0]
    for w in widths:
        xs.append(xs[-1] + w * S)
    bx0, bx1 = xs[0], xs[-1]
    pmap = {pid: (xs[i], xs[i + 1]) for i, pid in enumerate(page_ids)}

    out = []
    y_top, y_floor = Y(BUS_TOP_MM), Y(0.0)
    y_dev_hi, y_dev_lo, y_base = Y(DEV_HI_MM), Y(DEV_LO_MM), Y(BASE_MM)

    # ---------------- headings ----------------
    out.append(T(153, 104, "PANEL Nos", 13, spacing=0.6))
    out.append(T(153, 140, "FRONT VIEW", 13, spacing=0.6))
    out.append(L(168, 146, 268, 146, 1.1))

    # ---------------- panel number bubbles ----------------
    for p in page_panels:
        px0, px1 = pmap[p["id"]]
        cx = (px0 + px1) / 2
        out.append(C(cx, 102, 11.5, 0.9))
        out.append(T(cx, 106.2, str(p.get("number") or p["id"].rstrip("F")), 10.5, "middle"))

    # ---------------- height datum axis ----------------
    dx = 196.3
    out.append(L(dx, y_top, dx, y_floor, 0.7))
    for mm_val, lab in ((2375, "2375"), (2055, "2055"), (295, "295"), (75, "75"), (0, "0")):
        yy = Y(mm_val)
        out.append(L(dx - 5, yy, dx + 5, yy, 0.7))
        out.append(T(dx - 8, yy + 3.4, lab, 9.0, "end"))
        out.append(L(dx + 5, yy, bx0 - 2, yy, 0.4))

    # ---------------- board outline and zones ----------------
    # top hatched cap (above the 2375 outline)
    out.append(R(bx0, y_top - TOP_HATCH_U, bx1 - bx0, TOP_HATCH_U, 0.8))
    out.append(hatch(bx0, y_top - TOP_HATCH_U, bx1 - bx0, TOP_HATCH_U, 4.0, 45, 0.5, both=True))
    # base hatched band (0..75)
    out.append(hatch(bx0, y_base, bx1 - bx0, y_floor - y_base, 4.0, 45, 0.5, both=True))
    out.append(R(bx0, y_top, bx1 - bx0, y_floor - y_top, 1.4))
    out.append(L(bx0, y_base, bx1, y_base, 0.9))
    out.append(L(bx0, Y(125), bx1, Y(125), 0.55))
    out.append(L(bx0, Y(150), bx1, Y(150), 0.5, dash="6 3"))
    out.append(L(bx0, y_dev_hi, bx1, y_dev_hi, 1.1))
    out.append(L(bx0, y_dev_lo, bx1, y_dev_lo, 1.1))

    # top chamber rails + lifting hooks
    out.append(L(bx0 + 1, y_top + 16.5, bx1 - 1, y_top + 16.5, 0.8))
    out.append(L(bx0 + 12, y_top + 30.5, bx1 - 2, y_top + 30.5, 0.6))
    for grp in groups:
        gx = pmap[grp[0]][0]
        if gx > bx0 + 0.5:
            out.append(C(gx + 7.5, y_top + 15.0, 3.6, 0.8))
            out.append(L(gx, y_top + 16.5, gx, y_top + 32, 0.8))
            out.append(L(gx, y_top + 30.5, gx + 16, y_top + 30.5, 0.8))
    # tower-lamp leader + lifting note on the first sheet
    if sheet_no == 2 and len(xs) > 2:
        lamp_x = xs[1]
        out.append(f'<polygon points="{lamp_x + 0.5:.1f},{y_top - 3:.1f} {lamp_x - 6:.1f},{y_top - 15:.1f} {lamp_x + 7:.1f},{y_top - 15:.1f}" fill="{D.INK}"/>')
        out.append(L(lamp_x, y_top - 15, lamp_x, y_top - 22, 0.6))
        out.append(L(lamp_x, y_top - 22, lamp_x + 16, y_top - 22, 0.6))
        out.append(T(lamp_x + 20, y_top - 17, "TOWER LAMP", 9.5))
        hook_x = xs[3] if len(xs) > 3 else xs[2]
        out.append(L(hook_x, y_top - 3, hook_x, y_top - 14, 0.7))
        out.append(L(hook_x, y_top - 14, hook_x - 8, y_top - 28, 0.6))
        out.append(L(hook_x - 8, y_top - 28, hook_x - 62, y_top - 28, 0.6))
        out.append(T(hook_x - 62, y_top - 33, "LIFTING", 9.5))
        out.append(T(hook_x - 62, y_top - 22, "ARRANGEMENT", 9.5))
        # board nameplate (VB) symbol at the top-left of panel 1
        vx, vy = bx0 + 22, y_top - 25
        out.append(C(vx, vy, 11, 0.8, fill="#ffffff"))
        out.append(T(vx, vy + 3.5, "VB", 9.5, "middle"))
        out.append(L(vx, vy + 11, vx, y_top, 0.6))
        # phase label and hatch mark
        out.append(T(xs[0] + 8, y_top + 14, "L1,L2,L3", 9.0))
        for k in range(3):
            out.append(L(xs[0] + 46 + k * 5, y_top + 8 + k * 5, xs[0] + 62 + k * 5, y_top + 8 + k * 5, 0.6))
        out.append(T(xs[0] + 16, y_top + 30, "#", 9.0))
        out.append(T(xs[0] + 7, Y(230), "VL", 9.0))
        out.append(T(xs[0] + 7, Y(195), "E", 9.0))
        out.append(T(xs[0] + 50, Y(230), "VL", 9.0))
        # vertical dimension 320 / 75 at the top of panel 1 (tower lamp height)
        vdx = bx0 + 70
        out.append(L(vdx, y_top, vdx, Y(2310), 0.5))
        out.append(T(vdx - 4, (y_top + Y(2310)) / 2 + 3, "320", 8.5, "end", rotate=-90))
        out.append(T(vdx + 6, y_top + 26, "75", 8.5, rotate=-90))

    # ---------------- per-panel content ----------------
    for p in page_panels:
        pid = p["id"]
        px0, px1 = pmap[pid]
        pw = px1 - px0
        dropper = pid in ("7F", "8F") or bool(p.get("cableDropper"))
        content_r = px1 - 20.0 if dropper else px1
        feeders = G.panel_feeders(project, pid)
        if dropper:
            sx0 = px1 - 15.0
            out.append(R(sx0, Y(2290), px1 - sx0, Y(DEV_LO_MM) - Y(2290), 0.8, fill="#ffffff"))
            cx, cy = (sx0 + px1) / 2, (Y(2290) + y_dev_lo) / 2
            out.append(f'<text x="{cx + 3:.1f}" y="{cy:.1f}" font-size="8.4" fill="{D.INK}" font-family="{D.FONT}" '
                       f'letter-spacing="2.2" text-anchor="middle" transform="rotate(90 {cx:.1f} {cy:.1f})">VERTICAL  CABLE  DROPPER</text>')
        # module scale: one tick every 80 mm (1M) down the left edge of the panel
        # (golden sample prints it on the narrow 7F/8F/9F columns; other boards get it on every panel)
        if pid in ("7F", "8F", "9F") or not G.is_pcc2(project):
            mm = DEV_HI_MM
            while mm >= DEV_LO_MM - 0.1:
                out.append(L(px0, Y(mm), px0 + 8.2, Y(mm), 0.55))
                mm -= 80.0
        acb = [f for f in feeders if f.get("type") == "ACB"]
        if len(acb) >= 2:
            # two ACB feeders side by side, each in its own half column
            mid = (px0 + px1) / 2
            out.append(L(mid, y_dev_hi, mid, y_dev_lo, 0.9))
            for i, f in enumerate(acb[:2]):
                col_l = px0 if i == 0 else mid
                col_r = mid if i == 0 else px1
                top_mm = DEV_HI_MM
                out.append(T(col_l + 7, y_dev_hi + 14.5, G.comp(f), 10.5))
                out.append(T(col_r - 7, y_dev_hi + 14.5, ga_tag(f), 10.5, "end"))
                mods = f.get("modules") or 10
                div_mm = top_mm - mods * 80.0
                y_div = Y(div_mm)
                if div_mm > DEV_LO_MM + 10:
                    out.append(L(col_l, y_div, col_r, y_div, 0.85))
                else:
                    y_div = y_dev_lo
                GD.draw_compartment(out, project, f, col_l, y_dev_hi, col_r, y_div, tall=(mods >= 20))
        elif len(acb) == 1:
            f = acb[0]
            out.append(T(px0 + 7, y_dev_hi + 14.5, G.comp(f), 10.5))
            out.append(T(content_r - 7, y_dev_hi + 14.5, ga_tag(f), 10.5, "end"))
            mods = f.get("modules") or 10
            div_mm = DEV_HI_MM - mods * 80.0
            y_div = Y(div_mm) if div_mm > DEV_LO_MM + 10 else y_dev_lo
            if div_mm > DEV_LO_MM + 10:
                out.append(L(px0, y_div, content_r, y_div, 0.85))
            if pid == "1F":
                for yy in (Y(150),):
                    out.append(L(px0, yy, content_r, yy, 0.5, dash="6 3"))
            GD.draw_compartment(out, project, f, px0, y_dev_hi, content_r, y_div, tall=True)
        else:
            cum = 0.0
            for k, f in enumerate(feeders):
                top_mm = DEV_HI_MM - cum * 80.0
                mods = f.get("modules") or 7
                cum += mods
                bot_mm = DEV_HI_MM - cum * 80.0
                if k > 0:
                    out.append(L(px0, Y(top_mm), content_r, Y(top_mm), 0.85))
                ly = Y(top_mm) + 14.5
                out.append(T(px0 + 7, ly, G.comp(f), 10.5))
                out.append(T(content_r - 7, ly, ga_tag(f), 10.5, "end"))
                GD.draw_compartment(out, project, f, px0, Y(top_mm), content_r, Y(bot_mm))

    # ---------------- protective earth symbol (right side) ----------------
    ex, ey = bx1 + 14, Y(210)
    out.append(R(ex, ey - 8, 15, 16, 0.8))
    out.append(C(ex + 7.5, ey, 4.2, 0.8))
    out.append(L(ex + 7.5, ey + 8, ex + 7.5, ey + 16, 0.8))
    for i, hw in enumerate((8, 5.5, 3)):
        out.append(L(ex + 7.5 - hw, ey + 16 + i * 3.4, ex + 7.5 + hw, ey + 16 + i * 3.4, 0.8))

    # ---------------- panel width / cumulative width rows ----------------
    y_pw, y_cum = 666.2, 691.2
    out.append(T(150, y_pw - 3, "PANEL WIDTH", 11.0))
    out.append(T(150, y_cum + 1, "CUM. WIDTH", 11.0))
    spans = []
    for grp in groups:
        gx0, gx1 = pmap[grp[0]][0], pmap[grp[-1]][1]
        spans.append((gx0, gx1, sum(panels[pid]["widthMm"] for pid in grp)))
    segs = [(a, b, str(wmm)) for a, b, wmm in spans]
    out.append(_dim_chain(segs, y_pw, above=True, size=9.2))
    for a, b, _ in spans:
        out.append(L(a, y_floor + 1, a, y_pw + 3, 0.5))
    out.append(L(bx1, y_floor + 1, bx1, y_pw + 3, 0.5))
    # cumulative line
    out.append(L(bx0, y_cum, bx1, y_cum, 0.8))
    out.append(D.ah(bx0, y_cum, 180, 6.2))
    out.append(D.ah(bx1, y_cum, 0, 6.2))
    out.append(L(bx0, y_cum - 5, bx0, y_cum + 3, 0.8))
    out.append(L(bx1, y_cum - 5, bx1, y_cum + 3, 0.8))
    cum0 = _cum_before(project, panels, page_ids, conf)
    out.append(T(bx0, y_cum + 13.5, str(int(cum0)), 9.2, "middle"))
    out.append(T(bx1, y_cum + 13.5, str(int(cum0 + sum(widths))), 9.2, "middle"))

    # ---------------- PFP heading + plan ----------------
    out.append(T(150, 748, "PANEL FIXING", 11.0))
    out.append(L(168, 753, 290, 753, 1.0))
    out.append(T(150, 780, "PLAN", 11.0))
    out.append(L(168, 785, 213, 785, 1.0))
    out.append(_plan_view(project, page_panels, page_ids, groups, pmap, sheet_no))

    # ---------------- right-hand column ----------------
    out.append(_right_column(project, view, page_ids, sheet_no))
    return "".join(out)


def _cum_before(project, panels, page_ids, conf):
    """Cumulative board width before this page (from the leading 'CUM. WIDTH' value)."""
    first = page_ids[0]
    if G.is_pcc2(project):
        if first in ("1F",):
            return 0
        if first in ("6F",):
            return 4400
    # generic: sum widths of panels that appear on earlier GA pages
    pages = ga_pages(project)
    cum = 0
    for pg in pages:
        if pg and pg[0] == first:
            break
        cum += sum(panels[pid]["widthMm"] for pid in pg)
    return cum


# ---------------------------------------------------------------------------
# Panel fixing plan (PFP)
# ---------------------------------------------------------------------------
def _plan_view(project, page_panels, page_ids, groups, pmap, sheet_no):
    panels = G.panel_map(project)
    out = []
    top, bottom = PLAN_TOP, PLAN_TOP + PLAN_H
    gx0, gx1 = pmap[page_ids[0]][0], pmap[page_ids[-1]][1]

    def PX(mm):
        return mm * PLAN_S

    # --- group outlines and inner blocks
    strips = []          # (x0, x1) dropper strips
    spans = []
    for grp in groups:
        a, b = pmap[grp[0]][0], pmap[grp[-1]][1]
        spans.append((a, b, sum(panels[pid]["widthMm"] for pid in grp)))
        out.append(R(a, top, b - a, PLAN_H, 0.9))
        droppers = [pid for pid in grp if pid in ("7F", "8F") or panels[pid].get("cableDropper")]
        if not droppers:
            bl, br = a + PX(50), b - PX(50)
            _plan_block(out, bl, br, top)
        else:
            for pid in grp:
                pxs, pxe = pmap[pid]
                pw = pxe - pxs
                if pid in droppers and len(grp) > 1:
                    bl = pxs + PX(50)
                    br = pxe - PX(150)
                    stx0, stx1 = pxe - PX(120), pxe - PX(2)
                    strips.append((stx0, stx1))
                    _plan_block(out, bl, br, top)
                elif len(grp) == 1:
                    bl, br = pxs + PX(50), pxe - PX(50)
                    _plan_block(out, bl, br, top)
                    if pid in droppers:
                        stx0, stx1 = pxe - PX(140), pxe - PX(30)
                        strips.append((stx0, stx1))
                else:
                    # non-dropper panels inside a mixed group (not present in the golden set)
                    bl, br = pxs + PX(50), pxe - PX(50)
                    _plan_block(out, bl, br, top)
    # dropper strips (white, full height of hatch+door blocks)
    sty0 = top + PX(HATCH_Y0)
    sty1 = top + PX(DOOR_Y1)
    for sx0, sx1 in strips:
        out.append(R(sx0, sty0, sx1 - sx0, sty1 - sty0, 0.8, fill="#ffffff"))

    # --- fixing hole "+" marks (75 mm from each group edge)
    for grp in groups:
        a, b = pmap[grp[0]][0], pmap[grp[-1]][1]
        for hx in (a + PX(75), b - PX(75)):
            for hy in (top, bottom):
                out.append(L(hx - 3.2, hy, hx + 3.2, hy, 0.8))
                out.append(L(hx, hy - 3.2, hx, hy + 3.2, 0.8))

    # --- top chain: 50 | group-100 | 100 | group-100 | ... | 50
    y_topc = top - 22.5
    segs = [(spans[0][0], spans[0][0] + PX(50), "50")]
    for i, (a, b, wmm) in enumerate(spans):
        if i > 0:
            segs.append((spans[i - 1][1] - PX(50), a + PX(50), "100"))
        segs.append((a + PX(50), b - PX(50), str(int(wmm - 100))))
    segs.append((spans[-1][1] - PX(50), spans[-1][1], "50"))
    out.append(_dim_chain(segs, y_topc, above=True, size=9.2, tick=6.0))
    for x in sorted({round(s[0], 2) for s in segs} | {round(segs[-1][1], 2)}):
        out.append(L(x, y_topc - 5, x, top, 0.5))

    # --- bottom chain: 75 | group-150 | 150 | group-150 | ... | 75
    y_botc = bottom + 23.5
    segs = [(spans[0][0], spans[0][0] + PX(75), "75")]
    for i, (a, b, wmm) in enumerate(spans):
        if i > 0:
            segs.append((spans[i - 1][1] - PX(75), a + PX(75), "150"))
        segs.append((a + PX(75), b - PX(75), str(int(wmm - 150))))
    segs.append((spans[-1][1] - PX(75), spans[-1][1], "75"))
    out.append(_dim_chain(segs, y_botc, above=False, size=9.2, tick=6.0))
    for x in sorted({round(s[0], 2) for s in segs} | {round(segs[-1][1], 2)}):
        out.append(L(x, bottom, x, y_botc + 4, 0.5))

    # --- depth datum axis on the left
    ax = 196.3
    out.append(L(ax, top, ax, bottom, 0.7))
    depths = []
    for grp in groups:
        # depth of the group = first panel's depth (golden groups are equal-depth or first defines the block)
        for pid in grp:
            d = panels[pid]["depthMm"]
            if d not in depths:
                depths.append(d)
    depths.sort(reverse=True)
    for i, d in enumerate(depths):
        for j, val in enumerate((d, d - 30, d - 65)):
            yy = top + 8 + i * 30 + j * 8
            out.append(L(ax - 4, yy, ax + 4, yy, 0.6))
            out.append(T(ax - 8, yy + 3, str(val), 8.6, "end"))
    for val, yy in (("65", bottom - 22), ("30", bottom - 10), ("0", bottom + 1)):
        out.append(L(ax - 4, yy - 3, ax + 4, yy - 3, 0.6))
        out.append(T(ax - 8, yy, val, 8.6, "end"))

    # --- notes on SH 2 (fixing hole, outline, cable opening)
    if sheet_no == 2 and len(groups) >= 4:
        a4, b4 = pmap[groups[3][0]][0], pmap[groups[3][-1]][1]
        ht = top + PX(HATCH_Y0)
        hb = top + PX(HATCH_Y1)
        # leader from the first fixing hole of group 4 up to the note block
        hx0, hy0 = a4 + PX(75), top
        nx, ny = a4 - 24, top - 88
        out.append(T(nx, ny, "14 × 25 MM OBLONG HOLE FOR M10", 9.0))
        out.append(L(nx, ny + 4, nx + 222, ny + 4, 0.9))
        out.append(T(nx, ny + 18, "BOLT FOR FIXING FOUNDATION", 9.0))
        out.append(L(nx + 99, ny + 22, nx + 99, ny + 76, 0.5))
        out.append(T(a4 - 88, top - 54, "OUTLINE OF SW.BOARD WITHOUT DOOR/COVERS", 9.0))
        out.append(L(a4 - 28, top - 51, a4 - 28, top, 0.5))
        out.append(L(a4 - 28, top - 51, a4 - 6, top - 51, 0.5))
        # cable opening marker inside the 4th group's hatched block
        cx, cy = (a4 + b4) / 2 + 6, (ht + hb) / 2 + 10
        out.append(C(cx, cy, 2.6, 0.8, fill="#000"))
        # label kept below the top dimension chain so it never collides with the chain figures
        out.append(L(cx, cy, cx - 14, ht - 13, 0.5))
        out.append(L(cx - 14, ht - 13, cx - 44, ht - 13, 0.5))
        out.append(T(cx - 44, ht - 15, "CABLE OPENING", 9.0))
        out.append(L(a4, ht - 10, a4, top, 0.5))
    return "".join(out)


def _plan_block(out, bl, br, top):
    hy0, hy1 = top + HATCH_Y0 * PLAN_S, top + HATCH_Y1 * PLAN_S
    dy0, dy1 = top + DOOR_Y0 * PLAN_S, top + DOOR_Y1 * PLAN_S
    out.append(R(bl, hy0, br - bl, hy1 - hy0, 0.8))
    out.append(hatch(bl, hy0, br - bl, hy1 - hy0, 4.6, 45, 0.5))
    out.append(R(bl, dy0, br - bl, dy1 - dy0, 0.8))


# ---------------------------------------------------------------------------
# Right column: feeder table, notes, bottom cable entry, legend
# ---------------------------------------------------------------------------
def _fmt_bus(config):
    if not str(config or "").strip() or "TBC" in str(config).upper():
        return "TBC"
    nums = re.findall(r"\d+", str(config or ""))
    if len(nums) >= 4:
        return "X".join(nums[:4])          # 2 x 2 x 160 x 10  -> 2X2X160X10
    if len(nums) == 3:
        return "X".join(nums[:3])          # 2 x 80 x 10       -> 2X80X10
    return str(config or "").upper().replace(" ", "").replace("×", "X")


def _material_short(material):
    m = str(material or "").upper()
    if "COPPER" in m:
        return "CU"
    if "ALUM" in m:
        return "AL"
    if not m.strip() or "TBC" in m:
        return "TBC"
    return (m[:2] or "-")


def _aux_size(config):
    """'5 × 5 mm' -> '5X5 MM'."""
    nums = re.findall(r"\d+", str(config or ""))
    if len(nums) >= 2:
        return f"{nums[0]}X{nums[1]} MM"
    return str(config or "").upper().replace(" ", "").replace("×", "X")


def _right_column(project, view, page_ids, sheet_no):
    m = project["model"]
    panels = G.panel_map(project)
    page_panels = [panels[pid] for pid in page_ids]
    out = [L(RX0, 40.8, RX0, 1086.2, 0.9)]

    # ---------------- feeder table ----------------
    cols = [1155.4, 1239.4, 1429.4, 1485.6, 1525.9, 1606.1, 1644.5]
    top = 40.8
    head_b = 108.5
    rh = 22.56
    rows = _feeder_table_rows(project, page_ids, sheet_no)
    n_rows = max(len(rows), 7)
    bottom = head_b + n_rows * rh
    out.append(R(RX0, top, RX1 - RX0, bottom - top, 1.0))
    for cx in cols[1:-1]:
        out.append(L(cx, top, cx, bottom, 0.8))
    out.append(L(RX0, head_b, RX1, head_b, 0.9))
    heads = [("FEEDER", "TYPE"), ("FEEDER", "RATING"), ("MODULE", "SIZE"), ("DOOR", "TYPE"),
             ("POWER", "CABLE", "NO.OF CORES", "X SIZE"), ("FEEDER", "QTY.ON", "THIS", "PAGE")]
    for i, lines in enumerate(heads):
        cx = (cols[i] + cols[i + 1]) / 2
        for j, line in enumerate(lines):
            out.append(T(cx, top + 11.0 + j * (10.4 if len(lines) > 2 else 13.0), line, 8.4, "middle"))
    for r, row in enumerate(rows):
        yy = head_b + r * rh
        if r > 0:
            out.append(L(RX0, yy, RX1, yy, 0.6))
        by = yy + 15.3
        out.append(T((cols[0] + cols[1]) / 2, by, row["type"], 8.8, "middle"))
        rating = str(row["rating"])
        rsize = 8.6 if len(rating) <= 20 else 8.0
        out.append(T(cols[1] + 6, by, rating, rsize))
        out.append(T((cols[2] + cols[3]) / 2, by, row["module"], 8.6, "middle"))
        out.append(T((cols[3] + cols[4]) / 2, by, "***", 8.6, "middle"))
        out.append(T((cols[4] + cols[5]) / 2, by, "***", 8.6, "middle"))
        out.append(T((cols[5] + cols[6]) / 2, by, str(row["qty"]), 8.8, "middle"))
    y = bottom + 13.0
    out.append(T(1161, y, "ALL DIMENSIONS IN (mm). 1M = 80mm", 9.2))
    out.append(T(1163, y + 20, "***REFER NAME PLATE LIST", 9.2))

    # ---------------- notes (SH 2 only) ----------------
    if sheet_no == 2:
        out.append(T(1160, 604, "NOTE:", 11.0))
        bx, by0 = 1164, 612
        out.append(f'<rect x="{bx}" y="{by0}" width="17" height="66" rx="5" fill="none" stroke="{D.INK}" stroke-width="0.8"/>')
        out.append(T(bx + 8.5, by0 + 16, "1)", 9.5, "middle"))
        lines = ["IN ORDER TO OBTAIN THE SWITCHBOARD'S TOTAL", "DIMENSIONS, ADD 50MM TO THE LENGTH & TO THE",
                 "DEPTH INDICATED. THIS IS ON ACCOUNT OF THE", "DOORS & SIDE COVERS OF THE SWITCHBOARD."]
        for i, line in enumerate(lines):
            out.append(T(1194, by0 + 16 + i * 17.5, line, 9.4))
        bx2, by2 = 1174, 706
        out.append(f'<rect x="{bx2}" y="{by2}" width="15" height="44" rx="4" fill="none" stroke="{D.INK}" stroke-width="0.8"/>')
        out.append(T(bx2 + 7.5, by2 + 15, "*", 10, "middle"))
        out.append(T(bx2 + 7.5, by2 + 31, "*", 10, "middle"))
        out.append(T(1212, by2 + 12, "1H7–1H9 TOWER LAMP SHALL BE MOUNTED ON TOP OF THE PANEL", 9.4))
        out.append(T(1212, by2 + 28, "AS REQUESTED.", 9.4))
        out.append(T(1420, 648, "", 9))

    # ---------------- bottom cable entry ----------------
    out.append(T(1160, 830.5, "BOTTOM CABLE ENTRY", 11.2, spacing=0.4))
    bcols = [1155.4, 1235.0, 1323.4, 1433.8, 1643.5]
    btop, hh, brh = 842.9, 24.0, 24.5
    n = 4
    bbot = btop + hh + n * brh
    out.append(R(RX0, btop, 1643.5 - RX0, bbot - btop, 0.95))
    for cx in bcols[1:-1]:
        out.append(L(cx, btop, cx, bbot, 0.75))
    out.append(L(RX0, btop + hh, 1643.5, btop + hh, 0.9))
    for i, h in enumerate(["C.BUS #", "PANELS", "SIZE", "BUS BAR DETAILS"]):
        out.append(T((bcols[i] + bcols[i + 1]) / 2, btop + 16.5, h, 8.8, "middle"))
    bus = m.get("busbars", {})
    aux = _aux_size((bus.get("aux") or {}).get("configuration"))
    main_cfg = _fmt_bus((bus.get("main") or {}).get("configuration"))
    earth_cfg = _fmt_bus((bus.get("earth") or {}).get("configuration"))
    main_mat = _material_short((bus.get("main") or {}).get("material"))
    earth_mat = _material_short((bus.get("earth") or {}).get("material"))
    all_panels = m["panels"]
    prange = f"{all_panels[0].get('number', 1)}–{all_panels[-1].get('number', len(all_panels))}"
    brows = [
        ("B1–B2", prange, f"{aux}/CU", ("L1,L2,L3", f"{main_cfg} {main_mat}")),
        ("B3–B4", prange, f"{aux}/CU", ("EARTH", f"{earth_cfg} {earth_mat}")),
        ("", "", "", None), ("", "", "", None),
    ]
    for r, (bus_no, pan, size, detail) in enumerate(brows):
        ry = btop + hh + r * brh
        if r > 0:
            out.append(L(RX0, ry, 1643.5, ry, 0.6))
        by = ry + 16.0
        out.append(T((bcols[0] + bcols[1]) / 2, by, bus_no, 8.8, "middle"))
        out.append(T((bcols[1] + bcols[2]) / 2, by, pan, 8.8, "middle"))
        out.append(T((bcols[2] + bcols[3]) / 2, by, size, 8.8, "middle"))
        if detail:
            out.append(T(bcols[3] + 13, by, detail[0], 8.8))
            out.append(T(1626, by, detail[1], 8.8, "end"))

    # ---------------- legend table ----------------
    lcols = [1155.4, 1233.5, 1346.0, 1426.0, 1643.5]
    ltop, lhh, lrh = 963.8, 24.5, 24.0
    lrows = 5
    lbot = ltop + lhh + lrows * lrh
    out.append(R(RX0, ltop, 1643.5 - RX0, lbot - ltop, 0.95))
    for cx in lcols[1:-1]:
        out.append(L(cx, ltop, cx, lbot, 0.75))
    out.append(L(RX0, ltop + lhh, 1643.5, ltop + lhh, 0.85))
    for r in range(1, lrows + 1):
        out.append(L(RX0, ltop + lhh + r * lrh, 1643.5, ltop + lhh + r * lrh, 0.75))
    hy = ltop + 16.5
    out.append(T((lcols[0] + lcols[1]) / 2, hy, "DEPTH", 8.8, "middle"))
    out.append(T((lcols[1] + lcols[2]) / 2, hy, "PANEL Nos.", 8.8, "middle"))
    out.append(T((lcols[2] + lcols[3]) / 2, hy, "VL / VB", 8.8, "middle"))
    out.append(T(lcols[3] + 11, hy, "VENTILATION LOUVER/BOX", 8.8))
    # depth rows
    depth_map = {}
    for p in page_panels:
        num = str(p.get("number") or p["id"].rstrip("F"))
        depth_map.setdefault(int(p["depthMm"]), []).append(num)
    dlist = sorted(depth_map.items(), key=lambda kv: -kv[0])
    if len(dlist) >= 2:
        dlist = dlist + [(560, [])]
    row_y = lambda r: ltop + lhh + r * lrh + 16.0
    for r, (d, nums) in enumerate(dlist[:3]):
        out.append(T((lcols[0] + lcols[1]) / 2, row_y(r), str(d), 8.8, "middle"))
        out.append(T((lcols[1] + lcols[2]) / 2, row_y(r), ",".join(nums), 8.8, "middle"))
    # symbols column
    scx = (lcols[2] + lcols[3]) / 2
    out.append(R(scx - 24.2, ltop + lhh + 8.5, 48.5, 9.8, 0.8))
    out.append(f'<polygon points="{scx:.1f},{ltop + lhh + lrh + 19.5:.1f} {scx - 7:.1f},{ltop + lhh + lrh + 6.5:.1f} {scx + 7:.1f},{ltop + lhh + lrh + 6.5:.1f}" fill="{D.INK}"/>')
    out.append(C(scx, ltop + lhh + 2 * lrh + 12.5, 7.6, 0.8))
    out.append(T(scx, ltop + lhh + 3 * lrh + 16.5, "***", 10.5, "middle", "bold"))
    labels = ["BOARD NAME PLATE", "TRANSPORT SEPARATION", "PANEL Nos.", "BUS TRUNKING"]
    for r, lab in enumerate(labels):
        out.append(T(lcols[3] + 11, row_y(r + 1), lab, 8.8))
    return "".join(out)
