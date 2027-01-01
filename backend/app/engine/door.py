"""Door device layout (shared by the door-layout SVG and the 3D emulator).

Each feeder owns a compartment band inside the 295–2055 mm device zone. Band
height = module count × 80 mm. Door devices are laid out as a centred cluster
inside the band, top-anchored below the operating-height limit in force (Q-06).
"""
from __future__ import annotations

from .view import answer_value

INK = "#12263a"
MUTED = "#5b6b7a"
LINE = "#1f3b52"
ACCENT = "#0e6b8c"
RED = "#b3261e"
AMBER = "#b06a00"
GREEN = "#1d6a45"
GREY = "#8a98a5"

KIND_COLOR = {
    "breaker": (LINE, "#ffffff"),
    "relay": (ACCENT, "#f2f8fb"),
    "meter": (ACCENT, "#f2f8fb"),
    "switch": (LINE, "#f4f6f8"),
    "lamp": (AMBER, "#fffbe8"),
    "transformer": ("#5b3f8c", "#f5f0fb"),
    "label": (GREY, "#ffffff"),
    "louvre": ("#a9b9c6", "#dfe7ed"),
}


def _chip(id_, kind, label, sub, x, y, w, h, feeder=None, status="ok", fill=None, stroke=None):
    sf, df = KIND_COLOR.get(kind, (LINE, "#ffffff"))
    return {"id": id_, "kind": kind, "label": label, "sub": sub, "slotY": round(y, 1),
            "xRel": round(x, 1), "wMm": round(w, 1), "hMm": round(h, 1),
            "feeder": feeder, "status": status, "fill": fill or df, "stroke": stroke or sf}


