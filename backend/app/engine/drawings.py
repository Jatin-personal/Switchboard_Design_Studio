"""Deterministic SVG drawings generated from the design model.

The AI never places lines or symbols here. Every coordinate is computed from the
structured model (panel widths, device zones, operating-height limit), so a
rating swap or an added spare redraws the SLD, GA, door layouts and 3D together.
"""
from __future__ import annotations

import html
import math
from datetime import datetime, timezone

from .view import answer_value

INK = "#12263a"
MUTED = "#5b6b7a"
LINE = "#1f3b52"
ACCENT = "#0e6b8c"
RED = "#b3261e"
AMBER = "#b06a00"
GREEN = "#1d6a45"
GREY = "#8a98a5"
PAPER = "#ffffff"
SOFT = "#eef3f6"


def _esc(s):
    return html.escape(str(s), quote=True)


def _now():
    return datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")


def _txt(x, y, s, size=12, weight="normal", anchor="start", fill=INK, cls="", halo=False, style=""):
    extra = ' paint-order="stroke" stroke="#ffffff" stroke-width="4" stroke-linejoin="round"' if halo else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{fill}" class="{cls}"{extra}{(" style=" + chr(34) + style + chr(34)) if style else ""}>{_esc(s)}</text>')


def _wrap(text, width):
    words = str(text).split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= width:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _title_block(x, y, w, h, project, drawing, sheet_label, extra=None):
    meta = project["meta"]
    signed = project.get("signoff", {}).get("status") == "signed"
    issued = bool(meta.get("issued")) and signed
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fbfcfd" stroke="{LINE}" stroke-width="1.4"/>']
    rows = [
        (meta["name"], True),
        (f"Client: {meta['client']} · P.O. {meta['po']} · Item {meta['item']} · Instruction {meta['instructionItem']}", False),
        (drawing, True),
        (f"Sheet {sheet_label} · Scale NTS · Rev {meta.get('revision', 'R0')} · {_now()}", False),
    ]
    ry = y + 22
    for text, bold in rows:
        out.append(_txt(x + 10, ry, text, 12 if bold else 10.5, "700" if bold else "normal", fill=INK if bold else MUTED))
        ry += 21 if bold else 19
    status = "ISSUED FOR CLIENT" if issued else "DRAFT — NOT FOR CONSTRUCTION"
    fill = "#e3f3ea" if issued else "#fff1d6"
    out.append(f'<rect x="{x + 10}" y="{y + h - 36}" width="{w - 20}" height="26" rx="3" fill="{fill}" stroke="{AMBER if not issued else GREEN}" stroke-width="1"/>')
    out.append(_txt(x + w / 2, y + h - 18, status, 11.5, "800", "middle", fill=GREEN if issued else "#8a5200"))
    if extra:
        out.append(_txt(x + w - 10, y + h - 42, extra, 9.5, "normal", "end", fill=MUTED))
    return "".join(out)


def _sheet_frame(w, h, project, title, subtitle, sheet_label, drawing, notes=None, notes_span=(44, 980)):
    s = [f'<rect x="0" y="0" width="{w}" height="{h}" fill="{PAPER}"/>',
         f'<rect x="16" y="16" width="{w - 32}" height="{h - 32}" fill="none" stroke="{LINE}" stroke-width="2"/>',
         _txt(44, 52, title, 21, "800", fill=INK),
         _txt(44, 72, subtitle, 11.5, "normal", fill=MUTED),
         _txt(w - 44, 52, sheet_label, 13, "700", "end", fill=INK),
         _txt(w - 44, 70, "Generated from the design model · DRAFT for engineering review", 10.5, "normal", "end", fill=MUTED)]
    if notes:
        nx, ny = notes_span[0], 846
        nw = notes_span[1] - notes_span[0]
        s.append(f'<rect x="{nx}" y="{ny}" width="{nw}" height="178" rx="4" fill="#fbfcfd" stroke="#c9d4dc" stroke-width="1"/>')
        s.append(_txt(nx + 12, ny + 20, "NOTES / OPEN ITEMS", 11, "800", fill=ACCENT))
        ty = ny + 38
        for n in notes[:10]:
            for part in _wrap(n, int(nw / 5.6)):
                s.append(_txt(nx + 12, ty, part, 9.8, fill=INK))
                ty += 13.5
            ty += 2
            if ty > ny + 170:
                break
    return "".join(s)


# ---------------------------------------------------------------------------
# Single line diagram
# ---------------------------------------------------------------------------
SHEETS = [
    {"id": 1, "label": "SH 1", "panels": ["1F", "2F", "3F"], "title": "Incomer 1F1 + feeders 2F1 – 3F2"},
    {"id": 2, "label": "SH 2", "panels": ["4F", "5F", "6F"], "title": "Feeders 4F1 – 6F2"},
    {"id": 3, "label": "SH 3", "panels": ["7F", "8F", "9F"], "title": "Feeders 7F2 – 9F4 + auxiliary supply"},
]


def sld_meta(project):
    feeders = project["model"]["feeders"]
    out = []
    for sh in SHEETS:
        fs = [f for f in feeders if f["panelId"] in sh["panels"] and f["type"] != "EMPTY"]
        out.append({"id": sh["id"], "label": sh["label"], "title": sh["title"], "feeders": [f["tag"] for f in fs]})
    return out


