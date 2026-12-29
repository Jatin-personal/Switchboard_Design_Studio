"""DL series — ST031-L05: door layout index, legends and per-door schematic sheets.

Follows the golden door-layout standard:
  SH 1  index (A-Z) with the schematic note
  SH 2  legend sheet part 1 (door-mounted devices and lamps)
  SH 3  legend sheet part 2 (protection relays, hooter)
  SH 4  doors D21, D22, D23
  SH 5  doors D24, D25, D26
  SH 6  doors D27, D28, D29
  SH 7  doors D1, D2 (MCCB and control-transformer hinged doors)
"""
from __future__ import annotations

from . import drafting as D
from . import golden_common as G
from . import golden_symbols as SY
from .drafting import T, L, R, C, E, a3_sheet, wrap_svg, wrap

DOOR_W, DOOR_H = 334.0, 723.4
DOOR_TOP = 224.6


# ---------------------------------------------------------------------------
# Sheet plan
# ---------------------------------------------------------------------------
def door_specs(project):
    if G.is_golden(project):
        return dict(G.standard().get("doors", {}))
    # generic project: derive doors from the model's door code on each feeder
    specs = {}
    for f in G.all_feeders(project):
        code = str(f.get("door") or "").strip().upper()
        if not code:
            continue
        code = code if code.startswith("D") else f"D{code}"
        spec = specs.setdefault(code, {"feederTypes": [], "breaker": "3WT", "style": "full",
                                       "lamps": ["H1", "H0", "H4", "H5", "H6", "H7", "H8", "H9", "H10", "H11", "H12", "H13", "H14", "H15", "S0"],
                                       "lamps2": [], "meters": ["P1", "P4", "P21"], "selectors": ["S11", "S12", "S13"],
                                       "relayCols": [["K55", "K56"], ["K21"], ["K29"]]})
        if G.comp(f) not in spec["feederTypes"]:
            spec["feederTypes"].append(G.comp(f))
        if f.get("type") == "MCCB":
            spec.update({"breaker": "3VJ", "style": "mccb", "lamps": ["H1", "H0", "H4"], "meters": ["P1"], "selectors": ["S11"], "relayCols": []})
        elif f.get("type") == "CT":
            spec.update({"breaker": "3RV", "style": "trafo", "lamps": ["H1", "H0", "H4"], "meters": [], "selectors": [], "relayCols": []})
    for spec in specs.values():
        spec["feederTypes"] = ",".join(spec["feederTypes"])
    return specs


def assignments(project):
    """door code -> feeder tags actually placed on that door in the current model."""
    out = {}
    for f in G.all_feeders(project):
        code = str(f.get("door") or "").strip().upper()
        if not code:
            continue
        if not code.startswith("D"):
            code = f"D{code}"
        out.setdefault(code, []).append(f.get("tag", ""))
    return out


def sheets(project):
    conf = G.series_conf("dl")
    specs = door_specs(project)
    if G.is_golden(project) and conf.get("sheets"):
        base = []
        for i, sd in enumerate(conf["sheets"]):
            d = dict(sd, n=i + 1)
            if not d.get("title"):
                if d["kind"] == "index":
                    d["title"] = "Index — summary of amendments"
                elif d["kind"] == "legend":
                    d["title"] = "Legend sheet — " + ("door devices and lamps" if int(d.get("part", 1)) == 1 else "protection relays, hooter")
                else:
                    d["title"] = "Door layout — " + ", ".join(d.get("doors", []))
            base.append(d)
        return base
    base = [{"n": 1, "kind": "index", "title": "Index — summary of amendments"},
            {"n": 2, "kind": "legend", "part": 1, "title": "Legend sheet — door devices"},
            {"n": 3, "kind": "legend", "part": 2, "title": "Legend sheet — relays"}]
    codes = list(specs.keys())
    for i in range(0, len(codes), 3):
        base.append({"n": len(base) + 1, "kind": "doors", "doors": codes[i:i + 3],
                     "title": "Door layouts " + ", ".join(codes[i:i + 3])})
    return base


