"""Shared data helpers for the ST031 drawing model."""
from __future__ import annotations

import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from .drafting import T, L, R, a3_sheet

SEED_DIR = Path(__file__).resolve().parent.parent / "seed_data"
STANDARD_FILE = SEED_DIR / "drawing_standard.json"


@lru_cache(maxsize=1)
def standard():
    return json.loads(STANDARD_FILE.read_text(encoding="utf-8"))


def series_conf(key):
    return standard()["series"][key]


def sheet_meta_vals(project, conf):
    """Title-block item / work for standard sheets.

    The Item 110 data set reproduces the sample title block verbatim. Other
    projects show their own model item (or a dash) and the board type from the
    model so a generated sheet never claims the sample's item number.
    """
    if is_pcc2(project):
        return conf.get("item", ""), conf.get("work", "")
    meta = project.get("meta", {})
    item = str(meta.get("item") or "—")
    if item in ("", "—"):
        item = str(meta.get("instructionItem") or "—")
    ctype = ((project.get("model") or {}).get("construction") or {}).get("type") or ""
    work = ctype if ctype and "provisional" not in ctype.lower() else "—"
    return item, work


def today_ddmmyy():
    return datetime.now().strftime("%d.%m.%y")


def is_pcc2(project):
    """True for the Item 110 data-set project whose sheets match the golden sample page-for-page."""
    meta = project.get("meta", {})
    return meta.get("id") == "pcc2" or meta.get("template") == "pcc2"


def is_golden(project):
    """True when the project model is drawn with the ST031 standard drawing engine.

    The engine applies to every project that has a panel / feeder model: the
    Item 110 data set reproduces the golden sample page-for-page, and any other
    project (including newly uploaded requirements) is laid out with the same
    sheet set, furniture, symbol library and internal component rules,
    computing its own pages, widths and schedules from its model.
    """
    m = (project or {}).get("model") or {}
    return bool(m.get("panels"))


def _rev_digit(project):
    rev = str(project.get("meta", {}).get("revision", "R0"))
    m = re.search(r"(\d+)", rev)
    return str(int(m.group(1))) if m else "0"


def meta_ctx(project, series_key, sheet_no=1, total=1, conf=None):
    meta = project["meta"]
    conf = conf or series_conf(series_key)
    signed = project.get("signoff", {}).get("status") == "signed"
    issued = bool(meta.get("issued")) and signed
    remark = "ISSUED FOR CLIENT" if issued else "DRAFT — FOR APPROVAL"
    contributor = (project.get("signoff") or {}).get("by") or ""
    return {
        "prefix": conf.get("prefix", "(3)"),
        "set": standard().get("set", "ST031"),
        "area": conf.get("area", ""),
        "rev": _rev_digit(project),
        "issue": _rev_digit(project),
        "sheet": str(sheet_no),
        "total": str(total),
        "client": meta.get("client", ""),
        "project": meta.get("project") or meta.get("name", ""),
        "consultant": meta.get("consultant") or "—",
        "po": meta.get("po", ""),
        "releaseDate": meta.get("releaseDate") or standard().get("releaseDate", ""),
        "so": "",
        "item": conf.get("item", ""),
        "qty": meta.get("qty", "1X"),
        "descr": "",
        "work": conf.get("work", ""),
        "details": conf.get("details", ""),
        "remark": remark,
        "date": today_ddmmyy(),
        "prep": "SDS",
        "ckd": (project.get("signoff") or {}).get("by") or "—",
        "name": contributor if signed else "",
    }


# ---------------------------------------------------------------------------
# Feeders
# ---------------------------------------------------------------------------
def all_feeders(project):
    return project.get("model", {}).get("feeders", []) or []


def is_empty(f):
    return (f.get("type") or "").upper() == "EMPTY"


def live_feeders(project):
    """Feeders that appear in the SLD and nameplate list (empty compartments excluded)."""
    return [f for f in all_feeders(project) if not is_empty(f)]


def feeder_by_tag(project, tag):
    tag_u = str(tag).strip().upper()
    for f in all_feeders(project):
        if str(f.get("tag", "")).upper() == tag_u:
            return f
    return None


def panel_map(project):
    return {p["id"]: p for p in project.get("model", {}).get("panels", [])}


def panel_feeders(project, panel_id):
    return [f for f in all_feeders(project) if f.get("panelId") == panel_id]


def short_cable(f):
    """'6R × 3C × 300 mm² Al' -> '6R x 3C x 300' (nameplate list / SLD table form)."""
    raw = (f or {}).get("cable")
    if not raw:
        return ""
    m = re.search(r"(\d+)\s*R\s*[×xX*]\s*(\d+)\s*C\s*[×xX*]\s*(\d+)", raw)
    if m:
        return f"{m.group(1)}R x {m.group(2)}C x {m.group(3)}"
    return str(raw)


def short_ratio(f):
    """'415/240 V AC' -> '415/240V'."""
    r = str((f or {}).get("ratio") or "").replace(" AC", "").replace(" ", "")
    return r


