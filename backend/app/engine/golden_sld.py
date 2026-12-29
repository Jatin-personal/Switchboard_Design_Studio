"""SLD series — ST031-F14 single line diagram (7 sheets, A3 landscape).

Geometry follows the approved golden drawing set (1680 x 1188 units):
  SH 1  index (summary of amendments)
  SH 2  legend sheet for single line diagram (four columns of symbol + legend)
  SH 3  busbar incomer 1F1 (full metering / protection cluster) + 2F1, 2F2
  SH 4  3F1, 3F2, 4F1, 5F1
  SH 5  6F1, 6F2, 7F2, 7F3 (control transformer 415/240 V)
  SH 6  8F2, 8F3 (control transformer 415/110 V), 9F2, 9F3
  SH 7  9F4

Every glyph is drawn through :mod:`app.engine.symbols` so the SLD, the door
layouts and the GA internal layout share one symbol vocabulary.
"""
from __future__ import annotations

import re

from . import drafting as D
from . import golden_common as G
from . import symbols as SY
from .drafting import T, L, R, C, a3_sheet, wrap_svg, earth_symbol

BUS_TEXT = "415V AC ,4000A, 3PH,3W,50HZ,50KA FOR 1 SEC,AL"
# drop x centres per feeder sheet (measured from the golden sample)
XS = {
    3: [347.0, 790.0, 1196.0],
    4: [378.0, 716.0, 1045.0, 1375.0],
    5: [370.0, 719.0, 1068.0, 1440.0],
    6: [381.0, 755.0, 1071.0, 1408.0],
    7: [377.0],
}
BUS_Y = {3: 141.1, 4: 142.1, 5: 142.1, 6: 142.1, 7: 142.1}
TABLES = {
    3: {"cols": [99.4, 264.0, 676.8, 1090.1, 1643.5], "lines": [693.1, 721.0, 748.8, 777.1, 805.0, 833.3, 921.1]},
    4: {"cols": [100.3, 265.0, 609.6, 954.7, 1291.2, 1644.5], "lines": [694.1, 722.0, 749.8, 778.1, 806.0, 834.3, 922.1]},
    5: {"cols": [101.3, 265.9, 610.6, 955.7, 1292.6, 1645.4], "lines": [695.0, 722.9, 751.2, 779.0, 806.9, 835.2, 923.0]},
    6: {"cols": [101.3, 265.9, 610.6, 955.7, 1292.6, 1645.4], "lines": [695.0, 722.9, 751.2, 779.0, 806.9, 835.2, 923.0]},
    7: {"cols": [101.3, 265.9, 610.6, 955.7, 1292.6, 1645.4], "lines": [695.0, 722.9, 751.2, 779.0, 806.9, 835.2, 923.0]},
}
TABLE_ROWS = ["NO.", "TYPE", "RATING", "DIAGRAM", "SIZE(SQ.MM)", "DESCRIPTION"]


XS_BY_COUNT = {1: [377.0], 2: [376.0, 1010.0], 3: [347.0, 790.0, 1196.0], 4: [378.0, 716.0, 1045.0, 1375.0]}
PAGE_NAMES = ["Incomer, 2F1, 2F2", "3F1, 3F2, 4F1, 5F1", "6F1, 6F2, 7F2, 7F3", "8F2, 8F3, 9F2, 9F3", "9F4"]


def feeder_pages(project):
    """Feeder split across SLD sheets.

    Returns (pages, golden). The Item 110 data set uses the sample page split
    (exact golden geometry per sheet). Any other project is paged adaptively:
    the first sheet carries up to 3 feeders (the incomer takes the wide metering
    cluster), following sheets carry up to 4.
    """
    conf = G.series_conf("sld")
    live = G.live_feeders(project)
    tags = [G.location_tag(f) for f in live]
    if G.is_pcc2(project):
        pages = [[t for t in pg if t in tags] for pg in (conf.get("pages") or [])]
        if pages and all(pages) and [t for pg in pages for t in pg] == tags:
            return pages, True
    pages, cur = [], []
    limit = 3 if (live and live[0].get("isIncomer")) else 4
    for t in tags:
        cur.append(t)
        if len(cur) >= limit:
            pages.append(cur)
            cur = []
            limit = 4
    if cur:
        pages.append(cur)
    return (pages or [[]]), False