def render(project, view, sheet_no):
    sh = sheets(project)
    sheet_no = max(1, min(len(sh), int(sheet_no or 1)))
    sd = sh[sheet_no - 1]
    total = len(sh)
    ctx = G.meta_ctx(project, "dl", sheet_no, total)
    conf = G.series_conf("dl")
    kind = sd["kind"]
    if kind == "index":
        ctx["descr"] = "INDEX"
        body = G.index_body(G.INDEX_LETTERS_DL, note=True, note_lines=wrap(conf.get("note", ""), 62))
        body += T(1040, 966, "NOTE: THIS IS ONLY A SCHEMATIC NOT-TO-SCALE REPRESENTATION OF DOOR", 9.6) if False else ""
        # the note sits bottom-right on the golden index sheet
        lines = wrap(conf.get("note", ""), 58)
        for i, line in enumerate(lines):
            body += T(980, 978 + i * 13, line, 8.8)
        return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), "Door layout index sheet")
    if kind == "legend":
        if int(sd.get("part", 1)) == 1:
            body = _legend_part1(conf)
        else:
            body = _legend_part2(conf)
        return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), "Door layout legend sheet")
    body = _doors_sheet(project, sd.get("doors", []), conf)
    return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), "Door layout sheet " + ", ".join(sd.get("doors", [])))


# ---------------------------------------------------------------------------
# Legend sheet — part 1
# ---------------------------------------------------------------------------
def _icon_acb(cx, cy, kind):
    s = [R(cx - 54, cy - 44, 108, 88, 1.0), R(cx - 34, cy - 32, 68, 64, 0.9)]
    s.append(T(cx - 27, cy - 18, "Q10", 10, "start"))
    s.append(C(cx - 12, cy - 3, 5.5, 0.9))
    s.append(T(cx + 12, cy + 25, kind, 12, "middle"))
    return "".join(s)


def _icon_mccb(cx, cy, label="Q10", handle_dir=1, size=30):
    h = size / 2
    s = [T(cx - h, cy - h - 6, label, 10, "middle"), R(cx - h, cy - h, size, size, 0.9), C(cx, cy, size * 0.36, 0.9)]
    # operating handle
    s.append(R(cx + handle_dir * (h - 2) - (46 if handle_dir < 0 else 0) + (0 if handle_dir > 0 else 0), cy - 3, 46, 6, 0.8))
    return "".join(s)


def _icon_meter(cx, cy, w, h, letter):
    return R(cx - w / 2, cy - h / 2, w, h, 1.0) + T(cx, cy + 4, letter, 11, "middle")


def _legend_item(symbol, sx, lx, y, label, sub=None):
    return symbol + T(lx, y, label, 11.5, "start") + (T(lx, y + 17, sub, 10.5, "start") if sub else "")