def _breaker_symbol(x, y, w, h, kind, spare=False):
    """Draw a breaker box; y is the top. Returns svg."""
    stroke = GREY if spare else LINE
    dash = ' stroke-dasharray="5 3"' if spare else ""
    s = [f'<rect x="{x - w / 2:.1f}" y="{y}" width="{w}" height="{h}" fill="{"#f4f6f8" if spare else "#ffffff"}" stroke="{stroke}" stroke-width="2"{dash}/>']
    if kind == "ACB":
        # draw-out: two contact blocks + switch blade
        s.append(f'<rect x="{x - w / 2 + 5}" y="{y + 5}" width="7" height="7" fill="{stroke}"/>')
        s.append(f'<rect x="{x + w / 2 - 12}" y="{y + h - 12}" width="7" height="7" fill="{stroke}"/>')
        s.append(f'<line x1="{x + 6}" y1="{y + h - 10}" x2="{x - 8}" y2="{y + 16}" stroke="{stroke}" stroke-width="2.2"/>')
        s.append(f'<line x1="{x - 8}" y1="{y + 16}" x2="{x - 16}" y2="{y + 10}" stroke="{stroke}" stroke-width="1.2"/>')
        s.append(f'<line x1="{x - 14}" y1="{y + 22}" x2="{x + 6}" y2="{y + 16}" stroke="{stroke}" stroke-width="1" stroke-dasharray="2 2"/>')
    else:
        # MCCB / MPCB: single switch with cross
        s.append(f'<line x1="{x - w / 2 + 8}" y1="{y + h - 8}" x2="{x + w / 2 - 10}" y2="{y + 9}" stroke="{stroke}" stroke-width="2.2"/>')
        s.append(f'<line x1="{x - 5}" y1="{y + h / 2 - 6}" x2="{x + 5}" y2="{y + h / 2 + 5}" stroke="{stroke}" stroke-width="1.4"/>')
        s.append(f'<line x1="{x + 5}" y1="{y + h / 2 - 6}" x2="{x - 5}" y2="{y + h / 2 + 5}" stroke="{stroke}" stroke-width="1.4"/>')
    return "".join(s)


def _transformer_symbol(x, cy, r=15, color=LINE):
    return (f'<circle cx="{x}" cy="{cy - r * 0.72:.1f}" r="{r}" fill="#fff" stroke="{color}" stroke-width="2"/>'
            f'<circle cx="{x}" cy="{cy + r * 0.72:.1f}" r="{r}" fill="#fff" stroke="{color}" stroke-width="2"/>')


def _ct_symbol(x, y, color=LINE):
    return (f'<circle cx="{x}" cy="{y}" r="10" fill="#fff" stroke="{color}" stroke-width="2"/>'
            f'<line x1="{x - 5}" y1="{y}" x2="{x + 5}" y2="{y}" stroke="{color}" stroke-width="1.6"/>')


def is_demo(project):
    return (project.get("meta", {}).get("template") or ("pcc2" if project.get("complianceBase") else "generic")) == "pcc2"


def _rating_txt(f):
    return f"{f['ratingA']} A" if f.get("ratingA") else "rating TBC"