def sheets(project):
    out = [{"n": 1, "kind": "index", "title": "Index — summary of amendments"},
           {"n": 2, "kind": "legend", "title": "Legend sheet for single line diagram"}]
    pages, golden = feeder_pages(project)
    for i, pg in enumerate(pages):
        title = ("Single line diagram — " + (PAGE_NAMES[i] if i < len(PAGE_NAMES) else ", ".join(pg))) if golden else ("Single line diagram — " + (", ".join(pg) or "no feeders"))
        out.append({"n": 3 + i, "kind": "feeders", "title": title, "feeders": pg})
    return out


def render(project, view, sheet_no):
    conf = G.series_conf("sld")
    shs = sheets(project)
    sheet_no = max(1, min(len(shs), int(sheet_no or 1)))
    ctx = G.meta_ctx(project, "sld", sheet_no, len(shs), conf)
    item, work = G.sheet_meta_vals(project, conf)
    ctx.update({"work": work, "details": conf.get("details", "SINGLE LINE DIAGRAM"), "item": item})
    if sheet_no == 1:
        ctx["descr"] = "INDEX"
        body = G.index_body(G.INDEX_LETTERS_GA)
        return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), "SLD index sheet")
    if sheet_no == 2:
        body = _legend_page(conf)
        return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), "SLD legend sheet")
    pages, golden = feeder_pages(project)
    page_ids = pages[sheet_no - 3]
    body = _feeder_page(project, sheet_no, page_ids, golden, len(pages))
    return wrap_svg(D.A3_W, D.A3_H, a3_sheet(ctx, body), f"Single line diagram sheet {sheet_no}")


# ---------------------------------------------------------------------------
# SH 2 — legend sheet
# ---------------------------------------------------------------------------
def _relay_icon(x, y, w, h, code, model, code_end=False):
    s = [R(x, y, w, h, 1.0)]
    if model:
        s.append(T(x + w / 2, y + h / 2 + 3.2, model, 7.2, "middle"))
    if code_end:
        s.append(T(x + w - 3, y - 5, code, 8.6, "end"))
    else:
        s.append(T(x + 2, y - 5, code, 8.6, "start"))
    return "".join(s)


