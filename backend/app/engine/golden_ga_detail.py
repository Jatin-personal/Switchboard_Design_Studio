"""Internal component positioning for the GA front view.

Every feeder compartment of the general-arrangement front view shows the physical
arrangement of the devices inside it — breaker / transformer pictogram and the
door-mounted control and metering components (meters, selector switches, TNC,
push buttons, indicating lamps, protection relays, annunciator, hooter, CTs) —
drawn with the shared symbol library (:mod:`app.engine.symbols`) at the position
they occupy in the compartment.
"""
from __future__ import annotations

from . import symbols as SY
from .drafting import T, L, R, C, INK

# meter face legends (golden SLD / DL conventions)
METER_FACE = {"P1": ("A",), "P4": ("V",), "P21": ("MFM",), "H21": ("HOOTER",)}
RELAY_MODEL = {"K55": "P3U30", "K21": "VAJH13", "K56": "CDG11", "K29": ""}
CT_LABEL = {"7F3": ("1T30", "415/240V"), "8F3": ("T30", "415/110V")}


def _lamps(x, y, codes, cols=3, w=19.0, h=11.0, size=7.0, col_w=36.0, row_h=14.2):
    s = []
    for i, code in enumerate(codes):
        r, c = divmod(i, cols)
        s.append(SY.lamp_coded(x + c * col_w, y + r * row_h, code, w, h, label_size=size))
    return "".join(s)


def _door(project, f):
    pid = f.get("panelId") or f.get("id", "")[:2]
    p = {x["id"]: x for x in project["model"]["panels"]}.get(pid, {})
    dt = (p.get("doorType") or "").split("/")[0].strip()
    conf = project.get("drawingStandard", {}).get("doors") or {}
    if not conf:
        from . import golden_common as G
        conf = G.standard().get("doors", {})
    # a feeder door code overrides the panel door only when it is a known door type
    # (new projects carry door "TBC" until the door schedule is confirmed)
    fd = str(f.get("door") or "").strip()
    if fd and fd in conf:
        dt = fd
    return conf.get(dt, conf.get("D1", {})), dt


def _acb_full(out, f, door, x0, y0, x1, y1, wide):
    dx = x0 + (34.0 if wide else 32.0)
    k = 0.82 if wide else 0.78
    svg, _h = SY.ga_acb(dx, y0 + 56, k)
    out.append(svg)
    cx0 = dx + 36.0
    cx1 = x1 - 6.0
    # --- meters row
    meters = [m for m in door.get("meters", []) if m in METER_FACE][:3]
    my = y0 + 38
    mw, mh = 32.0, 18.0
    for i, pid in enumerate(meters):
        lines = METER_FACE[pid]
        out.append(SY.meter_box(cx0 + i * (mw + 3.5), my, mw, mh, lines,
                                size=(10.0 if len(lines[0]) <= 2 else 7.4)))
    # --- selector / TNC / emergency-stop / push-button row
    sy = my + mh + 9.0
    sx = cx0
    for code in door.get("selectors", []):
        out.append(SY.selector_square(sx, sy, 13.5))
        out.append(T(sx + 1.0, sy - 2.5, code, 6.8, "start"))
        sx += 17.0
    if f.get("isIncomer") or "S14" in door.get("lamps", []):
        out.append(SY.tnc_switch(sx, sy, 16.0))
        out.append(T(sx + 1.0, sy - 2.5, "S14", 6.8, "start"))
        sx += 18.5
    out.append(SY.emergency_stop(sx + 6.4, sy - 1.0, 6.4))
    out.append(T(sx + 6.4, sy + 17.5, "S0", 6.8, "middle"))
    sx += 15.0
    out.append(SY.push_button(sx, sy + 0.5, 19.0, 13.0))
    out.append(T(sx + 2.0, sy - 2.5, "S5", 6.8, "start"))
    # --- lamps grid
    lamps = [c for c in door.get("lamps", []) if c.startswith("H")]
    ly = sy + 26.0
    cols = 3 if (cx1 - cx0) >= 100 else 2
    col_w = min(36.0, (cx1 - cx0) / cols)
    out.append(_lamps(cx0, ly, lamps, cols=cols, col_w=col_w, w=19.0, h=11.0, size=7.0, row_h=14.2))
    nrows = (len(lamps) + cols - 1) // cols
    ry = ly + (nrows - 1) * 14.2 + 11.0 + 12.0
    # --- protection relays / annunciator / hooter
    cols_spec = door.get("relayCols", [])
    col_i = 0
    for col in cols_spec:
        for code in col:
            if code == "K29":
                out.append(SY.annunciator_box(cx0 + col_i * 52.0, ry + 3.0, 26.0, 20.0, code="K29"))
            elif code == "H21":
                out.append(SY.hooter_box(cx0 + col_i * 52.0, ry + 2.0, 34.0, 16.0, code="H21", size=8.6))
            else:
                out.append(SY.relay_box(cx0 + col_i * 52.0, ry + 2.0, 36.0, 16.0, code=code,
                                        model=RELAY_MODEL.get(code, ""), model_size=7.0))
            col_i += 1
            if col_i >= 2:
                col_i = 0
                ry += 29.0
    # --- current transformers under the breaker (two cores on the incomer)
    ct_y = y0 + 144.0
    cores = ("T1–T3", "T4–T6") if f.get("isIncomer") else ("T1–T3",)
    for j, lab in enumerate(cores):
        yy = ct_y + j * 15.0
        for kx in (-8.0, 0.0, 8.0):
            out.append(SY.ct_circle(dx + kx, yy, 3.4, stubs=False))
        out.append(T(dx + 12.0, yy + 2.4, lab, 6.0, "start"))


