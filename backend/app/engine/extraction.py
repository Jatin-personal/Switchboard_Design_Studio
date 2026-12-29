"""Requirement extraction: reads uploaded requirement text, PDF, XLSX and text
files, extracts parameters with provenance, and raises questions only for
missing or conflicting inputs.

Deterministic regex rules are the default so the prototype works without any
API key. If ANTHROPIC_API_KEY is set, `ai_extract` additionally asks Claude to
propose parameters; those are appended with status "ai" and must be verified.
"""
from __future__ import annotations

import io
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

import fitz  # PyMuPDF
import openpyxl

from . import calculations as C


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# File readers
# ---------------------------------------------------------------------------
def read_upload(name: str, data: bytes):
    """Return list of pages: {"page": int|None, "text": str}. Raises ValueError for unsupported types."""
    lower = name.lower()
    if lower.endswith(".pdf"):
        doc = fitz.open(stream=data, filetype="pdf")
        pages = []
        for i, page in enumerate(doc):
            pages.append({"page": i + 1, "text": page.get_text("text")})
        return pages
    if lower.endswith((".xlsx", ".xlsm")):
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        pages = []
        for si, ws in enumerate(wb.worksheets):
            lines = []
            for r_i, row in enumerate(ws.iter_rows(values_only=True)):
                # keep empty cells as empty slots so column positions survive into the
                # load-list parser (a dropped blank cell would shift every later column)
                cells = [f"{chr(64 + c_i) if c_i < 26 else 'A' + chr(64 + c_i - 26)}{r_i + 1}: {v}" if v is not None and str(v).strip() != "" else ""
                         for c_i, v in enumerate(row, start=1)]
                while cells and cells[-1] == "":
                    cells.pop()
                if any(cells):
                    lines.append(" | ".join(cells))
            pages.append({"page": si + 1, "sheet": ws.title, "text": "\n".join(lines)})
        return pages
    if lower.endswith((".txt", ".md", ".csv", ".json", ".log")):
        text = data.decode("utf-8", errors="replace")
        chunks = text.split("\f") if "\f" in text else [text]
        return [{"page": i + 1, "text": c} for i, c in enumerate(chunks)]
    raise ValueError(f"Unsupported file type: {name}. Upload PDF, XLSX, TXT, MD, CSV or JSON.")