def _legend_page(conf):
    o = []
    # heading
    o.append(T(827, 72, conf.get("legendTitle", "LEGEND SHEET FOR SINGLE LINE DIAGRAM"), 14.5, "middle"))
    o.append(L(588, 79, 1066, 79, 1.2))

    # ---------------- column 1: power devices / CT / PT / transformer / relay
    acb = SY.breaker_acb(180, 118, label="Q10", rating=None, tag="", motor=True, height=56)
    o.append(acb["svg"])
    o.append(T(233, 158, "AIR CIRCUIT BREAKER", 10.5))
    mccb = SY.breaker_mccb(180, 262, label="Q10", rating=None, tag="")
    o.append(mccb["svg"])
    o.append(T(233, 315, "MOLDED CASE CIRCUIT BREAKER", 10.5))
    mpcb = SY.breaker_mpcb(180, 400, label="Q13", rating=None, tag="")
    o.append(mpcb["svg"])
    o.append(T(233, 428, "MOTOR PROTECTION CIRCUIT BREAKER", 10.5))
    o.append(SY.mcb_symbol(180, 478, label="MCB", poles="2"))
    o.append(T(233, 503, "MINIATURE CIRCUIT BREAKER", 10.5))
    o.append(SY.ct_circle(180, 600, 8.2))
    o.append(T(233, 604, "3Nos CURRENT TRANSFORMER", 10.5))
    o.append(SY.bus_pt(180, 656, 14.4))
    o.append(T(238, 682, "BUS PT", 10.0))
    o.append(T(237, 700, "415V/√3/110V/√3 SINGLE CORE", 9.2))
    o.append(T(238, 720, "CL:1/3P", 10.0))
    o.append(SY.transformer_2w(180, 746, 15.0))
    o.append(L(180, 740, 180, 746, 0.8) + L(180, 786, 180, 792, 0.8))
    o.append(T(124, 794, "1T30", 9.2))
    o.append(T(236, 797, "415V/240V AC 2KVA CONTROL TRNSFORMER", 9.6))
    o.append(SY.transformer_2w(180, 843, 15.0))
    o.append(L(180, 837, 180, 843, 0.8) + L(180, 883, 180, 889, 0.8))
    o.append(T(126, 891, "T30", 9.2))
    o.append(T(237, 894, "415V/110V AC 2KVA CONTROL TRNSFORMER", 9.6))
    o.append(R(158, 972, 46, 28, 1.0))
    o.append(T(166, 967, "K55", 9.2))
    o.append(T(181, 989, "P3U30", 8.2, "middle"))
    o.append(T(237, 990, "NUMERICAL PROTECTION RELAY", 10.0))

    # ---------------- column 2: meters, control devices, relays, hooter
    # (code, kind, code_top, desc_top, desc lines)
    col2 = [
        ("P1", "meter", "A", 116, 138, ["ANALOG AMMETER"]),
        ("S11", "sel", None, 170, 187, ["AMMETER SELECTOR SWITCH"]),
        ("P4", "meter", "V", 222, 240, ["ANALOG VOLTMETER"]),
        ("S12", "sel", None, 278, 289, ["VOLTMETER SELECTOR SWITCH"]),
        ("P21", "mfm", None, 328, 350, ["MULTIFUNCTION METER"]),
        ("S13", "sel2", None, 388, 405, ["2 WAY (LOCAL/REMOTE) SELECTOR SWITCH"]),
        ("S14", "tnc", None, 458, 482, ["TNC (TRIP-NEUTRAL-CLOSE) SWITCH"]),
        ("S0", "estop", None, 532, 553, ["EMERG. STOP PUSH BUTTON"]),
        ("S15", "sel", None, 600, 615, ["2 WAY SELECTOR SWITCH"]),
        ("K21", "relay", "VAJH13", 666, 688, ["MASTER TRIP RELAY"]),
        ("K56", "relay", "CDG11", 764, 785, ["STANDBY EARTH FAULT REALY"]),
        ("K29", "annun", None, 848, 875, ["8 WINDOW ANNUNCIATOR"]),
        ("H21", "hooter", None, 938, 969, ["ELECTRONIC HOOTER"]),
    ]
    ix = 562.0
    lx = 618.0
    for code, kind, sub, ctop, dtop, lines in col2:
        cb = ctop + 9.0
        db = dtop + 8.0
        o.append(T(ix + 3, cb, code, 9.0))
        if kind == "meter":
            o.append(SY.meter_box(ix, cb + 7, 40, 24, (sub,), size=11.0))
        elif kind == "mfm":
            o.append(SY.meter_box(ix, cb + 7, 38, 25, ("PM130EH", "-PLUS"), size=6.2, line_gap=8.0))
        elif kind == "sel":
            o.append(SY.selector_square(ix + 1, cb + 7, 18.0))
        elif kind == "sel2":
            o.append(SY.selector_2way(ix + 20, cb + 3, 34.0))
        elif kind == "tnc":
            o.append(SY.tnc_switch(ix + 2, cb + 7, 24.0))
        elif kind == "estop":
            o.append(SY.emergency_stop(ix + 13, cb + 4, 8.0))
        elif kind == "relay":
            o.append(R(ix, cb + 9, 40, 22, 1.0) + T(ix + 20, cb + 23, sub, 7.0, "middle"))
        elif kind == "annun":
            o.append(SY.annunciator_box(ix + 8, cb + 12, 42, 36, code="", rows=3, cols=4))
        elif kind == "hooter":
            o.append(R(ix, cb + 12, 42, 28, 1.0) + T(ix + 21, cb + 29, "HOOTER", 8.0, "middle"))
        for j, ln in enumerate(lines):
            o.append(T(lx, db + j * 12.0, ln, 10.5))
    # hooter code above its box (golden H21 above, HOOTER inside)
    o.append(T(ix + 3, 977 - 8, "", 8.0))

    # ---------------- column 3: indicating lamps / push button
    col3 = [("H1", "BREAKER ON (RED)"), ("H0", "BREAKER OFF (GREEN)"), ("H4", "TRIP (AMBER)"),
            ("H5", "TRIP CKT. HEALTHY (WHITE)"), ("H6", "SPRING CHARGED (RTC) (BLUE)"),
            ("H7", "L1-ON (RED)"), ("H8", "L2-ON (YELLOW)"), ("H9", "L3-ON (BLUE)"),
            ("3H7", "L1-ON (RED)"), ("3H8", "L2-ON (YELLOW)"), ("3H9", "L3-ON (BLUE)"),
            ("4H7", "L1-ON (RED)"), ("4H8", "L2-ON (YELLOW)"), ("4H9", "L3-ON (BLUE)")]
    ctops = [121, 174, 225, 276, 330, 386, 438, 491, 554, 607, 660, 720, 773, 826]
    for (code, desc), ctop in zip(col3, ctops):
        o.append(T(935, ctop + 9, code, 9.0))
        o.append(SY.lamp_box(932, ctop + 14, 29.8, 15.8))
        o.append(T(991, ctop + 25, desc, 10.5))
    # S5 push button
    o.append(T(935, 886 + 9, "S5", 9.0))
    o.append(SY.push_button(930, 898, 24.5, 15.8))
    o.append(T(991, 906, "TRIP CKT. HEALTHY PB", 10.5))

    # ---------------- column 4: tower lamps, breaker position lamps, control lamps
    col4 = [("1H7", 121, "TOWER LAMP"), ("1H8", 174, "TOWER LAMP"), ("1H9", 225, "TOWER LAMP"),
            ("2H7", 276, "TOWER LAMP"), ("2H8", 330, "TOWER LAMP"), ("2H9", 383, "TOWER LAMP"),
            ("H10", 443, "BRK. IN TEST POSN (WHITE)"), ("H11", 494, "BRK. IN SERVICE POSN (YELLOW)"),
            ("H12", 547, "CONTROL SUPPLY HEALTHY (RED)"), ("H13", 603, "FEEDER HEALTHY (WHITE)"),
            ("H14", 656, "51G TRIP (AMBER)"), ("H15", 709, "51N TRIP (AMBER)")]
    for code, ctop, desc in col4:
        o.append(T(1293, ctop + 9, code, 9.0))
        o.append(SY.lamp_box(1291, ctop + 14, 29.8, 15.8))
        o.append(T(1351, ctop + 25, desc, 10.5))
    return "".join(o)