def _acb_compact(out, f, door, x0, y0, x1, y1, tall):
    """Narrow ACB compartment (6F1/6F2 full height) or the half-width top tier of 2F/3F."""
    w = x1 - x0
    cx = (x0 + x1) / 2
    lamps = [c for c in door.get("lamps", []) if c.startswith("H")]
    if tall:
        svg, _h = SY.ga_acb(cx, y0 + 46, 0.68)
        out.append(svg)
        out.append(SY.meter_box(cx - 17, y0 + 124, 34, 19, ("A",), size=10.5))
        out.append(SY.selector_square(cx - 30, y0 + 154, 13.5) + T(cx - 29, y0 + 151, "S11", 6.8))
        out.append(SY.push_button(cx - 10, y0 + 155, 21, 13) + T(cx - 8, y0 + 151, "S5", 6.8))
        out.append(SY.emergency_stop(cx + 21, y0 + 154, 6.6) + T(cx + 21, y0 + 173, "S0", 6.8, "middle"))
        out.append(_lamps(cx - 38, y0 + 186, lamps, cols=2, col_w=38.0, w=19.0, h=11.0, size=7.0, row_h=14.2))
        return
    if w < 115:
        # half-width, half-height tier (2F1/2F2/3F1/3F2): 81 x 152
        dx = x0 + 17.0
        svg, _h = SY.ga_acb(dx, y0 + 40, 0.50)
        out.append(svg)
        out.append(SY.meter_box(x0 + 36, y0 + 34, 28, 15, ("A",), size=8.6))
        out.append(SY.selector_square(x0 + 68, y0 + 36, 12.0) + T(x0 + 69, y0 + 33.5, "S11", 6.2))
        out.append(_lamps(x0 + 41, y0 + 58, lamps, cols=1, col_w=0.0, w=17.0, h=10.0, size=6.6, row_h=12.0))
        out.append(SY.emergency_stop(x0 + 70, y0 + 56, 5.0) + T(x0 + 70, y0 + 70, "S0", 6.2, "middle"))
        out.append(SY.push_button(x0 + 61, y0 + 80, 17, 10) + T(x0 + 62, y0 + 77.5, "S5", 6.0))
        return
    # wide, half-height tier (2F2/3F2): 162 x 152
    dx = x0 + 32.0
    svg, _h = SY.ga_acb(dx, y0 + 44, 0.62)
    out.append(svg)
    cx0 = x0 + 68.0
    out.append(SY.meter_box(cx0, y0 + 34, 30, 17, ("A",), size=10.0))
    out.append(SY.selector_square(cx0 + 40, y0 + 36, 13.5) + T(cx0 + 41, y0 + 33, "S11", 6.8))
    out.append(_lamps(cx0, y0 + 60, lamps, cols=2, col_w=40.0, w=19.0, h=11.0, size=7.0, row_h=14.2))
    nrows = (len(lamps) + 1) // 2
    by = y0 + 62 + nrows * 14.2
    out.append(SY.push_button(cx0, by + 2, 21, 12) + T(cx0 + 2, by - 1, "S5", 6.8))
    out.append(SY.emergency_stop(cx0 + 34, by + 1, 6.4) + T(cx0 + 34, by + 17, "S0", 6.8, "middle"))
    for kx in (-8.0, 0.0, 8.0):
        out.append(SY.ct_circle(dx + kx, y0 + 112, 3.2, stubs=False))