def feeder_column(x, f, top_y=378, bottom_y=770):
    """Draw one outgoing feeder column hanging from the busbar. x is the column centre."""
    s = []
    spare = bool(f.get("spare"))
    color = GREY if spare else LINE
    ftype = f.get("type")
    dash = ' stroke-dasharray="6 4"' if spare else ""
    tag = f["tag"]
    s.append(_txt(x, top_y - 22, tag, 15, "800", "middle", fill=INK))
    status = "SPARE" if spare else ("CONTROL" if ftype == "CT" else "LOADED")
    chip_w = 62
    s.append(f'<rect x="{x - chip_w / 2:.1f}" y="{top_y - 15}" width="{chip_w}" height="15" rx="7" fill="{"#eef1f4" if spare else ("#e6f0f6" if status == "LOADED" else "#f1ecf8")}" stroke="none"/>')
    s.append(_txt(x, top_y - 4, status, 8.5, "800", "middle", fill=GREY if spare else (ACCENT if status == "LOADED" else "#5b3f8c")))
    # drop from busbar
    s.append(f'<line x1="{x}" y1="334" x2="{x}" y2="{top_y}" stroke="{color}" stroke-width="2"{dash}/>')

    if ftype == "CT":
        # MPCB
        s.append(_breaker_symbol(x, top_y + 2, 36, 24, "MCCB", False))
        s.append(_txt(x + 26, top_y + 17, f.get("upstream", "MPCB 3RV"), 9.5, "600", fill=INK))
        s.append(f'<line x1="{x}" y1="{top_y + 26}" x2="{x}" y2="{top_y + 36}" stroke="{color}" stroke-width="2"/>')
        cy = top_y + 56
        s.append(_transformer_symbol(x, cy, 13))
        s.append(_txt(x + 22, cy - 6, f.get("tag", ""), 12.5, "800", fill=INK))
        s.append(_txt(x + 22, cy + 8, str(f.get("ratio", "")).replace(" AC", ""), 9.5, fill=INK))
        s.append(_txt(x + 22, cy + 21, f"{f.get('ratingKva', 2)} kVA", 9.5, fill=MUTED))
        line_from = cy + 22
        s.append(f'<line x1="{x}" y1="{line_from}" x2="{x}" y2="{top_y + 148}" stroke="{color}" stroke-width="2"/>')
        # secondary MCB
        s.append(_breaker_symbol(x, top_y + 110, 30, 22, "MCCB", False))
        s.append(_txt(x + 22, top_y + 125, f.get("secondary", "MCB"), 9.5, "600", fill=INK))
        # aux bus
        ab_y = top_y + 148
        s.append(f'<line x1="{x - 34}" y1="{ab_y}" x2="{x + 78}" y2="{ab_y}" stroke="{ACCENT}" stroke-width="4" stroke-linecap="round"/>')
        bus = f.get("bus", "B1–B2")
        s.append(_txt(x, ab_y + 16, f"AUX BUS {bus}", 10, "800", "middle", fill=ACCENT))
        volt = "240 V AC" if "240" in str(f.get("ratio", "")) else "110 V AC"
        s.append(_txt(x, ab_y + 29, volt, 9.5, "600", "middle", fill=ACCENT))
        for i, ln in enumerate(_wrap(f.get("description", ""), 22)):
            s.append(_txt(x, ab_y + 46 + i * 12, ln, 9.2, "600", "middle", fill=INK, halo=True))
        s.append(_txt(x, bottom_y + 6, f"{f.get('wiring', '—')} · {f.get('door', '—')}", 9.5, "600", "middle", fill=MUTED))
        return "".join(s)

    # Power feeder: breaker
    if ftype == "ACB":
        bw, bh = 62, 54
        s.append(_breaker_symbol(x, top_y + 2, bw, bh, "ACB", spare))
        s.append(_txt(x + 40, top_y + 20, _rating_txt(f), 13, "800", fill=INK))
        s.append(_txt(x + 40, top_y + 34, "ACB 3WT", 10, "600", fill=MUTED))
        s.append(_txt(x + 40, top_y + 47, f"comp {f.get('compCode')}", 9.2, fill=MUTED))
    else:
        bw, bh = 46, 38
        s.append(_breaker_symbol(x, top_y + 4, bw, bh, "MCCB", spare))
        s.append(_txt(x + 32, top_y + 20, _rating_txt(f), 13, "800", fill=INK))
        s.append(_txt(x + 32, top_y + 34, "MCCB 3VJ", 10, "600", fill=MUTED))
        s.append(_txt(x + 32, top_y + 47, f"comp {f.get('compCode')}", 9.2, fill=MUTED))
    y_after = top_y + 2 + bh + 4
    # CT
    ct_y = max(y_after + 22, top_y + 82)
    s.append(f'<line x1="{x}" y1="{y_after}" x2="{x}" y2="{ct_y - 10}" stroke="{color}" stroke-width="2"{dash}/>')
    s.append(_ct_symbol(x, ct_y, color))
    ct_txt = f"CT {f.get('ct') or 'TBC'}"
    s.append(_txt(x + 18, ct_y - 2, ct_txt, 9.8, "700", fill=INK))
    s.append(_txt(x + 18, ct_y + 11, f.get("ctClass", "Cl 1.0, 10 VA"), 8.8, fill=MUTED))
    # line down to cable end
    s.append(f'<line x1="{x}" y1="{ct_y + 10}" x2="{x}" y2="{bottom_y}" stroke="{color}" stroke-width="2"{dash}/>')
    s.append(f'<line x1="{x - 7}" y1="{bottom_y + 6}" x2="{x + 7}" y2="{bottom_y - 6}" stroke="{color}" stroke-width="2.2"/>')
    # description & load
    dy = ct_y + 34
    desc_lines = _wrap(f.get("description", ""), 24)[:3]
    for i, ln in enumerate(desc_lines):
        s.append(_txt(x, dy + i * 13, ln, 9.6, "700", "middle", fill=INK, halo=True))
    dy += len(desc_lines) * 13 + 4
    if f.get("loadKva") is not None:
        load_txt = f"{f['loadKva']:,.2f} kVA" + (f" · {f['loadA']:,.1f} A" if f.get("loadA") is not None else "")
        s.append(_txt(x, dy + 4, load_txt, 9.5, "600", "middle", fill=ACCENT, halo=True))
    elif f.get("loadA") is not None:
        s.append(_txt(x, dy + 4, f"{f['loadA']:,.1f} A", 9.5, "600", "middle", fill=ACCENT, halo=True))
    if f.get("relay"):
        s.append(_txt(x, dy + 18, f"Relay {f['relay'].split(' + ')[0]}", 9, "normal", "middle", fill=MUTED, halo=True))
    # cable label below end
    s.append(_txt(x, bottom_y + 22, f.get("cable") or "Cable TBC", 9.5, "600", "middle", fill=INK))
    s.append(_txt(x, bottom_y + 36, f"{f.get('wiring', '—')} · {f.get('door', '—')}", 9.2, "normal", "middle", fill=MUTED))
    return "".join(s)