# ---------------------------------------------------------------------------
# SH 3–7 — feeder sheets
# ---------------------------------------------------------------------------
def _phase_marks(x, y):
    return "".join(L(x - 6, y + i * 5.2 - 2.6, x + 6, y + i * 5.2 + 2.6, 0.7) for i in range(3))


def _bus_tap(x, y):
    return (L(x, y - 4, x, y + 12, 1.0) + f'<rect x="{x - 3.6:.1f}" y="{y - 3.6:.1f}" width="7.2" height="7.2" fill="none" stroke="{D.INK}" stroke-width="0.9"/>'
            + L(x - 3.6, y + 3.6, x + 3.6, y - 3.6, 0.7) + _phase_marks(x, y + 20))


def _bus_text(project):
    """Busbar legend line under the busbar: sample text for Item 110, model values otherwise."""
    if G.is_pcc2(project):
        return BUS_TEXT
    m = project.get("model", {})
    r = m.get("ratings") or {}
    b = (m.get("busbars") or {}).get("main") or {}
    v = r.get("ratedVoltageV") or 415
    a = r.get("ratedCurrentA") or r.get("incomerRatedA")
    hz = r.get("frequencyHz") or 50
    fk, dur = r.get("faultLevelKA"), r.get("faultDurationS")
    mat = str(b.get("material") or "").upper()
    mat_s = "AL" if "ALUM" in mat else ("CU" if "COPPER" in mat else "TBC")
    a_s = f"{int(a)}A" if a else "TBC"
    fk_s = f"{G._fmt_num(fk)}KA FOR {G._fmt_num(dur)} SEC" if fk else "FAULT TBC"
    return f"{v}V AC ,{a_s}, 3PH,3W,{hz}HZ,{fk_s},{mat_s}"


