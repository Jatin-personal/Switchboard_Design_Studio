"""Unified drawing sheet book — one entry point for every sheet of the issued drawing set.

The ST031 drawing set is issued as one 19-sheet package:

  GA     3 sheets (index + 2 front-view / PFP sheets)         pages  1–3
  DL     7 sheets (index + 2 legends + 4 door sheets)         pages  4–10
  NP     1 sheet  (nameplate details)                          page  11
  NPL    1 sheet  (nameplate list)                             page  12
  SLD    7 sheets (index + legend + 5 feeder sheets)          pages 13–19

`sheet_meta()` is the single source of truth for the sheet list (payload
`drawings`), `svg()` renders any sheet by series + number, and `pdf()` merges
the complete set into one PDF at true A3 / A4 paper sizes.

Projects that are not built from the Item 110 data set fall back to the
generic three-sheet SLD + GA + door layout renderer.
"""
from __future__ import annotations

from . import golden_common as G

SERIES_KEYS = ("ga", "dl", "np", "nplist", "sld")
SERIES_LABEL = {"ga": "GA", "dl": "DL", "np": "NP", "nplist": "NP LIST", "sld": "SLD"}
SERIES_NAME = {"ga": "General arrangement", "dl": "Door layouts", "np": "Nameplate details",
               "nplist": "Nameplate list", "sld": "Single line diagram"}
PAPER = {"ga": "A3", "dl": "A3", "sld": "A3", "np": "A4", "nplist": "A4"}


def is_golden(project):
    return G.is_golden(project)


def _modules():
    from . import golden_dl, golden_ga, golden_np, golden_sld
    return {"ga": golden_ga, "dl": golden_dl, "np": golden_np, "nplist": golden_np, "sld": golden_sld}


def _series_sheets(project, key):
    from . import golden_np
    mods = _modules()
    if key == "nplist":
        return golden_np.sheets_list(project)
    return mods[key].sheets(project)


def _area_drawing_no(conf, key, n):
    area = conf["series"][key].get("area", "")
    prefix = conf["series"][key].get("prefix", "(4)")
    return f"{prefix}-{conf.get('set', 'ST031')}-{area}"


def meta(project):
    """Flat list of every drawing sheet (golden set) or the generic SLD meta."""
    if not is_golden(project):
        from . import drawings as DR
        return DR.sld_meta(project)
    conf = G.standard()
    out = []
    page = 1
    for key in SERIES_KEYS:
        shs = _series_sheets(project, key)
        for sh in shs:
            out.append({
                "id": f"{key}-{sh['n']}",
                "series": key,
                "seriesLabel": SERIES_LABEL[key],
                "seriesName": SERIES_NAME[key],
                "n": sh["n"],
                "total": len(shs),
                "label": f"SH {sh['n']}",
                "title": sh.get("title", ""),
                "kind": sh.get("kind", ""),
                "paper": PAPER[key],
                "area": conf["series"][key].get("area", ""),
                "drawingNo": _area_drawing_no(conf, key, sh["n"]),
                "pdfPage": page,
            })
            page += 1
    return out


def groups(project):
    """Sheet metadata grouped by series (for the drawing toolbar / tabs)."""
    if not is_golden(project):
        return [{"series": "sld", "seriesLabel": "SLD", "seriesName": "Single line diagram", "sheets": meta(project)}]
    out = []
    for key in SERIES_KEYS:
        shs = [s for s in meta(project) if s["series"] == key]
        if shs:
            out.append({"series": key, "seriesLabel": SERIES_LABEL[key], "seriesName": SERIES_NAME[key],
                        "area": shs[0]["area"], "paper": PAPER[key], "sheets": shs})
    return out


def door_sheet(project, panel_id):
    """Door-layout sheet number that carries the panel's door type (golden)."""
    p = G.panel_map(project).get(panel_id)
    if not p:
        raise KeyError(f"Unknown panel '{panel_id}'")
    dtype = str(p.get("doorType") or "").replace(" ", "").upper()
    codes = [c.strip().upper() for c in dtype.split("/") if c.strip()]
    conf = G.series_conf("dl")
    for i, sd in enumerate(conf.get("sheets", [])):
        if sd.get("kind") == "doors" and any(c in sd.get("doors", []) for c in codes):
            return i + 1
    return 4


def render_svg(project, kind, key):
    """Render any sheet by series key + sheet number / alias."""
    from . import drawings as DR
    from . import view as V
    if not is_golden(project):
        view = V.build_view(project)
        k = str(kind or "").lower()
        if k == "sld":
            return DR.sld_svg(project, view, max(1, min(3, int(key or 1))))
        if k in ("ga", "ga-2", "front"):
            return DR.ga_svg(project, view)
        if k in ("door", "dl"):
            return DR.door_svg(project, view, str(key or "1F"))
        raise KeyError(f"Unknown drawing '{kind}'")
    k = str(kind or "").lower()
    if k == "ga":
        key = 2 if str(key) in ("front", "", "None", "ga") else int(key)
    elif k == "door":
        key = door_sheet(project, str(key))
        k = "dl"
    elif k == "dl":
        key = int(key)
    elif k in ("np", "nplist"):
        key = 1
    elif k == "sld":
        key = int(key or 1)
    else:
        raise KeyError(f"Unknown drawing '{kind}'")
    mods = _modules()
    if k == "nplist":
        return mods[k].render_list(project, None, 1)
    return mods[k].render(project, None, key)


def _pdf_rect(sheet):
    import fitz
    if sheet.get("paper") == "A4":
        return fitz.Rect(0, 0, 595.276, 841.890)      # A4 portrait, pt
    return fitz.Rect(0, 0, 1190.551, 841.890)         # A3 landscape, pt


def pdf_bytes(project):
    """Merge every golden sheet into one PDF (true A3 / A4 page sizes, vector)."""
    import fitz
    sheets = meta(project)
    if not is_golden(project):
        raise KeyError("PDF drawing set is available for the ST031 data-set projects only")
    out = fitz.open()
    for s in sheets:
        svg = render_svg(project, "nplist" if s["series"] == "nplist" else s["series"], s["n"])
        src = fitz.open("pdf", fitz.open(stream=svg.encode("utf-8"), filetype="svg").convert_to_pdf())
        rect = _pdf_rect(s)
        page = out.new_page(width=rect.width, height=rect.height)
        page.show_pdf_page(rect, src, 0)
        src.close()
    m = project.get("meta", {})
    signed = project.get("signoff", {}).get("status") == "signed"
    issued = bool(m.get("issued")) and signed
    out.set_metadata({
        "title": f"{G.standard().get('set', 'ST031')} drawing set - {m.get('shortName') or m.get('name', '')}",
        "author": "Switchboard Design Studio",
        "subject": "GENERAL ARRANGEMENT / DOOR LAYOUT / NAMEPLATE / SINGLE LINE DIAGRAM",
        "keywords": "ISSUED FOR CLIENT" if issued else "DRAFT - FOR APPROVAL",
        "creator": "Switchboard Design Studio",
        "producer": "Switchboard Design Studio",
    })
    data = out.tobytes(garbage=4, deflate=True)
    out.close()
    return data