def sld_svg(project, view, sheet=1):
    m = project["model"]
    W, H = 1680, 1080
    sheet = max(1, min(3, int(sheet)))
    demo = is_demo(project)
    if demo:
        sh = SHEETS[sheet - 1]
    else:
        all_pids = [p["id"] for p in m["panels"]]
        sh = {"id": 1, "label": "SH 1", "panels": all_pids if sheet == 1 else [], "title": "Single line diagram — provisional arrangement"}
    feeders_by_panel = {}
    for f in m["feeders"]:
        if f["type"] == "EMPTY" or f.get("isIncomer"):
            continue
        feeders_by_panel.setdefault(f["panelId"], []).append(f)
    cols = []
    for pid in sh["panels"]:
        cols.extend(feeders_by_panel.get(pid, []))

    out = [_sheet_frame(W, H, project, "SINGLE LINE DIAGRAM — IT-110" if demo else "SINGLE LINE DIAGRAM (PROVISIONAL)",
                        f"{project['meta']['name']} · {sh['title']}", f"{sh['label']} · {sheet} of 3",
                        "SLD IT-110 (reconstructed)" if demo else "SLD — provisional, generated from model", notes=view_notes(project, view, sheet))]
    # busbar
    bus_y = 326
    out.append(f'<line x1="48" y1="{bus_y}" x2="{W - 44}" y2="{bus_y}" stroke="{LINE}" stroke-width="7" stroke-linecap="round"/>')
    out.append(f'<line x1="48" y1="{bus_y + 9}" x2="{W - 44}" y2="{bus_y + 9}" stroke="{ACCENT}" stroke-width="2.5" stroke-linecap="round"/>')
    r = m["ratings"]
    bus_cfg = m.get("busbars", {}).get("main", {}).get("configuration", "TBC")
    out.append(_txt(46, bus_y - 13, f"MAIN BUSBAR · 3Ph 3W · {r['ratedVoltageV']} V · {r.get('ratedCurrentA') or 'TBC'} A · {r.get('faultLevelKA') or 'TBC'} kA {r.get('faultDurationS') or 'TBC'} s · {bus_cfg} per phase", 11, "700", fill=INK))
    inc = next((f for f in m["feeders"] if f.get("isIncomer")), None)
    if sheet == 1:
        # incomer
        x = 292
        tx_kva = r.get("transformerKva")
        out.append(_txt(x, 96, f"FROM {tx_kva or 'TBC'} kVA TRANSFORMER · {r['ratedVoltageV']} V", 10.5, "700", "middle", fill=MUTED))
        out.append(f'<line x1="{x}" y1="102" x2="{x}" y2="118" stroke="{LINE}" stroke-width="2.4"/>')
        out.append(_transformer_symbol(x, 140, 15))
        out.append(_txt(x + 26, 136, f"{tx_kva or 'TBC'} kVA", 11, "700", fill=INK))
        out.append(_txt(x + 26, 150, f"FLC {view['faultBase']['flcA']:,.0f} A", 9.5, fill=MUTED))
        out.append(f'<line x1="{x}" y1="163" x2="{x}" y2="{bus_y - 4}" stroke="{LINE}" stroke-width="2.4"/>')
        # metering CT slashes
        out.append(f'<line x1="{x - 13}" y1="184" x2="{x + 13}" y2="176" stroke="{LINE}" stroke-width="2.4"/>')
        out.append(f'<line x1="{x - 13}" y1="196" x2="{x + 13}" y2="188" stroke="{LINE}" stroke-width="2.4"/>')
        if demo:
            out.append(_txt(x + 24, 182, "T1–T3 Cl 1.0 · 10 VA", 9.2, fill=INK))
            out.append(_txt(x + 24, 194, "T4–T6 5P10 · 10 VA", 9.2, fill=INK))
            # relay box
            out.append(f'<rect x="52" y="170" width="146" height="60" rx="4" fill="#fbfcfd" stroke="{ACCENT}" stroke-width="1.6"/>')
            out.append(_txt(62, 189, "K55  P3U30", 11.5, "800", fill=ACCENT))
            out.append(_txt(62, 203, "51 · 51N · 51G · 27 · 59", 9.2, fill=INK))
            out.append(_txt(62, 216, "K56 CDG11 51G · K21 VAJH13", 9.0, fill=INK))
            out.append(f'<line x1="198" y1="204" x2="{x - 36}" y2="240" stroke="{ACCENT}" stroke-width="1.2" stroke-dasharray="4 3"/>')
        # ACB
        out.append(_breaker_symbol(x, 230, 66, 56, "ACB", False))
        inc_tag = inc["tag"] if inc else "INCOMER"
        inc_rating = f"{inc['ratingA']} A · 3WT" if inc and inc.get("ratingA") else "rating TBC"
        out.append(_txt(x - 44, 264, inc_tag, 16, "800", "end", fill=INK))
        out.append(_txt(x - 44, 280, inc_rating, 10.5, "700", "end", fill=INK))
        out.append(_txt(x - 44, 294, f"Icu = Ics = Icw {r.get('faultLevelKA') or 'TBC'} kA", 8.8, "normal", "end", fill=MUTED))
        out.append(_txt(x + 44, 250, f"comp {inc.get('compCode')}" if inc else "incomer TBC", 9.5, "600", fill=MUTED))
        out.append(_txt(x + 44, 264, "draw-out · electrically operated", 9.2, fill=MUTED))
        out.append(_txt(x + 44, 278, (inc.get("cable") or "cable TBC") if inc else "cable TBC", 9.5, "600", fill=INK))
        out.append(_txt(x + 44, 292, f"{inc.get('wiring') or '—'} · {inc.get('door') or '—'}" if inc else "", 9.2, fill=MUTED))
        # outgoing columns
        n = max(1, len(cols))
        x0, x1 = 480, 1555
        step = (x1 - x0) / n if n > 1 else 0
    else:
        out.append(_txt(44, 112, f"BUS CONTINUED FROM SH {sheet - 1}", 10, "700", fill=MUTED))
        out.append(_txt(W - 44, 112, "BUS CONTINUES ON NEXT SHEET" if sheet < 3 else "BUS ENDS AT PANEL 9F — EXTENSION BOTH SIDES", 10, "700", "end", fill=MUTED))
        n = max(1, len(cols))
        x0, x1 = 122, 1555
        step = (x1 - x0) / n if n > 1 else 0

    for i, f in enumerate(cols):
        cx = (x0 + i * step) if n > 1 else (x0 + x1) / 2
        out.append(feeder_column(cx, f))

    if sheet == 3 and cols:
        # auxiliary busbar note (kept clear of cable labels at y <= 806 and the notes box at y >= 846)
        out.append(_txt(44, 826, "Auxiliary busbars B1–B2 (240 V AC) and B3–B4 (110 V AC) are drawn at the control transformer feeders; "
                                 "source arrangement is Q-08.", 9.5, "normal", fill=MUTED))

    # title block + notes
    out.append(_title_block(1120, 900, 520, 140, project, "SINGLE LINE DIAGRAM (SLD)", f"{sh['label']} of 3"))
    s = _sheet_frame_close(out)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Single line diagram {sh["label"]}" font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">' \
           f'<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#b9c6d0" stroke-width="1"/></pattern></defs>{s}</svg>'


