"""Minimal zero-dependency MCP (Model Context Protocol) stdio server.

Exposes the studio's deterministic calculations and read-only project queries as
MCP tools over newline-delimited JSON-RPC 2.0 (protocol version 2024-11-05).
It uses only the Python 3.9 standard library so it runs without the official
`mcp` SDK (which needs Python 3.10+).

Run (stdio):  ./run.sh --mcp
Remote (hosted): POST https://<deployment>/api/mcp with the same JSON-RPC bodies
(routed by server.main.api_mcp; set MCP_ACCESS_KEY to require a bearer token).

Example local client config:
    {"mcpServers": {"switchboard-design-studio": {
        "command": "/absolute/path/to/Testing/.venv/bin/python",
        "args": ["-m", "app.mcp_server"],
        "env": {"PYTHONPATH": "/absolute/path/to/Testing/backend"}}}}
"""
from __future__ import annotations

import json
import sys
from typing import Any, Dict

from . import store
from .engine import calculations as C
from .engine import documents as DOC
from .engine import drawings as DR
from .engine import view as V

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "switchboard-design-studio", "version": "0.1.0"}

TOOLS = [
    {
        "name": "list_projects",
        "description": "List switchboard design projects known to the studio, with readiness percentage and revision.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "project_summary",
        "description": "Summarise a project: readiness, open blocking questions, checks and key calculated values (with honest claim labels).",
        "inputSchema": {"type": "object", "properties": {"project_id": {"type": "string"}}, "required": ["project_id"], "additionalProperties": False},
    },
    {
        "name": "calc_fault_level",
        "description": "Calculated value: three-phase fault level at transformer LV terminals, I_k = c * I_FLC / Z_T (IEC 60909 voltage factor method, upstream impedance ignored).",
        "inputSchema": {"type": "object", "properties": {
            "transformer_kva": {"type": "number"}, "voltage_v": {"type": "number", "default": 415},
            "z_pct": {"type": "number"}, "c": {"type": "number", "default": 1.05},
            "limit_ka": {"type": "number", "description": "Optional board fault rating to compare against"}},
            "required": ["transformer_kva", "z_pct"], "additionalProperties": False},
    },
    {
        "name": "derating_check",
        "description": "Derating check (indicative factors, not a manufacturer table): effective rating = rated * k_ambient * k_altitude against applied load.",
        "inputSchema": {"type": "object", "properties": {
            "rated_a": {"type": "number"}, "load_a": {"type": "number"}, "ambient_c": {"type": "number"},
            "altitude_m": {"type": "number", "default": 1000}, "loading_pct": {"type": "number", "default": 100}},
            "required": ["rated_a", "load_a", "ambient_c"], "additionalProperties": False},
    },
    {
        "name": "shipping_analysis",
        "description": "Calculated value: exhaustive analysis of contiguous panel groups against a shipping length range (default 2400-3000 mm).",
        "inputSchema": {"type": "object", "properties": {
            "panel_widths_mm": {"type": "array", "items": {"type": "number"}},
            "min_mm": {"type": "number", "default": 2400}, "max_mm": {"type": "number", "default": 3000}},
            "required": ["panel_widths_mm"], "additionalProperties": False},
    },
    {
        "name": "arc_flash_screening",
        "description": "Safety estimate only (box model screening, not an IEEE 1584 study): incident energy, PPE band and shock boundary.",
        "inputSchema": {"type": "object", "properties": {
            "fault_ka": {"type": "number"}, "voltage_v": {"type": "number", "default": 415},
            "clearing_s": {"type": "number", "default": 0.3}, "distance_mm": {"type": "number", "default": 600}},
            "required": ["fault_ka"], "additionalProperties": False},
    },
    {
        "name": "compliance_summary",
        "description": "Compliance matrix summary for a project: status counts and unresolved CONFLICT / NOT MET clauses.",
        "inputSchema": {"type": "object", "properties": {"project_id": {"type": "string"}}, "required": ["project_id"], "additionalProperties": False},
    },
    {
        "name": "get_drawing",
        "description": "Return a generated drawing sheet as SVG text. Series: ga (1-3), dl (1-7), np, nplist, sld (1-7), or door with panel_id.",
        "inputSchema": {"type": "object", "properties": {
            "project_id": {"type": "string"}, "kind": {"type": "string", "enum": ["sld", "ga", "dl", "np", "nplist", "door"]},
            "sheet": {"type": "integer", "default": 1}, "panel_id": {"type": "string"}},
            "required": ["project_id", "kind"], "additionalProperties": False},
    },
    {
        "name": "export_document",
        "description": "Return a generated text document (technical specification, compliance CSV, BOM CSV, design basis review HTML, parameter / question / nameplate CSVs, design package JSON). mode='issue' is refused unless the revision is signed off and released. Binary exports (PDF drawing set, DXF) are available on the HTTP API.",
        "inputSchema": {"type": "object", "properties": {
            "project_id": {"type": "string"}, "kind": {"type": "string", "enum": ["spec", "compliance", "bom", "nameplates", "parameters", "questions", "review", "json"]},
            "mode": {"type": "string", "enum": ["draft", "issue"], "default": "draft"}},
            "required": ["project_id", "kind"], "additionalProperties": False},
    },
    {
        "name": "record_feedback",
        "description": "Record an engineer's review comment on a generated sheet, document or calculation. Stored on the project and in studio memory; recurring comments are counted and feed the next generation.",
        "inputSchema": {"type": "object", "properties": {
            "project_id": {"type": "string"}, "note": {"type": "string"},
            "scope": {"type": "string", "enum": ["drawing", "document", "calculation", "extraction", "general"], "default": "drawing"},
            "target": {"type": "string"}, "engineer": {"type": "string"}, "severity": {"type": "string", "enum": ["minor", "major"], "default": "major"}},
            "required": ["project_id", "note"], "additionalProperties": False},
    },
    {
        "name": "studio_memory",
        "description": "Return the studio knowledge: lessons learned from drawing iterations, house answers remembered from earlier projects, and review feedback with status counts.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def _tool_list_projects(_):
    return {"projects": store.list_projects()}


def _tool_project_summary(a):
    pid = a["project_id"]
    p = store.get_project(pid)
    v = V.build_view(p)
    calcs = [{"id": c["id"], "title": c["title"], "claim": c["claim"], "result": c["result"], "status": c["status"]} for c in v["calculations"]]
    return {
        "project": {"id": p["meta"]["id"], "name": p["meta"]["name"], "revision": p["meta"].get("revision"),
                    "provisional": bool(p["meta"].get("provisional")), "issued": bool(p["meta"].get("issued"))},
        "readiness": v["readiness"],
        "designBasisConfirmed": v["designBasis"]["confirmed"],
        "blockingQuestions": [{"id": q["id"], "question": q.get("question") or q.get("title")} for q in v["questions"] if q["status"] == "open" and q.get("blocking")],
        "checks": [{"id": c["id"], "title": c["title"], "status": c["status"], "result": c["result"]} for c in v["checks"]],
        "calculations": calcs,
        "signoff": p.get("signoff"),
        "faultBase": v["faultBase"],
        "spares": v["spares"],
    }


def _tool_calc_fault_level(a):
    kva, v, z, c = float(a["transformer_kva"]), float(a.get("voltage_v", 415)), float(a["z_pct"]), float(a.get("c", 1.05))
    flc = C.transformer_flc(kva, v)
    ka = C.fault_level_ka(kva, v, z, c)
    limit = a.get("limit_ka")
    out = {"claim": "Calculated value", "method": "I_k = c × I_FLC / Z_T (IEC 60909 voltage factor method; upstream impedance ignored)",
           "flcA": round(flc, 1), "faultLevelKA": round(ka, 2), "assumptions": {"c": c, "voltageV": v}}
    if limit is not None:
        out["limitKA"] = float(limit)
        out["pass"] = ka <= float(limit)
        out["minImpedancePctForLimit"] = round(C.min_impedance_pct(kva, v, float(limit), c), 2)
    return out


def _tool_derating_check(a):
    d = C.derating_check(float(a["rated_a"]), float(a["load_a"]), float(a["ambient_c"]), float(a.get("altitude_m", 1000)), float(a.get("loading_pct", 100)))
    d["claim"] = "Derating check"
    d["note"] = "Indicative factors only — confirm with manufacturer derating tables / type test."
    return d


def _tool_shipping_analysis(a):
    widths = [float(x) for x in a["panel_widths_mm"]]
    r = C.shipping_analysis(widths, float(a.get("min_mm", 2400)), float(a.get("max_mm", 3000)))
    r["claim"] = "Calculated value"
    return r


def _tool_arc_flash_screening(a):
    r = C.arc_flash_screening(float(a["fault_ka"]), float(a.get("voltage_v", 415)), float(a.get("clearing_s", 0.3)), float(a.get("distance_mm", 600)))
    r["claim"] = "Safety estimate"
    r["note"] = "Box-model screening only, not an IEEE 1584 arc-flash study. Do not use for PPE labelling."
    return r


def _tool_compliance_summary(a):
    p = store.get_project(a["project_id"])
    v = V.build_view(p)
    comp = v["compliance"]
    unresolved = [{"clause": i["clause"], "status": i["status"], "requirement": i.get("requirement", "")} for i in comp["items"] if i["status"] in ("CONFLICT", "NOT MET") and not i.get("resolved")]
    return {"summary": comp["summary"], "unresolved": unresolved, "note": "Statuses reflect answered questions in the design basis overlay."}


def _tool_get_drawing(a):
    p = store.get_project(a["project_id"])
    kind = a["kind"]
    from .engine import sheetbook as SB
    if SB.is_golden(p):
        key = a.get("panel_id") if kind == "door" else int(a.get("sheet", 1) or 1)
        sheet_no = SB.door_sheet(p, key) if kind == "door" else key
        svg = SB.render_svg(p, kind, key)
        series = "dl" if kind == "door" else kind
        drawing_no = next((s["drawingNo"] for s in SB.meta(p) if s["series"] == series and s["n"] == sheet_no), "")
        return {"kind": kind, "sheet": sheet_no, "drawingNo": drawing_no, "mediaType": "image/svg+xml", "svg": svg}
    v = V.build_view(p)
    if kind == "sld":
        return {"kind": "sld", "sheet": int(a.get("sheet", 1)), "mediaType": "image/svg+xml", "svg": DR.sld_svg(p, v, int(a.get("sheet", 1)))}
    if kind == "ga":
        return {"kind": "ga", "mediaType": "image/svg+xml", "svg": DR.ga_svg(p, v)}
    if kind == "door":
        return {"kind": "door", "panelId": a.get("panel_id"), "mediaType": "image/svg+xml", "svg": DR.door_svg(p, v, a.get("panel_id"))}
    raise ValueError("kind must be sld, ga or door")


def _tool_export_document(a):
    body, media, filename = store.export_document(a["project_id"], a["kind"], a.get("mode", "draft"))
    return {"filename": filename, "mediaType": media, "content": body.decode("utf-8", errors="replace")}


def _tool_record_feedback(a):
    project, item = store.record_feedback(a["project_id"], {"scope": a.get("scope", "drawing"), "target": a.get("target", ""),
                                                             "note": a.get("note"), "severity": a.get("severity", "major")}, by=a.get("engineer") or "Engineer")
    return {"feedback": item, "memory": store.memory_snapshot()["summary"]}


def _tool_studio_memory(_):
    return store.memory_snapshot()


HANDLERS = {
    "list_projects": _tool_list_projects, "project_summary": _tool_project_summary, "calc_fault_level": _tool_calc_fault_level,
    "derating_check": _tool_derating_check, "shipping_analysis": _tool_shipping_analysis, "arc_flash_screening": _tool_arc_flash_screening,
    "compliance_summary": _tool_compliance_summary, "get_drawing": _tool_get_drawing, "export_document": _tool_export_document,
    "record_feedback": _tool_record_feedback, "studio_memory": _tool_studio_memory,
}


def _result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle(request: Dict[str, Any]) -> Dict[str, Any]:
    """Handle one JSON-RPC request object. Returns a response dict (or None for notifications)."""
    rid = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}
    if method == "notifications/initialized" or (rid is None and str(method).startswith("notifications/")):
        return None
    if method == "initialize":
        return _result(rid, {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER_INFO})
    if method == "ping":
        return _result(rid, {})
    if method == "tools/list":
        return _result(rid, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        fn = HANDLERS.get(name)
        if not fn:
            return _error(rid, -32602, f"Unknown tool '{name}'")
        try:
            out = fn(args)
            text = json.dumps(out, ensure_ascii=False)
            return _result(rid, {"content": [{"type": "text", "text": text}], "structuredContent": out, "isError": False})
        except PermissionError as e:
            return _result(rid, {"content": [{"type": "text", "text": f"Refused: {e}"}], "isError": True})
        except (KeyError, ValueError, TypeError) as e:
            return _result(rid, {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True})
    return _error(rid, -32601, f"Method not found: {method}")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as e:
            sys.stdout.write(json.dumps(_error(None, -32700, f"Parse error: {e}")) + "\n")
            sys.stdout.flush()
            continue
        resp = handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