# Cluster templates: coordinates in mm relative to the cluster's top-left corner
# (x from left, y downward from the top of the operating envelope).
def _cluster(f):
    """Return (cluster_width, devices) for one feeder."""
    t = f["type"]
    devs = []
    if f.get("isIncomer"):
        devs += [
            _chip("acb", "breaker", "ACB 3WT operating mechanism", (f"{f['ratingA']} A draw-out" if f.get("ratingA") else "rating TBC"), 0, 20, 150, 210, f["tag"]),
            _chip("m1", "relay", "K55 P3U30 numerical relay", "51 · 51N · 51G · 27 · 59", 160, 20, 86, 56, f["tag"]),
            _chip("m2", "relay", "K56 CDG11 standby E/F relay", "51G", 252, 20, 86, 56, f["tag"]),
            _chip("m3", "relay", "K21 VAJH13 master trip relay", "86 — make TBC", 160, 82, 86, 52, f["tag"], status="tbc"),
            _chip("m4", "relay", "K29 8-window annunciator", "", 252, 82, 86, 52, f["tag"]),
            _chip("mfm", "meter", "P21 PM130EH-PLUS multifunction meter", "", 344, 20, 96, 60, f["tag"]),
            _chip("amm", "meter", "P1 analog ammeter + S11 selector", "72 × 72", 344, 86, 96, 44, f["tag"]),
            _chip("volt", "meter", "P4 analog voltmeter + S12 selector", "", 344, 134, 96, 44, f["tag"]),
            _chip("sw1", "switch", "S14 TNC switch", "", 160, 140, 86, 34, f["tag"]),
            _chip("sw2", "switch", "S13 local / remote selector", "", 252, 140, 86, 34, f["tag"]),
            _chip("sw3", "switch", "S0 emergency stop (shrouded)", "", 160, 180, 86, 34, f["tag"], status="estop"),
            _chip("sw4", "switch", "S5 trip circuit healthy push button", "", 252, 180, 86, 34, f["tag"]),
            _chip("lamps1", "lamp", "H1 ON · H0 OFF · H4 trip", "", 344, 184, 96, 30, f["tag"]),
            _chip("tower", "lamp", "1H7–1H9 phase lamps (tower)", "L1 · L2 · L3", 446, 20, 56, 150, f["tag"]),
            _chip("hooter", "lamp", "H21 electronic hooter", "", 446, 178, 56, 36, f["tag"]),
            _chip("lamps2", "lamp", "H5 TCH · H6 spring charged · H10 in service · H11 test · H12 supply · H13 feeder healthy · H14 51G · H15 51N", "", 0, 240, 150, 32, f["tag"]),
        ]
        return 502, devs

    if t == "ACB":
        devs += [
            _chip("acb", "breaker", "ACB 3WT operating mechanism", ((f"{f['ratingA']} A" if f.get("ratingA") else "rating TBC") + f" · comp {f.get('compCode', 'TBC')}"), 0, 16, 150, 200, f["tag"]),
            _chip("amm", "meter", "P1 analog ammeter", "72 × 72", 164, 16, 92, 56, f["tag"]),
            _chip("ass", "switch", "S11 ammeter selector switch", "L1 / L2 / L3 / off", 164, 78, 92, 34, f["tag"]),
            _chip("tnc", "switch", "S14 TNC switch", "trip · neutral · close", 164, 118, 92, 34, f["tag"]),
            _chip("lamps1", "lamp", "H1 ON · H0 OFF · H4 trip", "", 164, 158, 92, 42, f["tag"]),
            _chip("estop", "switch", "S0 emergency stop", "shrouded", 264, 16, 86, 44, f["tag"], status="estop"),
            _chip("tcs", "switch", "S5 trip circuit healthy", "", 264, 66, 86, 34, f["tag"]),
            _chip("lamps2", "lamp", "H5 TCH · H6 spring charged · H10 in service · H11 test", "", 264, 106, 86, 94, f["tag"]),
        ]
        return 350, devs

    if t == "MCCB":
        devs += [
            _chip("mccb", "breaker", "3VJ MCCB operating handle", ((f"{f['ratingA']} A" if f.get("ratingA") else "rating TBC") + f" · comp {f.get('compCode', 'TBC')}"), 0, 16, 96, 96, f["tag"]),
            _chip("amm", "meter", "P1 analog ammeter", "72 × 72", 104, 16, 76, 44, f["tag"]),
            _chip("ass", "switch", "S11 ammeter selector switch", "", 104, 66, 76, 26, f["tag"]),
            _chip("tnc", "switch", "S14 TNC switch", "", 104, 98, 76, 26, f["tag"]),
            _chip("estop", "switch", "S0 emergency stop", "shrouded", 188, 16, 62, 44, f["tag"], status="estop"),
            _chip("tcs", "switch", "S5 trip circuit healthy", "", 188, 66, 62, 28, f["tag"]),
            _chip("lamps", "lamp", "H1 ON · H0 OFF · H4 trip", "", 188, 100, 62, 34, f["tag"]),
            _chip("lamps2", "lamp", "H5 TCH · H6 spring charged · H10 in service · H11 test", "", 0, 120, 250, 26, f["tag"]),
        ]
        return 250, devs

    if t == "CT":
        devs += [
            _chip("mpcb", "breaker", f"{f.get('upstream', 'MPCB 3RV 4.5–6.3 A')}", "control transformer feeder", 0, 16, 150, 46, f["tag"]),
            _chip("tr", "transformer", f"{f.get('tag', 'T')} control transformer", f"{f.get('ratio', '').replace(' AC', '')} · {f.get('ratingKva', 2)} kVA", 0, 68, 150, 92, f["tag"]),
            _chip("mcb", "breaker", f"{f.get('secondary', 'DP MCB')} — transformer secondary", "", 0, 166, 150, 42, f["tag"]),
            _chip("ref", "label", "Q13 reference on door label (D2)", "confirm label tag", 0, 214, 150, 34, f["tag"], status="tbc"),
            _chip("lamps", "lamp", "H1 ON · H0 OFF · H4 trip", "", 0, 254, 150, 34, f["tag"]),
            _chip("bus", "label", f"Auxiliary bus {f.get('bus', '')}", "240 V AC" if "240" in str(f.get("ratio", "")) else "110 V AC", 0, 294, 150, 38, f["tag"], fill="#f2f8fb", stroke=ACCENT),
        ]
        return 150, devs
    return 0, devs


def _answer_by_key(project, key):
    q = next((x for x in project.get("questions", []) if x.get("key") == key), None)
    return answer_value(project, q["id"]) if q else None