def _sheet_frame_close(parts):
    return "".join(parts)


def view_notes(project, view, sheet):
    if not is_demo(project):
        notes = []
        r = project["model"]["ratings"]
        if sheet == 1:
            for c in view["checks"]:
                if c["id"] in ("CHK-01", "CHK-02", "CHK-03", "CHK-04"):
                    notes.append(f"{c['id']} {c['title']}: {c['result']} — {c['detail']}")
            for q in view["questions"]:
                if q["status"] == "open" and q.get("blocking"):
                    notes.append(f"Open blocking question {q['id']}: {q.get('question', q.get('title'))}")
        else:
            notes.append("No feeders allocated to this sheet for the current provisional arrangement.")
        if project["meta"].get("provisional"):
            notes.append("PROVISIONAL arrangement generated from the uploaded requirement and load list — panel sizes and feeder allocation are not a verified factory layout.")
        notes.append(f"Generated from design model rev {project['meta'].get('revision', 'R0')}. DRAFT — not for construction until signed off.")
        return notes
    notes = []
    answered = {q["id"]: q for q in view["questions"] if q["status"] == "resolved"}
    if sheet == 1:
        notes.append("Incomer 1F1: 3WT 4000 A ACB, Ics = Icu = Icw = 50 kA / 1 s. Metering CTs T1–T3 (Cl 1.0) and protection CTs T4–T6 (5P10).")
        notes.append("Protection: K55 P3U30 (51, 51N, 51G, 27, 59), K56 CDG11 (51G), K21 VAJH13 master trip. 95 relay and P3U30 UPS/DC supply are not yet drawn.")
        notes.append("T21–T23 shown as CT 4000/5 A on SH 3 legend conflict; line PT and bus PT (spec 3.1.11) are not drawn. See conflict CF-10.")
    elif sheet == 2:
        notes.append("Feeders 4F1–6F2 per approved Item 110 schedule / SLD REV3 feeder list. 6F1 and 6F2 are non-draw-out feeders on panel 6F (T3.5).")
        notes.append("Load data from customer load list Dt 15.07.26: Chiller 757.65 kVA / 1060.7 A; Water 862.64 kVA / 1207.7 A; DM 254.72 kVA / 356.6 A; Packaging 350 kVA / 490 A.")
        notes.append("Spare feeders 3F1, 3F2, 5F1 carry breaker, CT and cable per schedule but no load.")
    else:
        notes.append("Feeders 7F2–9F4: 3VJ MCCBs (630 A / 250 A) and 2 kVA control transformers 1T30 (415/240 V, 7F3) and T30 (415/110 V, 8F3).")
        notes.append("Conflict CF-05: spec 3.8.1 requires auxiliary transformers on the incomer line side; SLD REV3 draws them on outgoing feeders 7F3 / 8F3.")
        notes.append("EMPTY-1 (7M) compartments in 7F, 8F and 9F are provision for future feeders. Empty compartments are not feeders and are not in the nameplate list.")
    notes.append(f"Generated from design model rev {project['meta'].get('revision', 'R0')}. Any rating swap, added spare or lever change reruns checks and redraws this sheet.")
    return notes


# ---------------------------------------------------------------------------
# GA front view
# ---------------------------------------------------------------------------
def _dim_h(x1, x2, y, label, above=True, size=10.5, color=MUTED):
    t = y - 5 if above else y + 13
    return (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{color}" stroke-width="1"/>'
            f'<line x1="{x1}" y1="{y - 5}" x2="{x1}" y2="{y + 5}" stroke="{color}" stroke-width="1"/>'
            f'<line x1="{x2}" y1="{y - 5}" x2="{x2}" y2="{y + 5}" stroke="{color}" stroke-width="1"/>'
            + _txt((x1 + x2) / 2, t, label, size, "600", "middle", fill=color))