def _drop_line(x, bus_y, y_end=587.0, arrow=True):
    s = [L(x, bus_y, x, y_end, 1.1)]
    if arrow:
        s.append(SY.cable_arrow(x, y_end + 5.0, 11.0, "down"))
    return "".join(s)


def _find(project, tag):
    """Feeder by location tag (also matches control-transformer CT tags)."""
    tu = str(tag).strip().upper()
    for f in G.all_feeders(project):
        if str(f.get("tag", "")).upper() == tu or str(f.get("id", "")).upper() == tu:
            return f
    return None


def _ct_text(x, f, y0=377.0, step=15.2, size=8.6):
    head, ratio = G.ct_label(f)
    cls = G.ct_class(f)
    va = G.ct_va(f)
    lines = [head, ratio, va, cls]
    s = []
    for i, ln in enumerate(lines):
        s.append(T(x - 5.0, y0 + i * step, ln, size, "end"))
    return "".join(s)


def _compact_cluster(x, f, full=False):
    """Control / metering cluster to the right of a compact drop (golden SH3–7)."""
    o = []
    # lamps row 1/2/3
    cols = [x + 40.1, x + 92.4, x + 144.7]
    rows = [(233.3, ["H1", "H0", "H4"]), (261.1, ["H5", "H6", "H10"])]
    for ytop, codes in rows:
        for cx, code in zip(cols, codes):
            o.append(SY.lamp_coded(cx, ytop, code, 29.8, 15.8, label_size=8.6))
    # row 3: H11, S5 push button, S0 emergency stop
    o.append(SY.lamp_coded(x + 52.1, 293.3, "H11", 29.8, 15.8, label_size=8.6))
    o.append(SY.push_button(x + 108.2, 293.3, 24.5, 15.8, label=None))
    o.append(T(x + 97.0, 294.3 + 8.6, "S5", 8.6, "end"))
    o.append(SY.emergency_stop(x + 160.6 + 7.9, 293.3 - 0.2, 7.9))
    o.append(T(x + 147.0, 294.3 + 8.6, "S0", 8.6, "end"))
    # row 4: S11 selector, P1 ammeter, S14 TNC
    o.append(SY.selector_square(x + 40.1, 341.3, 16.3))
    o.append(T(x + 41.0, 335.5, "S11", 8.6, "start"))
    o.append(SY.meter_box(x + 80.4, 341.3, 40.0, 24.0, ("A",), size=11.0))
    o.append(T(x + 93.0, 335.5, "P1", 8.6, "start"))
    o.append(SY.tnc_switch(x + 140.4, 337.4, 24.0))
    o.append(T(x + 144.0, 329.5, "S14", 8.6, "start"))
    return "".join(o)