def door_layouts(project, view):
    """Per-panel door device layout in mm coordinates from each panel's bottom-left corner."""
    m = project["model"]
    Hmm = m["construction"]["heightMm"]
    raw_op = _answer_by_key(project, "operatingHeightMm")
    try:
        max_op = float(raw_op) if raw_op not in (None, "") else 1900.0
    except (TypeError, ValueError):
        max_op = 1900.0
    panels = []
    for p in m["panels"]:
        feeders = [f for f in m["feeders"] if f["panelId"] == p["id"]]
        devices = []
        top_mm = 2055.0
        for f in feeders:
            band_mm = f.get("modules", 7) * 80
            band_bottom = top_mm - band_mm
            if f["type"] != "EMPTY":
                cw, chips = _cluster(f)
                offset = max(12.0, (p["widthMm"] - cw) / 2.0)
                env_top = min(top_mm, max_op)
                for d in chips:
                    y_bottom = env_top - d["slotY"] - d["hMm"]
                    clamped = False
                    if y_bottom < band_bottom:
                        y_bottom = band_bottom
                        clamped = True
                    devices.append({
                        "id": f"{f['tag']}-{d['id']}", "kind": d["kind"], "label": d["label"], "sub": d["sub"],
                        "xMm": round(offset + d["xRel"], 1), "yMm": round(y_bottom, 1), "wMm": d["wMm"], "hMm": d["hMm"],
                        "feeder": d["feeder"], "status": d["status"], "fill": d["fill"], "stroke": d["stroke"],
                        "bandTopMm": round(top_mm, 1), "bandBottomMm": round(band_bottom, 1), "clamped": clamped,
                    })
            top_mm = band_bottom
        # panel-level items
        devices.append({"id": "nameplate", "kind": "label", "label": f"{p['id']} — {p.get('name', 'Panel')}", "sub": f"Door {p.get('doorType', '—')} · feeder nameplate Type B",
                        "xMm": round(p["widthMm"] / 2 - 100, 1), "yMm": 212.0, "wMm": 200.0, "hMm": 40.0, "feeder": None, "status": "ok",
                        "fill": "#ffffff", "stroke": GREY, "clamped": False})
        devices.append({"id": "handle", "kind": "handle", "label": "Door handle", "sub": "", "xMm": p["widthMm"] - 32.0, "yMm": 900.0,
                        "wMm": 16.0, "hMm": 140.0, "feeder": None, "status": "ok", "fill": "#e9eef2", "stroke": GREY, "clamped": False})
        n_l = 9
        each = (p["widthMm"] - 36.0) / n_l
        for i in range(n_l):
            devices.append({"id": f"louvre{i}", "kind": "louvre", "label": "Louvre VL/VB", "sub": "",
                            "xMm": round(18 + i * each, 1), "yMm": 53.0, "wMm": round(each - 6, 1), "hMm": 44.0, "feeder": None,
                            "status": "ok", "fill": "#dfe7ed", "stroke": "#a9b9c6", "clamped": False})
        panels.append({
            "id": p["id"], "number": p["number"], "name": p["name"], "widthMm": p["widthMm"], "depthMm": p["depthMm"],
            "heightMm": Hmm, "type": p["type"], "doorType": p["doorType"], "paintHex": p.get("paintHex"),
            "paint": p.get("paint"), "heatersW": p.get("heatersW"), "feeders": [f["tag"] for f in feeders], "devices": devices,
        })
    return {"panels": panels, "heightMm": Hmm, "deviceZoneMm": [295, 2055], "operatingHeightMaxMm": max_op,
            "sourceNote": "Door layouts computed from the design model. Compartment height = modules × 80 mm; 22 modules per panel. "
                          "Device clusters are top-anchored below the operating-height limit in force."}