# ---------------------------------------------------------------------------
# Deterministic extraction rules
# ---------------------------------------------------------------------------
RULES = [
    {"key": "ratedVoltage", "category": "System", "label": "Rated operational voltage", "unit": "V AC", "type": "int", "required": True,
     "patterns": [r"rated\s+operational\s+voltage\s*[:\-]?\s*(\d{3,4})", r"rated\s+voltage\s*[:\-]?\s*(\d{3,4})\s*V",
                  r"system\s+voltage\s*[:\-]?\s*(\d{3,4})",
                  r"(?:supply|provide|providing|install)\s+(?:a\s+|an\s+)?(\d{3,4})\s*V\b"]},
    {"key": "frequencyHz", "category": "System", "label": "Rated frequency", "unit": "Hz", "type": "int", "required": True,
     "patterns": [r"(\d{2})\s*Hz"]},
    {"key": "phases", "category": "System", "label": "Phases / wires", "unit": "", "type": "text", "required": False,
     "patterns": [r"(\d\s*[- ]?ph(?:ase)?[^\n]{0,12}?\d\s*[- ]?w(?:ire)?)"]},
    {"key": "neutral", "category": "System", "label": "Neutral / earthing", "unit": "", "type": "text", "required": False,
     "patterns": [r"neutral[^\n]{0,25}?(solidly\s+earthed)"]},
    {"key": "faultLevelKA", "category": "System", "label": "System fault level", "unit": "kA", "type": "float", "required": True,
     "patterns": [r"fault\s*level[^\n]{0,25}?(\d{2}(?:\.\d+)?)\s*kA", r"(\d{2}(?:\.\d+)?)\s*kA\s*(?:for|/)\s*1\s*(?:s|sec)\b"]},
    {"key": "faultDurationS", "category": "System", "label": "Fault withstand duration", "unit": "s", "type": "float", "required": False,
     "patterns": [r"\d{2}(?:\.\d+)?\s*kA\s*(?:for|/)\s*(\d+(?:\.\d+)?)\s*(?:s|sec)\b"]},
    {"key": "transformerKva", "category": "System", "label": "Incoming transformer rating", "unit": "kVA", "type": "int", "required": True,
     "patterns": [r"(\d{3,5})\s*kVA"]},
    {"key": "transformerImpedance", "category": "System", "label": "Transformer impedance (Z_T)", "unit": "%", "type": "float", "required": True,
     "patterns": [r"(?:impedance|Z[_ ]?T|%Z)[^\n]{0,30}?(\d+(?:\.\d+)?)\s*%"]},
    {"key": "ambient", "category": "System", "label": "Maximum design ambient temperature", "unit": "°C", "type": "int", "required": True,
     "patterns": [r"ambient(?:\s+air)?(?:\s+temperature)?[^\n\d]{0,25}?(\d{2})\s*(?:°|deg\.?)?\s*C\b", r"design\s+ambient[^\n\d]{0,25}?(\d{2})\s*(?:°|deg\.?)?\s*C\b"]},
    {"key": "altitude", "category": "System", "label": "Altitude", "unit": "m", "type": "int", "required": False,
     "patterns": [r"altitude[^\n\d]{0,25}?(\d{3,4})\s*m"]},
    {"key": "humidity", "category": "System", "label": "Relative humidity", "unit": "%", "type": "int", "required": False,
     "patterns": [r"humidity[^\n\d]{0,15}?(\d{2})\s*%"]},
    {"key": "ipRating", "category": "Construction", "label": "Degree of protection", "unit": "", "type": "text", "required": False, "combine": True,
     "patterns": [r"(IP\s?\d{2})"]},
    {"key": "internalArc", "category": "Construction", "label": "Internal arc containment", "unit": "", "type": "text", "required": False,
     "patterns": [r"(\d{2})\s*kA[^\n]{0,25}?(\d{2,3})\s*m\s?s"]},
    {"key": "formOfSeparation", "category": "Construction", "label": "Form of separation", "unit": "", "type": "text", "required": False, "combine": False,
     "patterns": [r"form[\s\-]*(\d\s?[abAB])\b"]},
    {"key": "boardType", "category": "Construction", "label": "Switchboard type", "unit": "", "type": "text", "required": False,
     "patterns": [r"(SIEPAN[^\n,.;]{0,40})", r"type\s+of\s+switchboard\s*[:\-]\s*([^\n]{3,60})"]},
    {"key": "auxVoltage", "category": "Auxiliary supply", "label": "Auxiliary supply voltage", "unit": "V AC", "type": "int", "required": False,
     "patterns": [r"auxiliary[^\n]{0,45}?(\d{3})\s*V\s*AC", r"aux\.?\s*power\s*supply[^\n]{0,45}?(\d{3})\s*V\s*AC"]},
    {"key": "mainBusbar", "category": "Busbars", "label": "Main busbar", "unit": "", "type": "text", "required": False,
     "patterns": [r"(?<!earth )(?<!aux )(?:busbar|bus\s*bar)[^\n]{0,40}?(\d\s*[x×]\s*\d\s*[x×]\s*\d{2,3}\s*[x×]\s*\d{1,2})",
                  r"(?<!earth )(?<!aux )(?:busbar|bus\s*bar)[^\n]{0,40}?((?:(?:ALUMINIUM|ALUMINUM|COPPER|AL|CU)\s+)?\d{1,2}\s*[x×]\s*\d{1,3}\s*[x×]\s*\d{1,2})(?!\d)"]},
    {"key": "earthBusbar", "category": "Busbars", "label": "Earth busbar", "unit": "", "type": "text", "required": False,
     "patterns": [r"earth\s*(?:busbar|bus\s*bar)[^\n]{0,40}?((?:(?:ALUMINIUM|ALUMINUM|COPPER|AL|CU)\s+)?\d{1,2}\s*[x×]\s*\d{1,3}\s*[x×]\s*\d{1,2})(?!\d)"]},
    {"key": "incomerRatingA", "category": "Feeders", "label": "Incomer breaker rating", "unit": "A", "type": "int", "required": False,
     "patterns": [r"incomer[^\n]{0,45}?(\d{3,4})\s*A\b"]},
]


def _normalise(rule, m):
    g = m.groups()
    if rule["key"] == "internalArc":
        return f"{int(g[0])} kA / {int(g[1])} ms"
    if rule["key"] == "frequencyHz":
        return int(g[0])
    if rule["key"] == "ratedVoltage" or rule["key"] == "transformerKva" or rule["key"] == "ambient" or rule["key"] == "altitude" \
            or rule["key"] == "humidity" or rule["key"] == "auxVoltage" or rule["key"] == "incomerRatingA":
        return int(g[0])
    if rule["key"] == "faultLevelKA" or rule["key"] == "faultDurationS" or rule["key"] == "transformerImpedance":
        v = float(g[0])
        return int(v) if v.is_integer() else round(v, 2)
    if rule["key"] == "ipRating":
        return g[0].replace(" ", "").upper()
    if rule["key"] == "formOfSeparation":
        return "Form " + g[0].replace(" ", "").upper()
    if rule["key"] == "phases":
        return re.sub(r"\s+", " ", g[0]).lower().replace("phase", "ph").replace("wire", "W")
    if rule["key"] == "neutral":
        return "Solidly earthed"
    if rule["key"] == "boardType":
        return g[0].strip()
    return g[0].strip()