def _full_cluster(x, f, project=None):
    """Incomer (1F1) full metering / protection cluster (golden SH3).

    The sample's fixed CT / bus-PT text is used for the Item 110 data set; other
    boards show their own CT ratio (from the incomer CT) and the standard bus-PT
    wording from the SLD legend.
    """
    sample = project is None or G.is_pcc2(project)
    o = []
    # lamps: four rows of four + fifth lamp on the last row
    cols = [x + 60.0, x + 112.4, x + 164.7, x + 216.5]
    for ytop, codes in ((234.2, ["H1", "H0", "H4", "H5"]), (262.1, ["H6", "H7", "H8", "H9"]),
                        (290.4, ["1H7", "1H8", "1H9", "H10"]), (318.2, ["H11", "H12", "H13", "H14"])):
        for cx, code in zip(cols, codes):
            o.append(SY.lamp_coded(cx, ytop, code, 29.8, 15.8, label_size=8.6))
    o.append(SY.lamp_coded(x + 268.8, 318.2, "H15", 29.8, 15.8, label_size=8.6))
    # K55 / K21 relays right of the lamps
    o.append(SY.relay_box(x + 268.8, 234.2, 39.8, 24.0, code="K55", model="P3U30", code_size=8.6, model_size=8.0))
    o.append(SY.relay_box(x + 268.8, 274.1, 39.8, 24.5, code="K21", model="VAJH13", code_size=8.6, model_size=8.0))
    # meters row + hooter + emergency stop
    o.append(SY.meter_box(x + 46.1, 368.6, 40.3, 24.0, ("A",), size=11.0))
    o.append(T(x + 59.0, 361.0, "P1", 8.6, "start"))
    o.append(SY.meter_box(x + 100.4, 368.6, 39.8, 24.0, ("PM130EH", "-PLUS"), size=6.6, line_gap=8.5))
    o.append(T(x + 110.0, 361.0, "P21", 8.6, "start"))
    o.append(SY.meter_box(x + 158.4, 368.6, 40.3, 24.0, ("V",), size=11.0))
    o.append(T(x + 173.0, 361.0, "P4", 8.6, "start"))
    o.append(SY.hooter_box(x + 222.8, 364.3, 44.2, 28.3, code="H21", label="HOOTER", size=9.6))
    o.append(SY.emergency_stop(x + 297.0, 370.6, 7.9))
    o.append(T(x + 275.0, 377.0, "S0", 8.6, "start"))
    # row: S11 selector / S14 TNC / S12 selector / S13 2-way selector
    o.append(SY.selector_square(x + 54.3, 436.3, 16.3))
    o.append(T(x + 55.0, 431.0, "S11", 8.6, "start"))
    o.append(SY.tnc_switch(x + 104.2, 428.6, 24.0))
    o.append(T(x + 108.0, 421.5, "S14", 8.6, "start"))
    o.append(SY.selector_square(x + 166.6, 436.3, 16.3))
    o.append(T(x + 167.0, 431.0, "S12", 8.6, "start"))
    o.append(SY.selector_2way(x + 244.0, 425.0, 35.0))
    o.append(T(x + 236.0, 416.5, "S13", 8.6, "start"))
    # K29 annunciator / K56 standby earth fault relay / bus PT T21–T23
    o.append(SY.annunciator_box(x + 56.2, 498.7, 32.2, 29.8, code="K29", rows=4, cols=3))
    o.append(SY.relay_box(x + 110.4, 506.9, 39.8, 24.0, code="K56", model="CDG11", code_size=8.6, model_size=8.0))
    # bus PT glyph at x+244 (two overlapping circles)
    o.append(SY.bus_pt(x + 244.0, 489.6, 14.4))
    pt_lines = ("T21–T23", "3:4000/5A", "10 VA", "CL-1,") if sample else ("T21–T23", "415/√3 / 110/√3 V", "SINGLE CORE", "CL 1/3P")
    for i, ln in enumerate(pt_lines):
        o.append(T(x + 225.0, 493.0 + i * 15.2, ln, 8.6, "end"))
    # CT labels for the two cores (protection core shares the incomer CT primary)
    o.append(_ct_text(x, f, y0=387.0))
    _head, ratio = G.ct_label(f)
    o.append(T(x - 47.0, 498.0, "T4–T6", 8.6, "start"))
    o.append(T(x - 59.0, 510.0, "3:4000/5A" if sample else ratio, 8.6, "start"))
    o.append(T(x - 39.0, 524.0, "10 VA", 8.6, "start"))
    o.append(T(x - 31.0, 541.0, "Cl-5P10", 8.6, "start"))
    return "".join(o)


def _rating_label(f):
    r = f.get("ratingA")
    if r is None:
        return "TBC"
    return f"{int(r)}A"