def _dim_v(x, y1, y2, label, left=True, size=10.5, color=MUTED):
    tx = x - 7 if left else x + 7
    anchor = "end" if left else "start"
    return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="{color}" stroke-width="1"/>'
            f'<line x1="{x - 5}" y1="{y1}" x2="{x + 5}" y2="{y1}" stroke="{color}" stroke-width="1"/>'
            f'<line x1="{x - 5}" y1="{y2}" x2="{x + 5}" y2="{y2}" stroke="{color}" stroke-width="1"/>'
            + _txt(tx, (y1 + y2) / 2, label, size, "600", anchor, fill=color))


def ga_svg(project, view):
    m = project["model"]
    c = m["construction"]
    panels = m["panels"]
    Hmm = c["heightMm"]
    total_w = sum(p["widthMm"] for p in panels)
    # scale: px per mm
    scale = 0.2
    W, H = 1680, 1080
    ox, oy = 120, 820  # origin: left of board, floor line (svg y)
    bw, bh = total_w * scale, Hmm * scale
    demo = is_demo(project)
    dep_note = ("Panels 1–3 depth 1360 mm (L4.5, 8PU ACB); panels 4–9 depth 1120 mm (T3.5 / F4.6). Add 50 mm to length and depth for doors and side covers."
                if demo else "Panel depths: " + ", ".join(sorted({"%s %d mm" % (x["id"], x["depthMm"]) for x in panels})) + ". Add 50 mm to length and depth for doors and side covers.")
    ship_notes = [f"Shipping section {s['id']} ({'/'.join(s['panels'])}): {s['lengthMm']} mm — " + ("below 2400 mm minimum, deviation" if s["status"] == "deviation" else "within 2400–3000 mm") for s in m["shippingSections"]]
    if demo:
        ga_notes = [
            "Height zones measured from floor: base ISMC 75 mm (0–75); cable chamber 75–295 (250 mm reserve); device zone 295–2055; bus chamber 2055–2375.",
            dep_note,
            "Shipping sections per GA REV5: 2700 / 2550 / 1990 mm. Section 3 is below the 2400 mm minimum in spec 3.3.8 — conflict CF-09, question Q-05.",
            "Recommended clearance 1500 mm front / 1000 mm rear (instruction 2.02.09). Incomer panel painted post office red (IS-5 shade 538).",
            "Door types: D24 (1F) · D27 (2F, 3F, 6F) · D29 (4F, 5F) · D1 (7F, 8F, 9F MCCB) · D2 (7F, 8F control transformer).",
            "All dimensions in mm. Drawing generated from the design model — update panel widths or feeders and this view is redrawn.",
        ]
    else:
        ga_notes = [
            "PROVISIONAL arrangement generated from the uploaded requirement / load list — panel widths, depths and feeder allocation are not a verified factory layout.",
            "Height zones measured from floor: base 0–75; cable chamber 75–295; device zone 295–2055 (22 modules × 80 mm); bus chamber 2055–2375.",
            dep_note,
            *ship_notes,
            "All dimensions in mm. Drawing generated from the design model — edit the model in the 3D emulator and this view is redrawn.",
        ]
    out = [_sheet_frame(W, H, project, "GA — FRONT VIEW (REQUIREMENT BASED)" if demo else "GA — FRONT VIEW (PROVISIONAL)",
                        f"{project['meta']['name']} · single front, rear cable alley · overall {total_w} × {Hmm} mm (+50 mm doors / side covers)",
                        "GA REQ5 (reconstructed)" if demo else "GA — provisional", "GENERAL ARRANGEMENT — FRONT VIEW", notes=ga_notes, notes_span=(44, 1100))]
    # floor
    out.append(f'<line x1="50" y1="{oy}" x2="{W - 50}" y2="{oy}" stroke="{INK}" stroke-width="2"/>')
    for i in range(0, 33):
        xx = 50 + i * 50
        out.append(f'<line x1="{xx}" y1="{oy}" x2="{xx - 10}" y2="{oy + 12}" stroke="#9fb0bd" stroke-width="1"/>')

    # shipping section brackets above
    sec_by_panel = {}
    for s in m["shippingSections"]:
        for pid in s["panels"]:
            sec_by_panel[pid] = s
    x_cursor = 0.0
    for s in m["shippingSections"]:
        xs = [p for p in panels if p["id"] in s["panels"]]
        sw = sum(p["widthMm"] for p in xs) * scale
        sx = ox + x_cursor * scale
        col = RED if s["status"] == "deviation" else ACCENT
        out.append(f'<path d="M{sx + 2:.1f} {oy - bh - 74} v-10 h{sw - 4:.1f} v10" fill="none" stroke="{col}" stroke-width="2"/>')
        out.append(_txt(sx + sw / 2, oy - bh - 92, f"SHIPPING SECTION {s['id']}", 11, "800", "middle", fill=col))
        out.append(_txt(sx + sw / 2, oy - bh - 78, f"{s['lengthMm']} mm" + ("  ⚠ BELOW 2400 mm" if s["status"] == "deviation" else "  ✓ within 2400–3000"), 10, "600", "middle", fill=col))
        out.append(f'<line x1="{sx:.1f}" y1="{oy - bh - 66}" x2="{sx:.1f}" y2="{oy + 18}" stroke="{col}" stroke-width="1" stroke-dasharray="5 4"/>')
        x_cursor += sum(p["widthMm"] for p in xs)
    last_x = ox + total_w * scale
    out.append(f'<line x1="{last_x:.1f}" y1="{oy - bh - 66}" x2="{last_x:.1f}" y2="{oy + 18}" stroke="{ACCENT}" stroke-width="1" stroke-dasharray="5 4"/>')

    # board body
    out.append(f'<rect x="{ox}" y="{oy - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="#f7f9fa" stroke="{INK}" stroke-width="2.2"/>')
    # horizontal zone lines
    zones = c["zonesMm"]
    labels = {"base": "BASE 0–75 (ISMC)", "cable": "CABLE CHAMBER 75–295 (250 reserve)", "device": "DEVICE ZONE 295–2055", "bus": "BUS CHAMBER 2055–2375"}
    for zid, (y0, y1) in zones.items():
        zy_top = oy - y1 * scale
        zh = (y1 - y0) * scale
        out.append(f'<line x1="{ox}" y1="{zy_top:.1f}" x2="{ox + bw:.1f}" y2="{zy_top:.1f}" stroke="#b7c5cf" stroke-width="1" stroke-dasharray="4 3"/>')
        if zid == "bus":
            out.append(f'<rect x="{ox}" y="{zy_top:.1f}" width="{bw:.1f}" height="{zh:.1f}" fill="#e8f0f5" stroke="none"/>')
            for px in range(int(ox) + 20, int(ox + bw) - 10, 46):
                out.append(f'<circle cx="{px}" cy="{zy_top + zh / 2:.1f}" r="3.2" fill="{ACCENT}" opacity="0.55"/>')
        if zid == "cable":
            out.append(f'<rect x="{ox}" y="{zy_top:.1f}" width="{bw:.1f}" height="{zh:.1f}" fill="#f3f1ea" stroke="none"/>')

    # panels
    px_cursor = 0.0
    for p in panels:
        pw_mm, pd = p["widthMm"], p["depthMm"]
        pw = pw_mm * scale
        px = ox + px_cursor * scale
        body_top = oy - (Hmm - 75) * scale   # above base
        # side gap / shipping section joints
        prev_section = sec_by_panel.get(panels[panels.index(p) - 1]["id"]) if panels.index(p) > 0 else None
        this_section = sec_by_panel.get(p["id"])
        is_joint = prev_section is not None and prev_section["id"] != this_section["id"]
        # panel outline
        joint_dash = ' stroke-dasharray="7 3"' if is_joint else ''
        out.append(f'<rect x="{px + 1.5:.1f}" y="{body_top:.1f}" width="{pw - 3:.1f}" height="{(Hmm - 75) * scale:.1f}" fill="{p.get("paintHex", "#c9ced4") if p["id"] == "1F" else "#fbfcfd"}" stroke="{INK if not is_joint else RED}" stroke-width="{2.4 if is_joint else 1.4}"{joint_dash}/>')
        if p["id"] == "1F":
            # red panel with a lighter inset device area
            out.append(f'<rect x="{px + 14:.1f}" y="{body_top + 14:.1f}" width="{pw - 28:.1f}" height="{(Hmm - 200) * scale:.1f}" fill="#fbfcfd" stroke="#7c1a14" stroke-width="1.2" rx="3"/>')
        # panel head label
        out.append(_txt(px + pw / 2, oy - bh - 30, p["id"], 15, "800", "middle", fill=INK))
        out.append(_txt(px + pw / 2, oy - bh - 16, f"{pw_mm} mm · D{p['depthMm']}", 9.8, "600", "middle", fill=MUTED))
        out.append(_txt(px + pw / 2, oy + 16, f"{p['widthMm']}", 9.5, "600", "middle", fill=INK))
        # panel details inside body
        cycle = p["id"]
        # device zone coordinates
        dz_top = oy - 2055 * scale
        dz_bot = oy - 295 * scale
        # small caption at top inside — shrink / trim so it always fits the panel width
        nm = p.get("name") or ""
        fs = 9.2
        if len(nm) * 0.56 * fs > pw - 8:
            fs = max(6.8, (pw - 8) / (0.56 * max(1, len(nm))))
        if len(nm) * 0.56 * fs > pw - 6:
            nm = nm[: max(4, int((pw - 8) / (0.56 * fs)) - 1)].rstrip() + "…"
        out.append(_txt(px + pw / 2, dz_top + 16, nm, fs, "600", "middle", fill=MUTED))
        # feeder rows inside device zone (approximate physical layout: band height = modules*80mm)
        feeders = [f for f in m["feeders"] if f["panelId"] == p["id"]]
        y_top_mm = 2055.0
        for f in feeders:
            band_mm = f.get("modules", 7) * 80
            band_h = band_mm * scale
            band_top = oy - y_top_mm * scale
            band_bot = band_top + band_h
            # draw compartment boundary
            if f["type"] == "EMPTY":
                out.append(f'<rect x="{px + 8:.1f}" y="{band_top + 3:.1f}" width="{pw - 16:.1f}" height="{band_h - 6:.1f}" fill="url(#hatch)" stroke="#9fb0bd" stroke-width="1" stroke-dasharray="4 3"/>')
                out.append(_txt(px + pw / 2, (band_top + band_bot) / 2, "EMPTY-1 (7M)", 8.2, "700", "middle", fill=MUTED))
            else:
                tone = "#eef3f7" if f["type"] in ("ACB", "MCCB") else "#f2eefa"
                out.append(f'<rect x="{px + 8:.1f}" y="{band_top + 3:.1f}" width="{pw - 16:.1f}" height="{band_h - 6:.1f}" fill="{tone}" stroke="#6d8294" stroke-width="1" rx="2"/>')
                if f["type"] == "CT":
                    sym = f"TR {f.get('tag', '')} · {f.get('ratio', '').replace(' AC', '')}"
                    sym2 = f"{f.get('ratingKva', 2)} kVA · D2"
                elif f["type"] == "ACB":
                    sym = f"{f['tag']} · {f['ratingA']} A ACB"
                    sym2 = f"3WT · comp {f['compCode']}"
                else:
                    sym = f"{f['tag']} · {f['ratingA']} A MCCB"
                    sym2 = f"3VJ · comp {f['compCode']}"
                band_mid = (band_top + band_bot) / 2
                if band_h >= 34:
                    out.append(_txt(px + pw / 2, band_mid - 2, sym, 9.4, "800", "middle", fill=INK))
                    out.append(_txt(px + pw / 2, band_mid + 10, sym2, 8.2, "normal", "middle", fill=MUTED))
                else:
                    out.append(_txt(px + pw / 2, band_mid + 3, sym.replace(" · ", " "), 8.2, "800", "middle", fill=INK))
                if f.get("spare"):
                    out.append(_txt(px + pw - 13, band_top + 14, "S", 8, "800", "end", fill=GREY))
            y_top_mm -= band_mm

        # base channel
        out.append(f'<rect x="{px + 4:.1f}" y="{oy - 75 * scale:.1f}" width="{pw - 8:.1f}" height="{75 * scale:.1f}" fill="#4a5a68" opacity="0.85"/>')
        # shipping joint marker
        if is_joint:
            out.append(_txt(px + 2, oy - bh - 48, "SHIP SPLIT", 8.5, "800", fill=RED))
        px_cursor += pw_mm

    # depth notes (top right, clear of the drawing)
    out.append(_txt(W - 44, 100, "Panels 1–3: depth 1360 mm (L4.5, 8PU, ACB draw-out)", 10.2, "600", "end", fill=INK))
    out.append(_txt(W - 44, 114, "Panels 4–9: depth 1120 mm (T3.5 / F4.6)", 10.2, "600", "end", fill=INK))
    out.append(_txt(ox, 148, f"HEIGHT {Hmm} mm = base 75 + cable chamber 220 (75–295) + device zone 1760 (295–2055, 22M × 80) + bus chamber 320 (2055–2375)", 10.2, "600", fill=INK))

    # overall dimension (above the shipping-section brackets)
    dim_y = oy - bh - 112
    out.append(_dim_h(ox, ox + bw, dim_y, f"OVERALL LENGTH {total_w} mm (+50 mm doors and side covers)", above=True, size=10.5))
    dz_y1, dz_y2 = oy - 2055 * scale, oy - 295 * scale
    out.append(_dim_v(ox - 34, dz_y1, dz_y2, "", left=True))
    out.append(f'<text x="{ox - 48}" y="{(dz_y1 + dz_y2) / 2:.1f}" font-size="9.8" font-weight="600" text-anchor="middle" fill="{MUTED}" transform="rotate(-90 {ox - 48} {(dz_y1 + dz_y2) / 2:.1f})">DEVICE ZONE 1760 mm (22M × 80 mm)</text>')
    out.append(_dim_v(ox - 34, oy - 75 * scale, oy, "BASE 75", left=True, size=9.2))

    # title block
    out.append(_title_block(1140, 900, 500, 140, project, "GENERAL ARRANGEMENT — FRONT VIEW", "GA REQ5" if demo else "GA (provisional)"))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="GA front view" font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif"><defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#b9c6d0" stroke-width="1"/></pattern></defs>{"".join(out)}</svg>'