def _scan(name, pages, rules):
    """Scan pages for all rules. Returns {key: {value: {"value":..., "source": {...}}}}."""
    found = {}
    for rule in rules:
        key = rule["key"]
        hits = found.setdefault(key, {})
        for pg in pages:
            for raw_line in pg["text"].split("\n"):
                line = raw_line.strip()
                if not line:
                    continue
                for pat in rule["patterns"]:
                    m = re.search(pat, line, flags=re.IGNORECASE)
                    if not m:
                        continue
                    value = _normalise(rule, m)
                    vk = str(value)
                    if vk not in hits:
                        hits[vk] = {"value": value, "source": {"file": name, "page": pg["page"], "clause": "",
                                                                "quote": line[:240]}}
                    break
    return found


# ---------------------------------------------------------------------------
# Load list parsing (for XLSX uploads)
# ---------------------------------------------------------------------------
def parse_load_list(name, pages):
    """Very small heuristic parser for a load-list style sheet. Returns feeders or []."""
    for pg in pages:
        lines = pg["text"].split("\n")
        if len(lines) < 3:
            continue
        # header detection on first two lines
        header = " ".join(lines[:2]).lower()
        if "kva" not in header or ("breaker" not in header and "ampere" not in header):
            continue
        rows = []
        for line in lines[2:]:
            cells = []
            for part in line.split(" | "):
                if ": " in part:
                    cells.append(part.split(": ", 1)[1].strip())
                else:
                    cells.append(part.strip())
            rows.append(cells)
        # drop repeated headers / notes
        feeders = []
        for cells in rows:
            if len(cells) < 8:
                continue
            if not re.match(r"^\d+$", cells[0] or ""):
                continue
            desc = cells[1] if len(cells) > 1 else ""
            if not desc:
                continue
            kva_raw = cells[2] if len(cells) > 2 else ""
            amps_raw = cells[3] if len(cells) > 3 else ""
            rating_raw = cells[5] if len(cells) > 5 else ""
            ftype = (cells[6] if len(cells) > 6 else "").upper()
            ct = cells[7] if len(cells) > 7 else ""
            qty_raw = cells[8] if len(cells) > 8 else "1"
            cable_raw = cells[9] if len(cells) > 9 else ""
            m = re.search(r"(\d[\d,\.]*)", str(rating_raw))
            rating = int(float(m.group(1).replace(",", ""))) if m else None
            is_incomer = "incomer" in desc.lower()
            km = re.search(r"(\d+(?:\.\d+)?)", str(kva_raw))
            am = re.search(r"(\d+(?:\.\d+)?)", str(amps_raw))
            qm = re.search(r"(\d+)", str(qty_raw))
            qty = int(qm.group(1)) if qm else 1
            if "kVA" in str(kva_raw).upper() and is_incomer:
                kva = None  # transformer rating handled as system parameter
            else:
                kva = round(float(km.group(1)), 2) if km else None
            amps = round(float(am.group(1)), 1) if am else None
            spare = "spare" in desc.lower() and not is_incomer
            cable = _clean_cable(str(cable_raw))
            breaker = "MCCB" if "MCCB" in ftype else ("ACB" if "ACB" in ftype else "")
            for _ in range(max(1, min(qty, 6)) if spare else 1):
                feeders.append({"description": desc.strip(), "loadKva": kva, "loadA": amps, "ratingA": rating,
                                "breaker": breaker, "ct": ct.replace(" ", "") or None, "cable": cable,
                                "spare": spare, "isIncomer": is_incomer})
        if feeders:
            return feeders
    return []