def _draw_drop(o, x, f, bus_y, full_cluster=False, project=None):
    is_trafo = (f.get("type") == "CT")
    o.append(_drop_line(x, bus_y, 587.0, arrow=not is_trafo))
    o.append(_bus_tap(x, bus_y))
    if f.get("type") == "ACB":
        b = SY.breaker_acb(x, 220.0, label="Q10", rating=_rating_label(f), tag="3WT", motor=True)
        o.append(b["svg"])
    elif f.get("type") == "MCCB":
        b = SY.breaker_mccb(x, 220.0, label="Q10", rating=_rating_label(f), tag="3VJ")
        o.append(b["svg"])
    if is_trafo:
        _draw_trafo(o, x, f)
        return
    if full_cluster:
        o.append(_full_cluster(x, f, project))
    else:
        o.append(_compact_cluster(x, f))


def _draw_trafo(o, x, f):
    # FROM INCOMER arrow + text
    o.append(L(x, 142.1, x, 170.0, 1.0))
    o.append(L(x, 170.0, x - 12.0, 170.0, 1.0))
    o.append(SY.cable_arrow(x - 8.0, 170.0, 8.0, "left"))
    o.append(T(x - 40.0, 188.5, "FROM INCOMER", 8.8))
    # MPCB Q13
    b = SY.breaker_mpcb(x, 220.0, label="Q13", rating="4.5A-6.3A", tag="3RV")
    o.append(b["svg"])
    o.append(T(x + 9.0, 225.0, "3", 8.6, "start"))
    # control transformer 1T30 / T30 (tag / ratio read from the feeder; 240 V secondary -> 1T30/MCB1)
    o.append(SY.transformer_2w(x, 332.0, 15.0, gap=12.0))
    ident = " ".join(str(v or "") for v in (f.get("id"), f.get("tag"), f.get("ratio"), f.get("description")))
    is240 = ("240" in ident) or (not ("110" in ident) and str(f.get("id")) == "7F3")
    tag, ratio = (("1T30", "415/240V") if is240 else ("T30", "415/110V"))
    kva = f.get("ratingKva") or 2
    o.append(T(x - 47.0, 377.0, tag, 8.8))
    o.append(T(x - 72.0, 392.0, ratio, 8.6))
    o.append(T(x - 47.0, 407.0, f"{G._fmt_num(kva)}KVA", 8.6))
    # MCB1 / MCB2 to the control bus
    label = "MCB1" if is240 else "MCB2"
    bus = "(B1-B2)" if is240 else "(B3-B4)"
    o.append(L(x, 420.0, x, 458.0, 1.0))
    o.append(SY.mcb_symbol(x, 455.0, label=label, poles="2"))
    o.append(L(x, 489.0, x, 592.0, 1.0))
    o.append(SY.cable_arrow(x, 598.0, 10.0, "down"))
    lab = f"TO CONTROL BUS {bus}"
    o.append(T(x - 62.0, 631.0, lab, 8.8))


def _summary_table(o, table, page_ids, project):
    cols, ys = table["cols"], table["lines"]
    n = len(page_ids)
    x0, x1 = cols[0], (cols[-1] if n >= len(cols) - 1 else cols[n + 1])
    o.append(R(x0, ys[0], x1 - x0, ys[-1] - ys[0], 1.0))
    for cx in cols[1: n + 1]:
        o.append(L(cx, ys[0], cx, ys[-1], 0.8))
    for yy in ys[1:]:
        o.append(L(x0, yy, x1, yy, 0.7))
    # row labels
    for i, lab in enumerate(TABLE_ROWS):
        yy = ys[i] + 14.5
        if i == 0:
            o.append(T(x0 + 12, yy, "FEEDER", 9.0))
            o.append(T(x0 + 63, yy, "NO.", 9.0))
        elif i == 1:
            o.append(T(x0 + 12, yy, "FEEDER", 9.0))
            o.append(T(x0 + 63, yy, "TYPE", 9.0))
        elif i == 2:
            o.append(T(x0 + 12, yy, "FEEDER", 9.0))
            o.append(T(x0 + 63, yy, "RATING", 9.0))
        elif i == 3:
            o.append(T(x0 + 12, yy, "WIRING", 9.0))
            o.append(T(x0 + 59, yy, "DIAGRAM", 9.0))
        elif i == 4:
            o.append(T(x0 + 12, yy, "CABLE", 9.0))
            o.append(T(x0 + 55, yy, "SIZE(SQ.MM)", 9.0))
        else:
            o.append(T(x0 + 12, yy, "DESCRIPTION", 9.0))
    for j, tag in enumerate(page_ids):
        f = _find(project, tag)
        if not f:
            continue
        cx = cols[j + 1] + 11.0
        o.append(T(cx, ys[0] + 14.5, G.location_tag(f), 9.2))
        o.append(T(cx, ys[1] + 14.5, G.comp(f), 9.2))
        rating = f"{G._fmt_num(f.get('ratingKva') or 2)}KVA" if f.get("type") == "CT" else _rating_label(f)
        o.append(T(cx, ys[2] + 14.5, rating, 9.2))
        o.append(T(cx, ys[3] + 14.5, str(f.get("wiring") or ""), 9.2))
        o.append(T(cx, ys[4] + 14.5, G.short_cable(f), 9.2))
        desc = str(f.get("description") or "")
        lines = [desc]
        if "COOLING" in desc and "+COOLING" in desc:
            k = desc.index("+COOLING")
            lines = [desc[:k].strip(), desc[k:].strip()]
        for li, ln in enumerate(lines):
            o.append(T(cx, ys[5] + 14.5 + li * 22.5, ln, 9.4))