def rating_text(f):
    """Rating for the nameplate list / SLD table: 4000A, 1600A, 2KVA, ..."""
    if (f or {}).get("type") == "CT":
        kva = f.get("ratingKva")
        return f"{_fmt_num(kva)}KVA" if kva is not None else "TBC"
    r = (f or {}).get("ratingA")
    return f"{_fmt_num(r)}A" if r is not None else "TBC"


def _fmt_num(v):
    if v is None:
        return "TBC"
    try:
        fv = float(v)
        return str(int(fv)) if fv.is_integer() else str(fv)
    except (TypeError, ValueError):
        return str(v)


def ct_primary(f):
    m = re.search(r"([\d.]+)\s*/\s*([\d.]+)", str((f or {}).get("ct") or ""))
    return (m.group(1), m.group(2)) if m else (None, None)


def ct_label(f):
    a, b = ct_primary(f)
    if not a:
        return "T1–T3", "CT TBC"
    return "T1–T3", f"3:{_fmt_num(a)}/{_fmt_num(b)}A"


def ct_class(f):
    cls = str((f or {}).get("ctClass") or "Cl 1.0, 10 VA")
    if "5P10" in cls:
        return "Cl-5P10"
    return "Cl-1,"


def ct_va(f):
    m = re.search(r"(\d+)\s*VA", str((f or {}).get("ctClass") or "10 VA"))
    return f"{m.group(1)} VA" if m else "10 VA"


def comp(f):
    return str((f or {}).get("compCode") or "TBC")


def location_tag(f):
    """Location tag shown on the GA front view / plan (e.g. 6F1, 7F3, 8F3, 9F4).

    Control-transformer feeders are keyed by their CT tag (1T30 / T30) but sit in a
    numbered compartment, carried in ``id`` by the golden data set.
    """
    f = f or {}
    return str(f.get("id") or f.get("tag") or "")


def _rating_a(f):
    r = (f or {}).get("ratingA")
    return f"{_fmt_num(r)}A" if r is not None else "TBC"


def feeder_type_label(f):
    """GA feeder-table rating text, e.g. '1600A ACB O/G', '2kVA(415/240)V Control Trafo' (TBC when unknown)."""
    t = (f or {}).get("type")
    if t == "ACB":
        return f"{_rating_a(f)} ACB {'I/C' if f.get('isIncomer') else 'O/G'}"
    if t == "MCCB":
        return f"{_rating_a(f)} MCCB O/G"
    if t == "MPCB":
        return f"{_rating_a(f)} MPCB"
    if t == "CT":
        return f"{_fmt_num(f.get('ratingKva'))}kVA({short_ratio(f)})V Control Trafo"
    if is_empty(f):
        return "EMPTY-1"
    return f"{_rating_a(f)} {(t or 'FEEDER').upper()}"


def module_size(f):
    if (f or {}).get("type") == "ACB":
        return "CB/DO"
    mods = f.get("modules")
    return f"{mods}M/ND" if mods is not None else "TBC"


def feeder_short_desc(f):
    """Short description used on door sheets / relay notes."""
    t = (f or {}).get("type")
    if t == "ACB":
        return f"{_fmt_num(f.get('ratingA'))}A ACB"
    if t == "MCCB":
        return f"{_fmt_num(f.get('ratingA'))}A MCCB"
    if t == "CT":
        return f"{_fmt_num(f.get('ratingKva'))}kVA {f.get('ratio', '').replace(' AC', '')}"
    return t or "feeder"


# ---------------------------------------------------------------------------
# Index / summary-of-amendments sheet shared by GA, DL and SLD series
# ---------------------------------------------------------------------------
INDEX_LETTERS_GA = list("ABCDEFGHJKLMNPQRST")
INDEX_LETTERS_DL = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def index_body(letters, note=None, note_lines=()):
    x0, x1 = 104, 1072
    top = 438
    hh = 27
    rh = 21.5
    cols = [x0, 178, 742, 840, 942, x1]
    bottom = top + hh + rh * len(letters)
    s = [R(x0, top, x1 - x0, hh + rh * len(letters), 1.1)]
    for cx in cols[1:-1]:
        s.append(L(cx, top, cx, bottom, 0.8))
    s.append(L(x0, top + hh, x1, top + hh, 1.0))
    heads = ["INDEX", "SUMMARY OF AMENDMENTS", "DATE", "DRAWN", "CHECKED"]
    for i, h in enumerate(heads):
        s.append(T((cols[i] + cols[i + 1]) / 2, top + 18, h, 11, "middle"))
    for j, letter in enumerate(letters):
        yy = top + hh + j * rh
        s.append(L(x0, yy + rh, x1, yy + rh, 0.6))
        s.append(T((cols[0] + cols[1]) / 2, yy + 15, letter, 10.5, "middle"))
    if note:
        nx = 1100
        ny = 1000
        for i, line in enumerate(note_lines):
            s.append(T(nx, ny + i * 15, line, 10.5, "start"))
    return "".join(s)


def legend_item(sym_svg, x_sym, x_lbl, y, label, size=11.5, sub=None):
    out = sym_svg + T(x_lbl, y + 4, label, size)
    if sub:
        out += T(x_lbl, y + 18, sub, 9.5)
    return out