def _legend_part1(conf):
    out = [T(840, 92, "LEGEND SHEET", 17, "middle", "bold", spacing=1.0)]
    out.append(L(840 - 85, 100, 840 + 85, 100, 1.2))

    # ---------- left column: door devices ----------
    sx, lx = 185, 330
    y = 210
    out.append(_legend_item(_icon_acb(sx, y, "3WT"), sx, lx, y - 8, "AIR CIRCUIT BREAKER (3WT)"))
    y += 165
    out.append(_legend_item(_icon_acb(sx, y, "3WA"), sx, lx, y - 8, "AIR CIRCUIT BREAKER (3WA)"))
    y += 140
    out.append(_legend_item(_icon_mccb(sx - 20, y, "Q10", 1), sx, lx, y - 2, "MOLDED CASE CIRCUIT BREAKER (3VJ)"))
    y += 72
    out.append(_legend_item(_icon_mccb(sx - 20, y, "Q12", 1, 24), sx, lx, y - 2, "MOTOR PROTECTION CIRCUIT BREAKER"))
    y += 72
    out.append(_legend_item(_icon_meter(sx, y, 34, 34, ""), sx, lx, y - 2, "MULTIFUNCTION METER"))
    y += 72
    out.append(_legend_item(SY.tnc(sx, y, 26), sx, lx, y + 2, "TNC (TRIP-NEUTRAL-CLOSE) SWITCH"))
    y += 72
    out.append(_legend_item(SY.selector(sx, y, 30, twin=False), sx, lx, y + 2, "2 WAY (LOCAL/REMOTE) SELECTOR SWITCH"))
    y += 68
    out.append(_legend_item(SY.selector(sx, y, 30, twin=True), sx, lx, y + 2, "2 WAY  SELECTOR SWITCH"))
    y += 62
    out.append(_legend_item(SY.selector(sx, y, 30, twin=True), sx, lx, y + 2, "2 WAY  SELECTOR SWITCH"))
    y += 68
    out.append(_legend_item(SY.annunciator(sx - 6, y + 4, 46, 40), sx, lx, y + 6, "8 WINDOW ANNUNCIATOR"))

    # ---------- middle column: meters, selectors, lamps, push buttons ----------
    sx, lx = 735, 860
    rows_m = [
        (150, SY.meter(sx, 150, 30, 28, "A"), "ANALOG AMMETER"),
        (200, SY.selector(sx, 200, 20, twin=False), "AMMETER SELECTOR SWITCH"),
        (252, SY.meter(sx, 252, 30, 28, "V"), "ANALOG VOLTMETER"),
        (304, SY.selector(sx, 304, 20, twin=False), "VOLTMETER SELECTOR SWITCH"),
        (362, SY.tower_lamp(sx, 362, 11, 34), "TOWER LAMPS", "1H7,1H8,1H9"),
        (434, SY.tower_lamp(sx, 434, 11, 34), "TOWER LAMPS", "2H7,2H8,2H9"),
    ]
    for row in rows_m:
        yv, sym, lab = row[0], row[1], row[2]
        sub = row[3] if len(row) > 3 else None
        out.append(_legend_item(sym, sx, lx, yv - 2, lab, sub))
    lamps_m = [
        ("H10", "BRK. IN TEST POSN (WHITE)"),
        ("H11", "BRK. IN SERVICE POSN (YELLOW)"),
        ("H12", "CONTROL SUPPLY HEALTHY (RED)"),
        ("H13", "FEEDER HEALTHY (WHITE)"),
        ("H14", "51G TRIP (AMBER)"),
        ("H15", "51N TRIP (AMBER)"),
    ]
    y = 512
    for code, lab in lamps_m:
        out.append(T(sx, y - 10, code, 9.5, "middle"))
        out.append(SY.lamp(sx, y + 4, 14))
        out.append(T(lx, y + 4, lab, 11.5))
        y += 62
    # emergency stop and trip-circuit healthy push buttons
    out.append(T(sx, y - 20, "S0", 9.5, "middle"))
    out.append(C(sx, y, 11, 0.9) + C(sx, y, 4.5, 0.8, fill="#000"))
    out.append(T(lx, y + 2, "EMERG. STOP PB", 11.5))
    y += 66
    out.append(T(sx, y - 20, "S5", 9.5, "middle"))
    out.append(SY.pb(sx, y, 16, "S5"))
    out.append(T(lx, y + 2, "TRIP CKT. HEALTHY PB", 11.5))

    # ---------- right column: indicator lamps ----------
    sx, lx = 1250, 1370
    y = 150
    rows_r = [
        ("H1", "BREAKER ON (RED)"), ("H0", "BREAKER OFF (GREEN)"), ("H4", "TRIP (AMBER)"),
        ("H5", "TRIP CKT. HEALTHY (WHITE)"), ("H6", "SPRING CHARGED (RTC) (BLUE)"),
        ("H7", "L1-ON (RED)"), ("H8", "L2-ON (YELLOW)"), ("H9", "L3-ON (BLUE)"),
        ("3H7", "L1-ON (RED)"), ("3H8", "L2-ON (YELLOW)"), ("3H9", "L3-ON (BLUE)"),
        ("4H7", "L1-ON (RED)"), ("4H8", "L2-ON (YELLOW)"), ("4H9", "L3-ON (BLUE)"),
    ]
    for code, lab in rows_r:
        out.append(T(sx, y - 10, code, 9.5, "middle"))
        out.append(SY.lamp(sx, y + 4, 14))
        out.append(T(lx, y + 4, lab, 11.5))
        y += 61

    # note
    ny = 1002
    out.append(T(560, ny, "NOTE: THIS IS ONLY A SCHEMATIC NOT-TO-SCALE REPRESENTATION OF DOOR", 10.2))
    out.append(T(560, ny + 15, "TO INDICATE THE EQUIPMENT MOUNTED THEREON. THE ACTUAL MOUNTING", 10.2))
    out.append(T(560, ny + 30, "POSITION ARE SUBJECT TO CHANGE DURING DETAILED DESIGN", 10.2))
    return "".join(out)