def _page_geom(sheet_no, page_ids, golden):
    """Drop positions, busbar height and summary-table columns for one feeder sheet."""
    n = len(page_ids)
    if golden and sheet_no in XS:
        return XS[sheet_no], BUS_Y[sheet_no], TABLES[sheet_no], True
    xs = XS_BY_COUNT.get(max(1, min(4, n)), XS_BY_COUNT[4])
    bus_y = 141.1 if sheet_no == 3 else 142.1
    lines = TABLES[5 if n >= 4 else 3]["lines"]
    if n >= 4:
        cols = TABLES[5]["cols"]
    elif n == 3:
        cols = TABLES[3]["cols"]
    else:
        # label column as in the sample (99.4 -> 264.0), then one cell per feeder up to the right edge
        nn = max(1, n)
        cols = [99.4, 264.0] + [264.0 + (1643.5 - 264.0) * i / nn for i in range(1, nn + 1)]
    return xs, bus_y, {"cols": cols, "lines": lines}, False


def _feeder_page(project, sheet_no, page_ids, golden=False, total_pages=1):
    o = []
    xs, bus_y, table, measured = _page_geom(sheet_no, page_ids, golden)
    first = sheet_no == 3
    last = sheet_no >= 2 + total_pages
    # ---------------- busbar
    bus_x0 = 143.0
    bus_x1 = 1532.0
    o.append(L(bus_x0, bus_y, bus_x1, bus_y, 1.6))
    o.append(L(bus_x0, bus_y - 26, bus_x0, bus_y + 10, 1.0))
    if not first:
        prev = sheet_no - 1
        o.append(T(116 if (measured and sheet_no == 5) else 115, 123.5, f"FROM SHEET-{prev}", 9.2))
        o.append(L(143.0, bus_y, 143.0, bus_y - 14, 1.0))
    lab_x = 156.0 if first else (221.0 if (measured and sheet_no == 5) else 249.0)
    o.append(T(lab_x, 131.5 if first else 132.0, _bus_text(project), 9.6))
    if not last:
        nxt = sheet_no + 1
        o.append(SY.cable_arrow(1528.0, bus_y, 9.0, "right"))
        o.append(T(1552.0 if (measured and sheet_no == 5) else 1551.0, 141.5, f"TO SHEET-{nxt}", 9.2))
    # ---------------- drops
    for i, (x, tag) in enumerate(zip(xs, page_ids)):
        f = _find(project, tag)
        if f:
            full = (i == 0 and bool(f.get("isIncomer")) and f.get("type") != "CT")
            _draw_drop(o, x, f, bus_y, full_cluster=full, project=project)
    # ---------------- summary table
    _summary_table(o, table, page_ids, project)
    return "".join(o)