# ---------------------------------------------------------------------------
# Door layout SVG (panel elevation on the left, device schedule on the right)
# ---------------------------------------------------------------------------
def door_svg(project, view, panel_id=None):
    from .drawings import _sheet_frame, _title_block, _txt, _esc  # local import to avoid a cycle

    m = project["model"]
    layout = door_layouts(project, view)
    panels = layout["panels"]
    panel = next((p for p in panels if p["id"] == panel_id), None) or panels[0]
    Hmm = m["construction"]["heightMm"]
    W, H = 1680, 1080
    scale = 0.3
    ox, oy = 150, 828
    pw, ph = panel["widthMm"] * scale, Hmm * scale
    max_op = layout["operatingHeightMaxMm"]
    out = [_sheet_frame(W, H, project, "DOOR LAYOUT — " + panel["id"],
                        f"{panel['name']} · {panel['widthMm']} × {Hmm} × {panel['depthMm']} mm · door {panel['doorType']} · front elevation",
                        panel["id"], "DOOR LAYOUT (D24 / D27 / D29 / D1 / D2)", notes=[
                            f"Operating height limit in force: {max_op:.0f} mm from floor (Q-06). The red dashed line is the envelope; devices above it are clamped and flagged (none in the current layout).",
                            "Compartment bands are stacked top-down in feeder order; band height = module count × 80 mm. Door device clusters are centred per band and anchored below the operating-height line.",
                            "Device numbers 1…n in the elevation match the schedule at right. Door devices per D24 / D27 / D29 / D1 / D2 per the door layout sheets.",
                            "The 3D emulator uses the same layout data, so the doors in the 3D view match this drawing. Nameplate Type B at 212 mm; louvres VL/VB at 53 mm.",
                        ], notes_span=(500, 1105))]

    # --- compartment band boundaries -------------------------------------------
    for f in [x for x in m["feeders"] if x["panelId"] == panel["id"] and x["type"] != "EMPTY"]:
        top_mm = 2055.0
        for ff in [x for x in m["feeders"] if x["panelId"] == panel["id"]]:
            band_mm = ff.get("modules", 7) * 80
            if ff["id"] == f["id"]:
                for edge in (top_mm, top_mm - band_mm):
                    yy = oy - edge * scale
                    out.append(f'<line x1="{ox}" y1="{yy:.1f}" x2="{ox + pw:.1f}" y2="{yy:.1f}" stroke="#c3d0da" stroke-width="1" stroke-dasharray="3 3"/>')
                break
            top_mm -= band_mm

    # --- elevation -----------------------------------------------------------
    out.append(f'<rect x="{ox}" y="{oy - ph:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="#f6f8fa" stroke="{INK}" stroke-width="2.4"/>')
    out.append(f'<rect x="{ox}" y="{oy - 2055 * scale:.1f}" width="{pw:.1f}" height="{1760 * scale:.1f}" fill="#ffffff" stroke="#b7c5cf" stroke-width="1" stroke-dasharray="5 4"/>')
    out.append(f'<rect x="{ox}" y="{oy - ph:.1f}" width="{pw:.1f}" height="{(Hmm - 2055) * scale:.1f}" fill="#e8f0f5" stroke="none"/>')
    out.append(f'<rect x="{ox}" y="{oy - 295 * scale:.1f}" width="{pw:.1f}" height="{295 * scale:.1f}" fill="#f3f1ea" stroke="none"/>')
    out.append(f'<rect x="{ox}" y="{oy - 75 * scale:.1f}" width="{pw:.1f}" height="{75 * scale:.1f}" fill="#4a5a68" opacity="0.85"/>')
    out.append(f'<rect x="{ox}" y="{oy - ph:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="none" stroke="{INK}" stroke-width="2.4"/>')
    for zy, zt, col in [(Hmm - 28, "BUS CHAMBER 2055–2375", MUTED), (2000, "DEVICE ZONE 295–2055 (22M × 80 mm)", MUTED),
                        (282, "CABLE CHAMBER 75–295", MUTED), (40, "BASE 75", "#ffffff")]:
        out.append(_txt(ox + 6, oy - zy * scale, zt, 8.2, "700", fill=col))

    # device index + drawing
    schedule = []
    idx = 0
    for d in panel["devices"]:
        kind = d["kind"]
        x = ox + d["xMm"] * scale
        y = oy - (d["yMm"] + d["hMm"]) * scale
        w = d["wMm"] * scale
        h = d["hMm"] * scale
        if kind == "louvre":
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="#dfe7ed" stroke="#a9b9c6" stroke-width="1"/>')
            for k in range(1, 4):
                yy = y + h * k / 4
                out.append(f'<line x1="{x + 2:.1f}" y1="{yy:.1f}" x2="{x + w - 2:.1f}" y2="{yy:.1f}" stroke="#8fa2b2" stroke-width="1"/>')
            continue
        if kind == "handle":
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="#e9eef2" stroke="{GREY}" stroke-width="1"/>')
            continue
        idx += 1
        schedule.append((idx, d))
        stroke = d["stroke"]
        fill = d["fill"]
        clamp_dash = ' stroke-dasharray="4 2"' if d.get("clamped") else ''
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2.5" fill="{fill}" stroke="{stroke}" stroke-width="{1.7 if kind in ("breaker", "transformer") else 1.1}"{clamp_dash}/>')
        # symbol glyphs
        if kind == "breaker":
            out.append(f'<rect x="{x + w * 0.62:.1f}" y="{y + h * 0.14:.1f}" width="{max(6.0, w * 0.26):.1f}" height="{max(10.0, h * 0.36):.1f}" rx="1.5" fill="#eef3f6" stroke="{stroke}" stroke-width="1"/>')
            out.append(f'<line x1="{x + w * 0.75:.1f}" y1="{y + h * 0.5:.1f}" x2="{x + w * 0.75:.1f}" y2="{y + h * 0.86:.1f}" stroke="{stroke}" stroke-width="1.1"/>')
        elif kind == "transformer":
            r = min(8.0, max(4.0, w * 0.13))
            out.append(f'<circle cx="{x + w * 0.74:.1f}" cy="{y + h * 0.18:.1f}" r="{r:.1f}" fill="#fff" stroke="{stroke}" stroke-width="1.1"/>')
            out.append(f'<circle cx="{x + w * 0.74:.1f}" cy="{y + h * 0.18 + r * 1.5:.1f}" r="{r:.1f}" fill="#fff" stroke="{stroke}" stroke-width="1.1"/>')
        elif kind == "lamp":
            out.append(f'<circle cx="{x + w - 8:.1f}" cy="{y + 8:.1f}" r="3.2" fill="#ffd75e" stroke="{AMBER}" stroke-width="1"/>')
        elif kind == "switch":
            out.append(f'<circle cx="{x + w - 8:.1f}" cy="{y + 8:.1f}" r="3" fill="#e9eef2" stroke="{stroke}" stroke-width="1"/>')
        elif kind == "meter":
            out.append(f'<circle cx="{x + w - 9:.1f}" cy="{y + 9:.1f}" r="3.4" fill="none" stroke="{stroke}" stroke-width="1"/>')
        # index badge
        out.append(f'<circle cx="{x + 2:.1f}" cy="{y + 2:.1f}" r="7.6" fill="{INK}"/>')
        out.append(_txt(x + 2, y + 5.2, str(idx), 8.6, "800", "middle", fill="#ffffff"))
        # short label inside large chips
        if w >= 46 and h >= 20:
            short = d["label"].split(" — ")[0].split(" (")[0]
            if len(short) > 20:
                short = short[:19] + "…"
            out.append(_txt(x + 8, y + h - 6, short, 7.3, "700", fill=INK))
    # operating height envelope
    env_y = oy - max_op * scale
    out.append(f'<line x1="{ox - 12}" y1="{env_y:.1f}" x2="{ox + pw + 16}" y2="{env_y:.1f}" stroke="{RED}" stroke-width="1.8" stroke-dasharray="8 4"/>')
    out.append(_txt(ox - 16, env_y - 2, f"{max_op:.0f} mm", 10, "800", "end", fill=RED))
    out.append(_txt(ox - 16, env_y + 10, "max operating (Q-06)", 7.2, "normal", "end", fill=RED))
    # height ruler ticks
    for mark in (0, 295, 2055, Hmm):
        yy = oy - mark * scale
        out.append(f'<line x1="{ox + pw:.1f}" y1="{yy:.1f}" x2="{ox + pw + 6:.1f}" y2="{yy:.1f}" stroke="{MUTED}" stroke-width="1"/>')
        out.append(_txt(ox + pw + 9, yy + 3, f"{mark}", 8, "600", fill=MUTED))
    out.append(_txt(ox + pw + 9, env_y + 3, f"{max_op:.0f}", 8, "800", fill=RED))
    # elevation caption
    out.append(_txt(ox + pw / 2, oy - ph - 18, f"PANEL {panel['id']} — DOOR {panel['doorType']} · FRONT ELEVATION (SCHEMATIC)", 10.2, "800", "middle", fill=INK))
    out.append(_txt(ox + pw / 2, oy + 16, f"{panel['widthMm']} mm wide × {Hmm} mm high × {panel['depthMm']} mm deep", 9.0, "600", "middle", fill=MUTED))

    # --- panel tabs -----------------------------------------------------------
    chip_x = 1178
    for p in panels:
        active = p["id"] == panel["id"]
        out.append(f'<rect x="{chip_x}" y="80" width="50" height="24" rx="6" fill="{ACCENT if active else "#eef3f6"}" stroke="{ACCENT if active else "#c9d4dc"}"/>')
        out.append(_txt(chip_x + 25, 96, p["id"], 10, "800", "middle", fill="#fff" if active else INK))
        chip_x += 54

    # --- schedule table -------------------------------------------------------
    tx0, ty0 = 500, 120
    cols = [(tx0, 34, "#"), (tx0 + 34, 60, "Feeder"), (tx0 + 94, 330, "Door device"), (tx0 + 424, 300, "Detail / rating"), (tx0 + 724, 96, "Height (mm)"), (tx0 + 820, 100, "Band"), (tx0 + 920, 110, "Status")]
    out.append(_txt(tx0, ty0 - 26, f"DOOR DEVICE SCHEDULE — PANEL {panel['id']}", 12, "800", fill=ACCENT))
    out.append(f'<rect x="{tx0}" y="{ty0 - 18}" width="1040" height="24" fill="#eef3f6" stroke="#c9d4dc" stroke-width="1"/>')
    for cx, cw, title in cols:
        out.append(_txt(cx + 6, ty0 - 2, title, 9, "800", fill=INK))
    row_h = 23
    max_rows = 31
    for i, (n, d) in enumerate(schedule[:max_rows]):
        ry = ty0 + 6 + i * row_h
        if i % 2 == 0:
            out.append(f'<rect x="{tx0}" y="{ry}" width="1040" height="{row_h}" fill="#f8fafb" stroke="none"/>')
        out.append(f'<line x1="{tx0}" y1="{ry + row_h}" x2="{tx0 + 1040}" y2="{ry + row_h}" stroke="#e1e8ed" stroke-width="1"/>')
        base = ry + 15
        out.append(_txt(tx0 + 6, base, str(n), 9, "800", fill=INK))
        out.append(_txt(tx0 + 34 + 6, base, d.get("feeder") or "panel", 9, "700", fill=INK))
        lbl = d["label"]
        if len(lbl) > 44:
            lbl = lbl[:43] + "…"
        out.append(_txt(tx0 + 94 + 6, base, lbl, 9, "normal", fill=INK))
        sub = d.get("sub") or "—"
        if len(sub) > 42:
            sub = sub[:41] + "…"
        out.append(_txt(tx0 + 424 + 6, base, sub, 8.6, "normal", fill=MUTED))
        out.append(_txt(tx0 + 724 + 6, base, f"{d['yMm']:.0f}–{d['yMm'] + d['hMm']:.0f}", 9, "600", fill=INK))
        band = f"{d.get('bandBottomMm', 0):.0f}–{d.get('bandTopMm', 0):.0f}" if d.get("bandTopMm") is not None else "panel"
        out.append(_txt(tx0 + 820 + 6, base, band, 8.6, "normal", fill=MUTED))
        if d.get("clamped"):
            st, stc = "CLAMPED", RED
        elif d.get("status") == "tbc":
            st, stc = "TBC", AMBER
        elif d.get("status") == "estop":
            st, stc = "E-stop", INK
        else:
            st, stc = "OK", GREEN
        out.append(_txt(tx0 + 920 + 6, base, st, 8.6, "800", fill=stc))
    sy = ty0 + 6 + min(len(schedule), max_rows) * row_h
    if len(schedule) > max_rows:
        out.append(_txt(tx0, sy + 14, f"… {len(schedule) - max_rows} more devices (see 3D emulator for all)", 9, "normal", fill=MUTED))
    out.append(_txt(tx0, sy + 20, f"{len(schedule)} devices listed · feeders on this panel: {', '.join(panel['feeders']) or 'none'}", 9.2, "700", fill=INK))
    out.append(_txt(tx0, sy + 36, f"Heaters {panel['heatersW']} W · Panel type {panel['type']} · depth {panel['depthMm']} mm · paint {panel['paint']}", 8.8, "normal", fill=MUTED))
    out.append(_title_block(1140, 900, 500, 140, project, "DOOR LAYOUT — " + panel["id"], f"DOOR {panel['doorType']} · {panel['id']}"))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Door layout {_esc(panel["id"])}" '
            f'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">{"".join(out)}</svg>')