# ---------------------------------------------------------------------------
# Legend sheet — part 2 (protection relays and hooter)
# ---------------------------------------------------------------------------
def _legend_part2(conf):
    out = [T(840, 100, "LEGEND SHEET", 17, "middle", "bold", spacing=1.0)]
    out.append(L(840 - 85, 108, 840 + 85, 108, 1.2))
    items = [
        (200, 300, "K55", "P3U30", 74, 48, "NUMERICAL PROTECTION RELAY", "(P3U30)"),
        (320, 300, "K21", "VAJH13", 58, 36, "MASTER TRIP RELAY", None),
        (440, 300, "K56", "CDG11", 62, 40, "STANDBY EARTH FAULT RELAY", None),
        (560, 300, "K21", "VAJH23", 58, 36, "MASTER TRIP RELAY", None),
        (200, 880, "H21", "HOOTER", 50, 38, "ELECTRONIC HOOTER", None),
    ]
    for y, sx, code, label, w, h, text, sub in items:
        out.append(T(sx, y - 22, code, 10, "middle"))
        out.append(R(sx - w / 2, y - h / 2, w, h, 1.0))
        out.append(T(sx, y + 3, label, 8.5, "middle"))
        out.append(T(sx + 95 if sx < 600 else sx + 70, y + 2, text, 11.5, "start"))
        if sub:
            out.append(T(sx + 95, y + 20, sub, 11.5, "start"))
    ny = 1002
    out.append(T(560, ny, "NOTE: THIS IS ONLY A SCHEMATIC NOT-TO-SCALE REPRESENTATION OF DOOR", 10.2))
    out.append(T(560, ny + 15, "TO INDICATE THE EQUIPMENT MOUNTED THEREON. THE ACTUAL MOUNTING", 10.2))
    out.append(T(560, ny + 30, "POSITION ARE SUBJECT TO CHANGE DURING DETAILED DESIGN", 10.2))
    return "".join(out)


# ---------------------------------------------------------------------------
# Door sheets
# ---------------------------------------------------------------------------
def _notch(x, y, direction=1):
    """Small break line used on hinged-door schematics."""
    pts = [(x, y - 7), (x + 5 * direction, y - 3), (x - 5 * direction, y + 3), (x, y + 7)]
    return D.POLY(pts, 0.9)


def _door_header(cx, spec, code, assigned, top):
    """Feeder-type text above the door + door-type oval (golden header layout)."""
    s = [T(cx, top, spec.get("feederTypes", ""), 12, "middle")]
    s.append(E(cx, top + 46, 25, 13, 1.0))
    s.append(T(cx, top + 50, code, 11, "middle"))
    return "".join(s)