# ---------------------------------------------------------------------------
# Door device layout lives in door.py (shared by the door SVG and the 3D emulator).
def door_layouts(project, view):
    from .door import door_layouts as _impl
    return _impl(project, view)


def door_svg(project, view, panel_id=None):
    from .door import door_svg as _impl
    return _impl(project, view, panel_id)


# ---------------------------------------------------------------------------
# Busbar / 3D helper data
# ---------------------------------------------------------------------------
def scene_data(project, view):
    """Geometry data for the three.js emulator: panels, feeders, devices and busbars in mm."""
    layout = door_layouts(project, view)
    m = project["model"]
    checks = view["checks"]
    c = m["construction"]
    panels = []
    x = 0.0
    for p in layout["panels"]:
        mp = next(pp for pp in m["panels"] if pp["id"] == p["id"])
        panels.append(dict(p, xMm=x, zoneMm=c["zonesMm"], section=mp["shippingSection"], availableModules=22))
        x += p["widthMm"]
    return {
        "panels": panels, "lengthMm": c["lengthMm"], "heightMm": c["heightMm"],
        "zonesMm": c["zonesMm"], "moduleMm": c["moduleMm"],
        "busbars": m["busbars"], "limits": {"operatingHeightMaxMm": layout["operatingHeightMaxMm"]},
        "shippingSections": m["shippingSections"],
        "gate": {"typeTestRequired": True, "note": ("PCC#2 is 4000 A. Spec 3.3.6 requires boards of 2500 A and above to be fully type tested; the emulator cannot certify a design."
                                                     if is_demo(project) else "The emulator is a simulator, not a type-test certificate. Boards of 2500 A and above require full type testing (spec 3.3.6); the emulator cannot certify a design.")},
    }