def _clean_cable(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\(A\)\s*XLPE\s*FRLSH\s*cable", "", s, flags=re.I).strip()
    s = re.sub(r"SQMM", "mm²", s, flags=re.I)
    s = re.sub(r"\s*/\s*PH", " per phase", s, flags=re.I)
    return s.strip(" /")


# ---------------------------------------------------------------------------
# Optional Claude-assisted extraction
# ---------------------------------------------------------------------------
def ai_extract(texts, requirement, api_key=None, model=None):
    """Ask Claude for a JSON list of parameters. Returns [] on any failure.

    Not used unless ANTHROPIC_API_KEY is set. Results are marked status 'ai'
    and are never treated as confirmed facts.
    """
    api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return []
    model = model or os.environ.get("ANTHROPIC_MODEL") or "claude-sonnet-4-5"
    prompt = (
        "You are extracting switchboard requirement parameters from documents. "
        "Return ONLY a JSON array of objects with keys: key, label, value, unit, quote, file, page. "
        "Do not invent values. Only include values explicitly present in the text.\n\n"
        "Requirement:\n" + requirement[:4000] + "\n\nDocuments:\n" + texts[:60000]
    )
    body = json.dumps({"model": model, "max_tokens": 2000, "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, method="POST", headers={
        "content-type": "application/json", "x-api-key": api_key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode())
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        m = re.search(r"\[[\s\S]*\]", text)
        if not m:
            return []
        items = json.loads(m.group(0))
        out = []
        for it in items:
            if isinstance(it, dict) and it.get("value") not in (None, ""):
                out.append(it)
        return out
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Orchestration: documents -> parameters, conflicts, questions
# ---------------------------------------------------------------------------
QUESTION_TEMPLATES = {
    "transformerImpedance": lambda kva, fault: {
        "type": "number", "unit": "%", "question": "What is the transformer impedance (Z_T)?",
        "why": (f"The fault level at the board depends on Z_T. With {kva} kVA at 415 V (I_FLC = {C.transformer_flc(kva):,.0f} A, c = 1.05) "
                f"the impedance must be at least {C.min_impedance_pct(kva, 415.0, fault):.2f} % to keep the fault level ≤ {fault:g} kA. "
                f"At 6.25 % the estimated fault level is {C.fault_level_ka(kva, 415.0, 6.25):.1f} kA."),
        "options": [{"value": 6.25, "label": "6.25 % (typical)"}, {"value": round(C.min_impedance_pct(kva, 415.0, fault), 2), "label": "Threshold"},
                    {"value": 8.0, "label": "8.0 % (design assumption)"}],
        "recommended": 8.0, "min": 0.5, "max": 20, "step": 0.05, "blocking": True,
    },
    "auxBusbar": lambda *_: {
        "type": "choice", "unit": "", "question": "Auxiliary busbar: 25 × 3 mm Cu minimum or 5 × 5 mm Cu?",
        "why": "Customer specifications commonly require at least 25 × 3 mm copper auxiliary busbar; the manufacturer's standard is 5 × 5 mm. Retaining 5 × 5 mm is a deviation.",
        "options": [{"value": "25x3", "label": "25 × 3 mm Cu minimum", "hint": "Meets typical specification"},
                    {"value": "5x5", "label": "5 × 5 mm Cu", "hint": "Manufacturer standard — deviation"}],
        "recommended": "25x3", "blocking": True,
    },
    "shippingSections": lambda *_: {
        "type": "choice", "unit": "", "question": "Are 2.4 to 3.0 m shipping sections mandatory for this board?",
        "why": "If the customer specification requires transport sections of 2.4–3.0 m, the panel split must satisfy it; otherwise note it as a deviation.",
        "options": [{"value": "mandatory", "label": "Mandatory — raise deviation if any section is outside 2.4–3.0 m"},
                    {"value": "not_mandatory", "label": "Not mandatory — record deviation"}],
        "recommended": "mandatory", "blocking": False,
    },
}


def extract_from_uploads(files, requirement, use_ai=True):
    """files: list of {"name": str, "data": bytes}. Returns extraction dict."""
    docs, pages_by_doc = [], []
    for i, f in enumerate(files):
        pages = read_upload(f["name"], f["data"])
        text = "\n".join(p["text"] for p in pages)
        kind = ("PDF" if f["name"].lower().endswith(".pdf") else "XLSX" if f["name"].lower().endswith((".xlsx", ".xlsm"))
                else "Text")
        docs.append({"id": f"U{i + 1:02d}", "name": f["name"], "kind": kind, "pages": len(pages), "rev": "—", "date": "—",
                     "role": "upload", "status": "parsed", "note": f"{len(text):,} characters extracted; {sum(len(p['text'].split()) for p in pages):,} words."})
        pages_by_doc.append((f["name"], pages))

    # requirement text as an extra source
    if requirement.strip():
        pages_by_doc.insert(0, ("Requirement (typed)", [{"page": 1, "text": requirement}]))
        docs.insert(0, {"id": "U00", "name": "Requirement (typed)", "kind": "Text", "pages": 1, "rev": "—", "date": "—",
                        "role": "requirement", "status": "parsed", "note": f"{len(requirement):,} characters."})

    all_found = {}
    for name, pages in pages_by_doc:
        scan = _scan(name, pages, RULES)
        for key, hits in scan.items():
            bucket = all_found.setdefault(key, {})
            for vk, hit in hits.items():
                bucket.setdefault(vk, hit)

    # IP combines values; fold into one joined value
    if "ipRating" in all_found and len(all_found["ipRating"]) > 1:
        vals = list(all_found["ipRating"].values())
        joined = " / ".join(v["value"] for v in vals[:3])
        all_found["ipRating"] = {joined: {"value": joined, "source": vals[0]["source"]}}

    # load list parse
    feeders_parsed, loadlist_doc = [], None
    for name, pages in pages_by_doc:
        parsed = parse_load_list(name, pages)
        if parsed:
            feeders_parsed, loadlist_doc = parsed, name
            break

    parameters, conflicts, questions = [], [], []
    qn = 0

    def next_q():
        nonlocal qn
        qn += 1
        return f"Q-{qn:02d}"

    def add_param(key, category, label, unit, value, status, source, required=False, alternatives=None, note="", conflict_id=None, ptype="text"):
        pid = f"E{len(parameters) + 1:02d}"
        parameters.append({"id": pid, "key": key, "category": category, "label": label, "value": value, "unit": unit,
                           "source": source or {}, "status": status, "required": required, "conflictId": conflict_id,
                           "alternatives": alternatives or [], "note": note, "valueType": ptype})
        return pid

    for rule in RULES:
        key = rule["key"]
        hits = list(all_found.get(key, {}).values())
        if not hits:
            if rule["required"]:
                add_param(key, rule["category"], rule["label"], rule["unit"], "", "missing", {}, True, ptype=rule["type"],
                          note="Not found in the uploaded documents or requirement.")
                # question
                if key in QUESTION_TEMPLATES:
                    tmpl = QUESTION_TEMPLATES[key]
                    kva = _single(all_found, "transformerKva") or 1000
                    fault = _single(all_found, "faultLevelKA") or 50
                    q = tmpl(kva, fault)
                else:
                    q = {"type": "number" if rule["type"] in ("int", "float") else "text", "unit": rule["unit"],
                         "question": f"What is the {rule['label'].lower()}?", "why": f"{rule['label']} is a required input for the {rule['category'].lower()} design and was not found in the uploaded documents.",
                         "options": [], "recommended": None, "blocking": True}
                q.update({"id": next_q(), "key": key, "title": rule["label"], "sourceRefs": [], "status": "open", "answer": None, "conflictId": None})
                questions.append(q)
            continue
        if len(hits) == 1:
            h = hits[0]
            add_param(key, rule["category"], rule["label"], rule["unit"], h["value"], "found", h["source"], rule["required"], ptype=rule["type"])
            continue
        # multiple distinct values -> conflict + choice question
        vals = [h["value"] for h in hits]
        cid = f"CF-{len(conflicts) + 1:02d}"
        qid = next_q()
        unit = rule["unit"]
        if key == "ambient":
            rec = max(vals)
            title = "Design ambient temperature"
            qtext = " or ".join(f"{v} °C" for v in vals) + " design ambient?"
            why = "The uploaded documents disagree on the design ambient. Busbar temperature-rise limits and device derating depend on it; the stricter (higher) value is recommended."
        elif key == "auxVoltage":
            rec = 240 if 240 in vals else vals[0]
            title = "Auxiliary supply voltage"
            qtext = " or ".join(f"{v} V AC" for v in vals) + " auxiliary supply?"
            why = "The documents disagree on the auxiliary supply voltage. It fixes the control transformer secondary and all 230/240 V auxiliary components."
        else:
            rec = vals[0]
            title = rule["label"]
            qtext = f"{rule['label']}: which value governs — " + " or ".join(f"{v} {unit}".strip() for v in vals) + "?"
            why = "The uploaded documents give different values for this parameter. Confirm the governing value."
        add_param(key, rule["category"], rule["label"], unit, vals[0], "conflict", hits[0]["source"], rule["required"],
                  alternatives=[{"value": h["value"], "source": h["source"]} for h in hits[1:]], conflict_id=cid, ptype=rule["type"],
                  note="; ".join(f"{h['value']} ({h['source']['file']} p.{h['source'].get('page')})" for h in hits))
        conflicts.append({"id": cid, "parameterKey": key, "questionId": qid, "severity": "high" if rule["required"] else "medium",
                          "title": title, "summary": f"{rule['label']} differs across sources: " + "; ".join(f"{h['value']} {unit} ({h['source']['file']} p.{h['source'].get('page')})" for h in hits) + ".",
                          "sides": [{"label": f"{h['source']['file']} p.{h['source'].get('page')}", "value": f"{h['value']} {unit}".strip(), "source": h["source"]} for h in hits],
                          "impact": "Parameter conflict — resolve before confirming the design basis."})
        questions.append({"id": qid, "key": key, "title": title, "type": "choice", "unit": unit, "question": qtext, "why": why,
                          "options": [{"value": h["value"], "label": f"{h['value']} {unit}".strip(), "hint": f"{h['source']['file']} p.{h['source'].get('page')}"} for h in hits],
                          "recommended": rec, "blocking": rule["required"], "conflictId": cid,
                          "sourceRefs": [h["source"] for h in hits], "status": "open", "answer": None})

    # Product-family questions that are always worth asking on a new board
    for key in ("auxBusbar", "shippingSections"):
        qid = next_q()
        q = QUESTION_TEMPLATES[key]()
        q.update({"id": qid, "key": key, "title": "Auxiliary busbar" if key == "auxBusbar" else "Shipping sections",
                  "sourceRefs": [], "status": "open", "answer": None, "conflictId": None})
        questions.append(q)

    # Feeder list question when a load list parsed
    if feeders_parsed:
        qid = next_q()
        n_power = sum(1 for f in feeders_parsed if not f["isIncomer"])
        questions.append({"id": qid, "key": "governingFeederList", "title": "Governing feeder list", "type": "choice", "unit": "",
                          "question": f"The load list ({loadlist_doc}) lists {n_power} outgoing feeders. Should these feeders be used as the design basis?",
                          "why": "Feeder count drives panel allocation, BOM, nameplates and spares. Confirm the customer load list is the latest revision before it drives the design.",
                          "options": [{"value": "loadlist", "label": f"Use the load list ({n_power} outgoing feeders)"},
                                      {"value": "reconcile", "label": "Hold and reconcile before design"}],
                          "recommended": "loadlist", "blocking": True, "conflictId": None, "sourceRefs": [], "status": "open", "answer": None})

    # optional Claude pass (adds proposals with honest 'ai' status; never overrides found values)
    ai_used = False
    if use_ai:
        joined = "\n\n".join(f"=== {name} ===\n" + "\n".join(p["text"] for p in pages) for name, pages in pages_by_doc)
        known_keys = {p["key"] for p in parameters if p["status"] in ("found", "conflict")}
        for it in ai_extract(joined, requirement):
            ai_used = True
            key = str(it.get("key") or "ai_" + re.sub(r"\W+", "_", str(it.get("label", "value")).lower()))[:40]
            if key in known_keys:
                continue
            known_keys.add(key)
            add_param(key, "AI proposed", str(it.get("label", key)), str(it.get("unit", "")), it.get("value"), "ai",
                      {"file": it.get("file") or "Claude extraction", "page": it.get("page"), "clause": "", "quote": str(it.get("quote", ""))[:240]},
                      False, note="Proposed by Claude — verify the quoted source before use.")

    checklist = [{"id": f"K{i + 1:02d}", "label": p["label"], "parameterKey": p["key"],
                  "questionId": next((q["id"] for q in questions if q.get("key") == p["key"] and q["status"] == "open"), None),
                  "status": "found" if p["status"] == "found" else ("conflict" if p["status"] == "conflict" else "missing")}
                 for i, p in enumerate([p for p in parameters if p["category"] != "AI proposed"])]

    return {"documents": docs, "parameters": parameters, "conflicts": conflicts, "questions": questions, "checklist": checklist,
            "feedersParsed": feeders_parsed, "loadlistDoc": loadlist_doc, "aiUsed": ai_used}


def _single(found, key):
    hits = list(found.get(key, {}).values())
    if len(hits) == 1:
        return hits[0]["value"]
    if len(hits) > 1:
        try:
            return max(float(h["value"]) for h in hits)
        except Exception:
            return hits[0]["value"]
    return None


# ---------------------------------------------------------------------------
# Starter design model for a new project
# ---------------------------------------------------------------------------
def _standard_busbar(flc, incomer_a=None):
    """Next standard busbar rating at or above the transformer full-load current."""
    standards = [630, 800, 1000, 1250, 1600, 2000, 2500, 3200, 4000, 5000, 6300]
    if not flc:
        return incomer_a
    base = next((s for s in standards if s >= flc), int(flc))
    return max(base, incomer_a or 0)


def _bus_material(text):
    """'Aluminium 2 x 80 x 10' -> 'Aluminium'; unknown -> 'TBC'."""
    t = str(text or "").upper()
    if "ALUM" in t:
        return "Aluminium"
    if "COPPER" in t or re.search(r"\bCU\b", t):
        return "Copper"
    return "TBC"


def _bars_per_phase(text):
    """Leading count of 'Aluminium 2 x 80 x 10' or '2 x 2 x 160 x 10' -> bars per phase (default 2)."""
    nums = [int(x) for x in re.findall(r"\d+", str(text or ""))]
    if len(nums) >= 4:
        return nums[0] * nums[1]
    if len(nums) == 3:
        return nums[0] if nums[0] in (1, 2, 3) else 2
    return 2


def _first_num(text, pattern):
    """First captured integer of `pattern` in `text` (None when absent)."""
    m = re.search(pattern, str(text or ""), flags=re.IGNORECASE)
    return int(m.group(1)) if m else None


def build_project_from_extraction(ext, name, requirement):
    def val(key, default=None):
        p = next((p for p in ext["parameters"] if p["key"] == key and p["status"] == "found"), None)
        return p["value"] if p else default

    voltage = val("ratedVoltage", 415) or 415
    freq = val("frequencyHz", 50) or 50
    fault = val("faultLevelKA", None)
    duration = val("faultDurationS", 1) or 1
    kva = val("transformerKva", None)
    incomer_a = val("incomerRatingA", None)
    ip = val("ipRating", None)
    board_type = val("boardType", None)

    import math
    producers = []
    inc_row = next((f for f in ext.get("feedersParsed", []) if f.get("isIncomer")), None) or {}
    if kva:
        producers.append({"description": "INCOMER", "loadKva": kva, "loadA": None, "ratingA": incomer_a, "breaker": "ACB",
                          "ct": (f"{incomer_a}/5 A" if incomer_a else None) or inc_row.get("ct"),
                          "cable": inc_row.get("cable") or None, "spare": False, "isIncomer": True})
    out = [dict(f) for f in ext.get("feedersParsed", []) if not f["isIncomer"]]
    if not out:
        # no load list -> a single provisional spare feeder so the starter board is not empty
        out = [{"description": "SPARE (provisional)", "loadKva": None, "loadA": None, "ratingA": None, "breaker": "ACB",
                "ct": None, "cable": None, "spare": True, "isIncomer": False}]
    producers += out

    def panel_for_group(grp):
        types = [f["breaker"] for f in grp]
        if "ACB" in types:
            return 850, 1360, "L4.5 (provisional)"
        return 630, 1120, "F4.6 (provisional)"

    groups = []
    i = 0
    while i < len(producers):
        f = producers[i]
        if f["isIncomer"]:
            groups.append([f]); i += 1
        elif f["breaker"] == "ACB":
            grp = [f]
            while i + len(grp) < len(producers) and len(grp) < 2 and producers[i + len(grp)]["breaker"] == "ACB" \
                    and not producers[i + len(grp)]["isIncomer"]:
                grp.append(producers[i + len(grp)])
            groups.append(grp); i += len(grp)
        else:
            grp = [f]
            while i + len(grp) < len(producers) and len(grp) < 3 and producers[i + len(grp)]["breaker"] != "ACB" \
                    and not producers[i + len(grp)]["isIncomer"]:
                grp.append(producers[i + len(grp)])
            groups.append(grp); i += len(grp)

    panels, feeders = [], []
    for gi, grp in enumerate(groups):
        pid = f"{gi + 1}F"
        w, d, ptype = panel_for_group(grp)
        is_inc = any(g["isIncomer"] for g in grp)
        if is_inc:
            w, d, ptype = 1000, 1360, "L4.5 (provisional)"
        base_mod = 22 // len(grp)
        mods = [base_mod] * len(grp)
        mods[-1] += 22 - sum(mods)
        panels.append({"id": pid, "number": gi + 1, "name": "Incomer" if is_inc else (" / ".join(g["description"][:22] for g in grp[:2])),
                       "widthMm": w, "depthMm": d, "type": ptype, "shippingSection": 1,
                       "doorType": "D24" if is_inc else ("D27" if "ACB" in [g["breaker"] for g in grp] else "D1"),
                       "paint": "Post office red (IS-5 shade 538)" if is_inc else "RAL 7035",
                       "paintHex": "#c9ced4", "heatersW": 200 if "L4.5" in ptype else 100, "louvres": "VL / VB"})
        for fi, g in enumerate(grp):
            tag = f"{pid}{fi + 1}" if not (is_inc and fi == 0) else f"{pid}1"
            if is_inc:
                tag = f"{pid}1"
            rating = g["ratingA"]
            btype = g["breaker"] or "ACB"
            if btype not in ("ACB", "MCCB"):
                btype = "MCCB"
            comp = ("1002" if rating == 4000 else "1021" if rating == 2000 else "1020" if rating == 1600 else "1018" if rating == 1250
                    else "1016" if rating == 1000 else "1014" if rating == 800 else "TBC") if btype == "ACB" else \
                   ("6011" if rating == 630 else "6013" if rating == 250 else "TBC")
            ct = g.get("ct") or (f"{rating}/5 A" if rating else None)
            feeders.append({
                "id": tag, "tag": tag, "panelId": pid, "compCode": comp, "type": btype, "frame": "3WT" if btype == "ACB" else "3VJ",
                "ratingA": rating, "poles": 3, "make": "TBC", "description": g["description"] if not is_inc else "INCOMER",
                "isIncomer": bool(g["isIncomer"]), "spare": bool(g["spare"]), "loadKva": g.get("loadKva"), "loadA": g.get("loadA"),
                "ct": ct, "cable": g.get("cable"), "wiring": "TBC", "door": "TBC", "modules": mods[fi], "notes": "Provisional allocation from load list — confirm factory panel layout.",
                "ctClass": "Cl 1.0, 10 VA (assumed)",
            })
    # fill unused modules / empties so every panel totals 22 modules
    for p in panels:
        used = sum(f["modules"] for f in feeders if f["panelId"] == p["id"])
        if used < 22:
            feeders.append({"id": f"{p['id']}E", "tag": f"{p['id']}-EMPTY", "panelId": p["id"], "compCode": "EMPTY-1", "type": "EMPTY",
                            "frame": "—", "ratingA": None, "poles": 0, "make": "—", "description": f"EMPTY-1 ({22 - used}M)",
                            "isIncomer": False, "spare": False, "loadKva": None, "loadA": None, "ct": None, "cable": None,
                            "wiring": None, "door": "—", "modules": 22 - used, "notes": "Unallocated modules — provisional."})
    # shipping sections: greedy chunk <= 3000 mm
    sections, cur, cur_w, sid = [], [], 0.0, 1
    for p in panels:
        if cur and cur_w + p["widthMm"] > 3000:
            sections.append({"id": sid, "label": f"Shipping section {sid}", "panels": [x["id"] for x in cur], "lengthMm": round(cur_w),
                             "status": "met" if 2400 <= cur_w <= 3000 else "deviation"})
            sid += 1; cur, cur_w = [], 0.0
        cur.append(p); cur_w += p["widthMm"]
    if cur:
        sections.append({"id": sid, "label": f"Shipping section {sid}", "panels": [x["id"] for x in cur], "lengthMm": round(cur_w),
                         "status": "met" if 2400 <= cur_w <= 3000 else "deviation"})
    for p in panels:
        p["shippingSection"] = next(s["id"] for s in sections if p["id"] in s["panels"])
    total_w = sum(p["widthMm"] for p in panels)

    model = {
        "schemaVersion": "1.0", "id": "new", "provisional": True,
        "ratings": {
            "ratedVoltageV": voltage, "voltageTolerancePct": 10, "frequencyHz": freq, "frequencyTolerancePct": 5,
            "phases": 3, "wires": 3, "neutral": val("neutral", "TBC"), "insulationVoltageV": None,
            "powerFreqWithstandKV": None, "impulseWithstandKV": None, "faultLevelKA": fault, "faultDurationS": duration,
            "ambientInstructionC": val("ambient", None), "ambientSpecC": val("ambient", None), "altitudeM": val("altitude", 1000), "humidityPct": val("humidity", None),
            "ipAbove1600": ip or "TBC", "ipUpTo1600": ip or "TBC", "ratedCurrentA": _standard_busbar(kva and C.transformer_flc(kva, voltage), incomer_a),
            "incomerRatedA": incomer_a, "transformerKva": kva, "transformerVoltageV": voltage, "voltageFactorC": 1.05,
            "internalArcKA": _first_num(val("internalArc"), r"(\d{2})\s*kA"), "internalArcMs": _first_num(val("internalArc"), r"(\d{2,3})\s*m\s?s"),
        },
        "standards": ["IEC 61439-1/-2 (to be confirmed)"],
        "construction": {
            "type": board_type or "Provisional arrangement (not a verified factory layout)", "configuration": "Front access",
            "mounting": "Indoor, floor mounted", "form": "TBC", "internalArc": "TBC", "baseChannel": "TBC",
            "lengthMm": total_w, "heightMm": 2375, "doorAllowanceMm": 50,
            "zonesMm": {"base": [0, 75], "cable": [75, 295], "device": [295, 2055], "bus": [2055, 2375]},
            "moduleMm": 80, "deviceZoneModules": 22, "clearanceFrontMm": 1500, "clearanceRearMm": 1000, "earthBusHeightMm": 150,
            "paintInside": "TBC", "paintOutside": "TBC", "shippingReqMm": [2400, 3000],
        },
        "busbars": {
            "main": {"material": _bus_material(val("mainBusbar")), "configuration": val("mainBusbar", "TBC") or "TBC", "ratingA": None, "shortTimeKA": fault, "durationS": duration,
                     "tempRiseK": 45, "tempRiseRefAmbientC": None, "clearancePhasePhaseMm": None, "clearancePhaseEarthMm": None,
                     "specMinClearanceMm": None, "lengthMm": total_w, "barsPerPhase": _bars_per_phase(val("mainBusbar"))},
            "earth": {"material": _bus_material(val("earthBusbar")), "configuration": val("earthBusbar", "TBC") or "TBC", "shortTimeKA": fault, "durationS": duration, "location": "TBC", "extension": "TBC"},
            "aux": {"material": "Copper", "configuration": "TBC", "ratingA": 100, "circuits": "TBC", "specMinimum": "TBC"},
        },
        "auxSupply": {"voltage240": "TBC", "voltage110": "TBC", "source": "TBC", "changeover": "TBC", "transformers": [],
                      "heatersW": {"L4.5": 200, "T3.5/F4.6": 100}},
        "panels": panels, "feeders": feeders, "shippingSections": sections, "makes": {},
        "doorLayouts": {},
    }

    # project-level answers needed by generic calculations for new projects
    parameters = list(ext["parameters"])
    # If the load list carried a transformer kVA but no system parameter, add it
    answers = {}

    compliance = []
    now = now_iso()
    project = {
        "meta": {
            "id": "new", "name": name, "shortName": name[:18], "client": "—", "project": name, "consultant": "—", "po": "—",
            "releaseDate": "—", "item": "—", "instructionItem": "—", "qty": "1 No.", "status": "draft", "revision": "R0",
            "createdAt": now, "updatedAt": now, "requirement": requirement, "engineer": None, "provisional": True,
            "designBasis": {"confirmed": False},
        },
        "documents": ext["documents"], "parameters": parameters, "conflicts": ext["conflicts"], "questions": ext["questions"],
        "answers": {}, "checklist": ext["checklist"],
        "levers": {"ambientC": val("ambient", 45) or 45, "loadingPct": 100, "altitudeM": val("altitude", 1000) or 1000,
                   "clearingTimeS": 0.3, "workingDistanceMm": 600},
        "model": model, "bom": [], "complianceBase": compliance,
        "audit": [
            {"id": "A001", "at": now, "actor": "User", "kind": "source", "action": "Project created from requirement and uploads",
             "detail": f"{len(ext['documents'])} source(s); {len(parameters)} parameters extracted; {len(ext['questions'])} question(s) raised."},
            {"id": "A002", "at": now, "actor": "Switchboard Design Studio", "kind": "system", "action": "Provisional arrangement generated",
             "detail": "Panel sizes and feeder allocation are a provisional starter derived from the load list; confirm with factory before design freeze."},
        ],
        "revisions": [{"rev": "R0", "at": now, "actor": "Switchboard Design Studio", "note": "Initial extraction and provisional arrangement."}],
        "signoff": {"status": "pending", "by": None, "role": None, "at": None, "note": ""},
    }
    return project