def _acb_door(cx, spec, code, assigned):
    top = DOOR_TOP
    s = []
    x0, x1 = cx - DOOR_W / 2, cx + DOOR_W / 2
    s.append(R(x0, top, DOOR_W, DOOR_H, 1.25))
    # tower lamp symbol on top right corner
    s.append(SY.tower_lamp(x1 - 12, top - 16, 10, 28))
    s.append(T(x1 - 12, top - 36, "***", 8, "middle"))
    # breaker compartment
    s.append(T(x0 + 26, top + 26, "Q10", 12, "start"))
    kind = spec.get("breaker", "3WT")
    if kind == "3WA":
        s.append(R(x0 + 58, top + 48, 214, 214, 1.0))
        s.append(T(cx, top + 102, "3WA", 15, "middle"))
        s.append(R(cx - 78, top + 118, 156, 138, 0.9))
        s.append(R(cx - 66, top + 130, 132, 114, 0.9))
        s.append(R(cx - 54, top + 142, 108, 90, 0.9))
        s.append(C(cx, top + 186, 8.5, 0.9))
    else:
        s.append(R(x0 + 64, top + 48, 202, 214, 1.0))
        s.append(T(cx, top + 94, "3WT", 15, "middle"))
        s.append(R(cx - 78, top + 108, 156, 142, 0.9))
        s.append(R(cx - 66, top + 120, 132, 118, 0.9))
        s.append(R(cx - 54, top + 132, 108, 94, 0.9))
        s.append(C(cx - 2, top + 176, 8.5, 0.9))
    # separator
    sep_y = top + 282
    s.append(L(x0, sep_y, x1, sep_y, 1.1))
    # lamps
    lamps = list(spec.get("lamps", []))
    lamps2 = list(spec.get("lamps2", []))
    ly = sep_y + 38
    if len(lamps) > 16:
        rows = [lamps[: len(lamps) // 2], lamps[len(lamps) // 2:]]
    else:
        rows = [lamps] if lamps else []
    for ri, row in enumerate(rows):
        n = len(row)
        if not n:
            continue
        span = min(292.0, 24.0 * (n - 1)) if n > 1 else 0
        start = cx - span / 2
        yy = ly + ri * 44
        for i, code_l in enumerate(row):
            lx = start + (span * i / (n - 1) if n > 1 else 0)
            s.append(T(lx, yy - 9, code_l, 8.6, "middle"))
            if code_l == "S0":
                s.append(C(lx, yy + 3, 8.5, 0.9) + C(lx, yy + 3, 3.6, 0.8, fill="#000"))
            else:
                s.append(SY.lamp(lx, yy + 3, 12))
    if lamps2:
        yy = ly + (len(rows) * 44 if rows else 0) - 4
        last_xs = []
        if rows:
            last = rows[-1]
            span = min(292.0, 24.0 * (len(last) - 1)) if len(last) > 1 else 0
            start = cx - span / 2
            last_xs = [start + (span * i / (len(last) - 1) if len(last) > 1 else 0) for i in range(len(last))]
        xs2 = last_xs[-len(lamps2):] if len(last_xs) >= len(lamps2) else [cx - 30 + i * 30 for i in range(len(lamps2))]
        for x2, code_l in zip(xs2, lamps2):
            s.append(T(x2, yy - 9, code_l, 8.6, "middle"))
            if code_l == "S0":
                s.append(C(x2, yy + 3, 8.5, 0.9) + C(x2, yy + 3, 3.6, 0.8, fill="#000"))
            else:
                s.append(SY.pb(x2, yy + 3, 14, "S5"))
    # control row: TNC + meters
    meters = list(spec.get("meters", []))
    cy = ly + 72 + max(0, (len(rows) - 1) * 44) + (44 if lamps2 else 0)
    slots = [cx - 118, cx - 48, cx + 16, cx + 86]
    names = ["S14"] + meters
    for i, nm in enumerate(names):
        xx = slots[min(i, len(slots) - 1)]
        s.append(T(xx, cy - 14, nm, 9.5, "middle"))
        if nm == "S14":
            s.append(SY.tnc(xx, cy + 12, 24))
        elif nm == "P1":
            s.append(SY.meter(xx, cy + 10, 34, 30, "A"))
        elif nm == "P4":
            s.append(SY.meter(xx, cy + 10, 34, 30, "V"))
        elif nm == "P21":
            s.append(R(xx - 19, cy - 8, 38, 36, 1.0))
    # selector row
    selectors = list(spec.get("selectors", []))
    sy = cy + 72
    sels = [cx - 38, cx + 16, cx + 86]
    for i, nm in enumerate(selectors):
        xx = sels[min(i, len(sels) - 1)]
        s.append(T(xx, sy - 18, nm, 9.5, "middle"))
        s.append(SY.selector(xx, sy + 4, 26, twin=(nm in ("S13", "S15", "S20"))))
    if "S13" in selectors:
        # handle mark under S13
        xx = sels[min(selectors.index("S13"), len(sels) - 1)]
        s.append(L(xx, sy + 17, xx, sy + 34, 1.6))
    # relay columns
    relay_cols = spec.get("relayCols", [])
    ry = sy + 58
    col_x = [cx - 96, cx - 6, cx + 86]
    for ci, col in enumerate(relay_cols):
        yy = ry
        for code_r in col:
            xx = col_x[min(ci, len(col_x) - 1)]
            s.append(T(xx, yy - 6, code_r, 9.2, "middle"))
            if code_r == "K55":
                s.append(R(xx - 39, yy, 78, 44, 1.0) + T(xx, yy + 26, "P3U30", 9.5, "middle"))
                yy += 58
            elif code_r == "K21":
                s.append(R(xx - 29, yy + 4, 58, 34, 1.0) + T(xx, yy + 25, "VAJH13", 9.0, "middle"))
                yy += 48
            elif code_r == "K56":
                s.append(R(xx - 31, yy + 4, 62, 40, 1.0) + T(xx, yy + 28, "CDG11", 9.5, "middle"))
                yy += 54
            elif code_r == "K29":
                s.append(SY.annunciator(xx, yy + 28, 52, 46))
                yy += 60
            elif code_r == "H21":
                s.append(R(xx - 25, yy + 2, 50, 36, 1.0) + T(xx, yy + 24, "HOOTER", 8.0, "middle"))
                yy += 48
            elif code_r == "K21VAJH23":
                s.append(R(xx - 29, yy + 4, 58, 34, 1.0) + T(xx, yy + 25, "VAJH23", 9.0, "middle"))
                yy += 48
            else:
                s.append(R(xx - 25, yy + 2, 50, 30, 1.0) + T(xx, yy + 22, code_r, 8, "middle"))
                yy += 42
    return "".join(s)


def _mccb_door(cx, spec, code, assigned):
    """D1: twin hinged MCCB doors (LHS / RHS) with circuit-breaker handle, ammeter and lamps."""
    s = [R(cx - 250 + 20, 225, 310, 185, 1.1), R(cx + 20, 225, 310, 185, 1.1)]
    # break notches on outer edges
    s.append(_notch(cx - 230 + 20, 320, 1))
    s.append(_notch(cx + 330 + 20, 320, -1))
    # LHS contents
    lx0 = cx - 230 + 20
    s.append(SY.lamp(lx0 + 28, 268, 12) + T(lx0 + 46, 271, "H1", 8.5))
    s.append(SY.lamp(lx0 + 28, 290, 12) + T(lx0 + 46, 293, "H0", 8.5))
    s.append(SY.lamp(lx0 + 28, 312, 12) + T(lx0 + 46, 315, "H4", 8.5))
    s.append(T(lx0 + 128, 266, "P1", 9.5, "middle"))
    s.append(R(lx0 + 112, 272, 32, 28, 1.0) + T(lx0 + 128, 292, "A", 11, "middle"))
    s.append(T(lx0 + 128, 330, "S11", 9, "middle") + SY.selector(lx0 + 128, 348, 20))
    # LHS breaker (handle to the left)
    bx = lx0 + 240
    s.append(T(bx, 250, "Q10", 10, "middle"))
    s.append(R(bx - 15, 258, 30, 30, 1.0) + C(bx, 273, 11, 0.9))
    s.append(R(bx - 64, 270, 48, 6, 0.9))
    s.append(L(lx0 + 230, 392, lx0 + 262, 392, 1.2))
    # RHS contents (mirrored)
    rx0 = cx + 20
    s.append(T(rx0 + 182, 266, "P1", 9.5, "middle"))
    s.append(R(rx0 + 166, 272, 32, 28, 1.0) + T(rx0 + 182, 292, "A", 11, "middle"))
    s.append(T(rx0 + 182, 330, "S11", 9, "middle") + SY.selector(rx0 + 182, 348, 20))
    s.append(SY.lamp(rx0 + 276, 268, 12) + T(rx0 + 262, 271, "H1", 8.5, "end"))
    s.append(SY.lamp(rx0 + 276, 290, 12) + T(rx0 + 262, 293, "H0", 8.5, "end"))
    s.append(SY.lamp(rx0 + 276, 312, 12) + T(rx0 + 262, 315, "H4", 8.5, "end"))
    bx2 = rx0 + 64
    s.append(T(bx2, 250, "Q10", 10, "middle"))
    s.append(R(bx2 - 15, 258, 30, 30, 1.0) + C(bx2, 273, 11, 0.9))
    s.append(R(bx2 + 16, 270, 48, 6, 0.9))
    s.append(L(rx0 + 34, 392, rx0 + 66, 392, 1.2))
    s.append(T(cx - 135 + 20, 214, spec.get("wiring", "W014"), 11.5, "middle"))
    s.append(T(cx - 170 + 20, 214, "LHS", 11, "middle"))
    s.append(T(cx + 170 + 20, 214, "RHS", 11, "middle"))
    return "".join(s)


def _trafo_door(cx, spec, code, assigned):
    s = [R(cx - 210, 565, 420, 182, 1.1)]
    s.append(_notch(cx - 210, 656, 1))
    s.append(_notch(cx + 210, 656, -1))
    # lamps
    lx = cx - 170
    for i, code_l in enumerate(["H1", "H0", "H4"]):
        yy = 624 + i * 24
        s.append(SY.lamp(lx, yy, 12) + T(lx + 16, yy + 3, code_l, 8.5))
    # Q12 MPCB with handle
    bx = cx + 128
    s.append(T(bx, 592, "Q12", 10, "middle"))
    s.append(R(bx - 15, 600, 30, 30, 1.0) + C(bx, 615, 11, 0.9))
    s.append(R(bx - 66, 612, 50, 6, 0.9))
    s.append(L(cx + 62, 722, cx + 96, 722, 1.2))
    return "".join(s)


def _doors_sheet(project, codes, conf):
    specs = door_specs(project)
    assigned = assignments(project)
    out = []
    out.append(T(150, 122, "FEEDER TYPE :", 15, spacing=0.5))
    out.append(T(150, 162, "DOOR TYPE :", 15, spacing=0.5))
    has_special = any((specs.get(c) or {}).get("style") in ("mccb", "trafo") for c in codes)
    if not has_special:
        for i, code in enumerate(codes):
            cx = 390 + i * 450
            spec = specs.get(code) or {}
            out.append(_door_header(cx, spec, code, assigned.get(code, []), 100))
            out.append(_acb_door(cx, spec, code, assigned.get(code, [])))
        out.append(T(188, 986, conf.get("towerNote", ""), 9.8))
    else:
        # sheet with D1 / D2 style doors: header centred
        for i, code in enumerate(codes):
            spec = specs.get(code) or {}
            if spec.get("style") == "mccb":
                out.append(_door_header(740, spec, code, assigned.get(code, []), 100))
                out.append(_mccb_door(740, spec, code, assigned.get(code, [])))
            elif spec.get("style") == "trafo":
                out.append(T(740, 488, spec.get("feederTypes", ""), 12.5, "middle"))
                out.append(E(740, 540, 25, 13, 1.0) + T(740, 544, code, 11, "middle"))
                out.append(_trafo_door(740, spec, code, assigned.get(code, [])))
            else:
                cx = 390 + i * 450
                out.append(_door_header(cx, spec, code, assigned.get(code, []), 100))
                out.append(_acb_door(cx, spec, code, assigned.get(code, [])))
    # schematic note, bottom right
    ny = 960
    nx = 1088
    out.append(T(nx, ny, "NOTE: THIS IS ONLY A SCHEMATIC NOT-TO-SCALE REPRESENTATION OF DOOR", 9.6))
    out.append(T(nx, ny + 14, "TO INDICATE THE EQUIPMENT MOUNTED THEREON. THE ACTUAL MOUNTING", 9.6))
    out.append(T(nx, ny + 28, "POSITION ARE SUBJECT TO CHANGE DURING DETAILED DESIGN", 9.6))
    return "".join(out)