def _mccb(out, f, door, x0, y0, x1, y1):
    w, h = x1 - x0, y1 - y0
    # the 8M tier is 122 units tall (7F2 / 8F2); any shorter tier uses the compact 5M layout
    # so the meter and selector stay inside their own compartment
    small = h < 122
    lamps = [c for c in door.get("lamps", []) if c.startswith("H")]
    if small:
        # 9F2–9F4 (5M tier): 126 x 76
        dx = x0 + 22.0
        svg, _h = SY.ga_mccb(dx, y0 + 42, 0.50)
        out.append(svg)
        out.append(T(x0 + 5, y0 + 69, "3VJ", 6.2))
        out.append(T(x0 + 20, y0 + 69, f"{f.get('ratingA', '')}A", 6.2))
        out.append(_lamps(x0 + 60, y0 + 34, lamps, cols=1, w=18.0, h=10.5, size=6.8, row_h=12.5))
        out.append(SY.meter_box(x0 + 88, y0 + 35, 28, 14, ("A",), size=8.6))
        out.append(SY.selector_square(x0 + 102, y0 + 55, 12.0) + T(x0 + 103, y0 + 52.5, "S11", 6.2))
        return
    # 7F2 / 8F2 (8M tier): 106 x 122
    dx = x0 + 27.0
    svg, _h = SY.ga_mccb(dx, y0 + 42, 0.62)
    out.append(svg)
    out.append(T(x0 + 8, y0 + 86, "3VJ", 7.0))
    out.append(T(x0 + 8, y0 + 96, f"{f.get('ratingA', '')}A", 7.0))
    out.append(_lamps(x0 + 62, y0 + 36, lamps, cols=1, w=19.0, h=11.0, size=7.0, row_h=13.8))
    out.append(SY.meter_box(x0 + 12, y0 + 100, 32, 16, ("A",), size=9.0))
    out.append(SY.selector_square(x0 + 62, y0 + 92, 13.0) + T(x0 + 63, y0 + 89.5, "S11", 6.4))


def _trafo(out, f, door, x0, y0, x1, y1):
    # 7F3 / 8F3 (7M tier): 106 x 122
    dx = x0 + 23.0
    svg, _h = SY.ga_mpcb(dx, y0 + 38, 0.62)
    out.append(svg)
    out.append(T(x0 + 4, y0 + 66, "Q13", 6.2))
    svg, _h = SY.ga_ctrl_trafo(dx, y0 + 64, 0.5)
    out.append(svg)
    tag, volt = CT_LABEL.get(f.get("id"), ("1T30", "415/240V"))
    tx = x0 + 42.0
    out.append(T(tx, y0 + 58, tag, 6.8))
    out.append(T(tx, y0 + 67, volt, 5.8))
    out.append(T(tx, y0 + 76, "2kVA", 5.8))
    out.append(T(tx, y0 + 92, "MCB1", 6.0))
    out.append(T(tx, y0 + 101, "MCB2", 6.0))
    lamps = [c for c in door.get("lamps", []) if c.startswith("H")]
    out.append(_lamps(x0 + 81, y0 + 32, lamps, cols=1, w=17.0, h=10.5, size=6.4, row_h=13.2))


def draw_compartment(out, project, f, x0, y0, x1, y1, tall=None):
    """Draw the internal component arrangement of one GA front-view compartment."""
    door, _dt = _door(project, f)
    kind = (f.get("type") or "").upper()
    if not kind or kind == "EMPTY" or G_empty(f):
        return
    if kind == "ACB":
        if y1 - y0 < 240:
            _acb_compact(out, f, door, x0, y0, x1, y1, tall=False)
        elif x1 - x0 < 120 and tall is not False:
            _acb_compact(out, f, door, x0, y0, x1, y1, tall=True)
        else:
            _acb_full(out, f, door, x0, y0, x1, y1, wide=(x1 - x0) >= 180)
    elif kind == "MCCB":
        _mccb(out, f, door, x0, y0, x1, y1)
    elif kind == "CT":
        _trafo(out, f, door, x0, y0, x1, y1)


def G_empty(f):
    from . import golden_common as G
    return G.is_empty(f)
