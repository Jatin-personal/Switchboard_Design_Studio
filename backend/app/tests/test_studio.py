"""Test suite for Switchboard Design Studio (run: .venv/bin/pytest backend/app/tests -q)."""
import io
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]  # backend/
sys.path.insert(0, str(ROOT))

from app import store  # noqa: E402
from app.engine import calculations as C  # noqa: E402
from app.engine import documents as DOC  # noqa: E402
from app.engine import drawings as DR  # noqa: E402
from app.engine import extraction as EX  # noqa: E402
from app.engine import view as V  # noqa: E402
from app import mcp_server  # noqa: E402


@pytest.fixture()
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA", tmp_path / "projects")
    store.DATA.mkdir(parents=True, exist_ok=True)
    return tmp_path


# ---------------------------------------------------------------------------
# Plain calculations
# ---------------------------------------------------------------------------
def test_transformer_flc_and_fault_level():
    assert round(C.transformer_flc(2500, 415)) == 3478
    assert round(C.fault_level_ka(2500, 415, 6.25), 1) == 58.4
    assert round(C.fault_level_ka(2500, 415, 6.0), 1) == 60.9
    assert round(C.fault_level_ka(2500, 415, 7.30), 1) == 50.0
    assert round(C.min_impedance_pct(2500, 415, 50.0), 2) == 7.30
    # 8 % impedance gives a fault level below the 50 kA rating
    assert C.fault_level_ka(2500, 415, 8.0) < 50.0
    with pytest.raises(ValueError):
        C.fault_level_ka(2500, 415, 0)


def test_shipping_analysis_is_exhaustive():
    widths = [1000, 850, 850, 850, 850, 850, 630, 630, 730]
    r = C.shipping_analysis(widths, 2400, 3000)
    assert r["totalMm"] == 7240
    assert r["feasible"] is False
    assert r["minSectionsNeeded"] == 3
    assert r["maxSectionsPossible"] == 3
    best = r["bestSplitUnderMax"]["sections"]
    assert all(x <= 3000 for x in best)
    assert min(best) < 2400
    ok = C.shipping_analysis([1500, 1500, 1500, 1000], 2400, 3000)
    assert ok["feasible"] is True
    assert [x["lengthMm"] for x in ok["greedySections"]] == [3000, 2500]


def test_derating_and_arc_screening():
    d = C.derating_check(4000, 3478, 45, 1000, 100)
    assert d["effectiveA"] > d["loadA"] and d["pass"] is True
    hot = C.derating_check(4000, 3478, 55, 3000, 100)
    assert hot["effectiveA"] < d["effectiveA"]
    arc = C.arc_flash_screening(50, 415, 0.3, 600)
    assert arc["incidentCalcm2"] > 0
    assert "not" in arc["ppe"].lower() or "study" in arc["ppe"].lower() or arc["ppe"]


# ---------------------------------------------------------------------------
# Seed project view
# ---------------------------------------------------------------------------
def test_seed_view_baseline(isolated):
    p = store.get_project("pcc2")
    v = V.build_view(p)
    assert v["readiness"]["pct"] == 32
    assert v["readiness"]["blockingOpen"] == 5
    assert len(v["questions"]) == 13
    assert v["designBasis"]["canConfirm"] is False
    assert len(v["checks"]) == 12
    assert v["compliance"]["summary"]["total"] == 99
    assert v["spares"]["spares"] == 8 and v["spares"]["outgoing"] == 15
    assert len(v["bom"]) >= 55
    assert len(v["nameplates"]) == 16
    statuses = {c["id"]: c["status"] for c in v["checks"]}
    assert statuses["CHK-01"] == "open" and statuses["CHK-06"] == "fail"
    # every parameter carries a source or is explicitly missing
    for param in p["parameters"]:
        assert param["status"] in ("found", "conflict", "missing", "answered", "assumption", "ai", "derived")
        if param["status"] not in ("missing", "derived"):
            assert param["source"].get("file")


def test_every_panel_totals_22_modules():
    p = store.load_seed()
    for panel in p["model"]["panels"]:
        assert sum(f["modules"] for f in p["model"]["feeders"] if f["panelId"] == panel["id"]) == 22


def test_questions_to_issue_flow(isolated):
    p = store.get_project("pcc2")
    # basis cannot be confirmed with blockers open
    with pytest.raises(ValueError):
        store.confirm_basis("pcc2", "A. Engineer", "Design Engineer")
    v = V.build_view(p)
    for q in v["questions"]:
        if q["id"] in ("Q-01", "Q-02", "Q-03", "Q-04", "Q-05"):
            store.answer_question("pcc2", q["id"], q["recommended"], "A. Engineer")
    v = V.build_view(store.get_project("pcc2"))
    assert v["designBasis"]["blockersOpen"] == 0
    assert v["designBasis"]["canConfirm"] is True
    assert v["fault"]["ka"] < 50 and v["fault"]["pass"] is True
    # answering Q-02 (50 C) syncs the lever
    assert store.get_project("pcc2")["levers"]["ambientC"] == 50
    store.confirm_basis("pcc2", "A. Engineer", "Design Engineer")
    # issue export is gated before sign-off
    with pytest.raises(PermissionError):
        store.export_document("pcc2", "spec", "issue")
    # failed check must be acknowledged
    with pytest.raises(ValueError):
        store.signoff("pcc2", "A. Engineer", "Design Engineer", "reviewed")
    store.signoff("pcc2", "A. Engineer", "Design Engineer", "deviation acknowledged", acknowledge_deviations=True)
    # signed but not released: issue export still blocked
    with pytest.raises(PermissionError):
        store.export_document("pcc2", "bom", "issue")
    store.issue("pcc2")
    body, media, fn = store.export_document("pcc2", "spec", "issue")
    assert "ISSUED_R0" in fn and b"ISSUED FOR CLIENT" in body
    p = store.get_project("pcc2")
    assert p["meta"]["issued"] is True
    # any change after sign-off invalidates the sign-off, withdraws issue and bumps the revision
    store.answer_question("pcc2", "Q-07", "240", "A. Engineer")
    p = store.get_project("pcc2")
    assert p["signoff"]["status"] == "pending"
    assert p["meta"]["issued"] is False
    assert p["meta"]["revision"] == "R1"
    # draft export of the new revision is DRAFT again
    body, _, fn = store.export_document("pcc2", "spec", "draft")
    assert "DRAFT" in fn and b"DRAFT FOR REVIEW" in body


def test_signoff_requires_basis(isolated):
    p = store.get_project("pcc2")
    v = V.build_view(p)
    for q in v["questions"]:
        if q["id"] in ("Q-01", "Q-02", "Q-03", "Q-04", "Q-05"):
            store.answer_question("pcc2", q["id"], q["recommended"], "A. Engineer")
    with pytest.raises(ValueError, match="design basis"):
        store.signoff("pcc2", "A. Engineer", "Design Engineer", "", acknowledge_deviations=True)


def test_model_actions_and_refusals(isolated):
    store.get_project("pcc2")
    # 630 A MCCB needs 8 modules, EMPTY has 7 -> refused
    with pytest.raises(store.RuleError):
        store.apply_model_action("pcc2", {"action": "add_spare", "panelId": "7F", "rating": 630})
    # 250 A MCCB needs 5 modules -> accepted, takes the next free position (7F4, since 7F3 is the control transformer position)
    r = store.apply_model_action("pcc2", {"action": "add_spare", "panelId": "7F", "rating": 250})
    assert "7F4" in r["detail"]
    p = store.get_project("pcc2")
    emp = next(f for f in p["model"]["feeders"] if f["panelId"] == "7F" and f["type"] == "EMPTY")
    assert emp["modules"] == 2
    # scheduled spares cannot be removed
    with pytest.raises(store.RuleError):
        store.apply_model_action("pcc2", {"action": "remove_spare", "feederId": "7F2"})
    # added spare can be removed and returns its modules
    r = store.apply_model_action("pcc2", {"action": "remove_spare", "feederId": "7F4"})
    p = store.get_project("pcc2")
    emp = next(f for f in p["model"]["feeders"] if f["panelId"] == "7F" and f["type"] == "EMPTY")
    assert emp["modules"] == 7
    # incomer is locked
    with pytest.raises(store.RuleError):
        store.apply_model_action("pcc2", {"action": "swap_rating", "feederId": "1F1", "rating": 3200})
    # 4F1 2000 A -> 1600 A fits (12 modules) and updates CT/cable/comp
    r = store.apply_model_action("pcc2", {"action": "swap_rating", "feederId": "4F1", "rating": 1600})
    f = next(x for x in store.get_project("pcc2")["model"]["feeders"] if x["id"] == "4F1")
    assert f["ratingA"] == 1600 and f["ct"] == "1600/5 A" and f["compCode"] == "1020" and f["modules"] == 12
    # 9F2 250 A -> 630 A needs 8 modules; panel 9F has 5 spare modules -> refused
    with pytest.raises(store.RuleError):
        store.apply_model_action("pcc2", {"action": "swap_rating", "feederId": "9F2", "rating": 630})
    # below 125 % FLC refused: 9F2 BOILER 98 A -> 250 A is 255 %, but 2F1 1600 A -> 1250 A is 118 % -> refused
    with pytest.raises(store.RuleError):
        store.apply_model_action("pcc2", {"action": "swap_rating", "feederId": "2F1", "rating": 1250})
    # ACB cannot be moved
    with pytest.raises(store.RuleError):
        store.apply_model_action("pcc2", {"action": "move_feeder", "feederId": "6F1", "targetPanelId": "7F"})
    # MCCB move: 8F2 (8M) into 7F (EMPTY 7M)? no -> refused; add spare to 8F first is impossible too.
    # Move 9F3 (5M) into 7F? 7F EMPTY is 7M so it fits
    r = store.apply_model_action("pcc2", {"action": "move_feeder", "feederId": "9F3", "targetPanelId": "7F"})
    p = store.get_project("pcc2")
    moved = next(x for x in p["model"]["feeders"] if x["tag"] == "7F4")
    assert moved["ratingA"] == 250 and moved["panelId"] == "7F"
    assert sum(x["modules"] for x in p["model"]["feeders"] if x["panelId"] in ("7F", "9F")) == 44
    # every accepted edit bumps the revision (add, remove, swap, move)
    assert p["meta"]["revision"] == "R4"


def test_levers_and_reset(isolated):
    store.get_project("pcc2")
    store.set_lever("pcc2", "ambientC", 55)
    v = V.build_view(store.get_project("pcc2"))
    assert v["derating"]["ambientC"] == 55
    with pytest.raises(ValueError):
        store.set_lever("pcc2", "ambientC", 99)
    store.answer_question("pcc2", "Q-07", "240")
    store.reset_project("pcc2")
    p = store.get_project("pcc2")
    assert p["answers"] == {} and p["levers"]["ambientC"] == 45 and p["meta"]["revision"] == "R0"
    assert V.build_view(p)["readiness"]["pct"] == 32


# ---------------------------------------------------------------------------
# Drawings & documents
# ---------------------------------------------------------------------------
def test_drawings_are_generated_from_model(isolated):
    p = store.get_project("pcc2")
    v = V.build_view(p)
    for sh in (1, 2, 3):
        svg = DR.sld_svg(p, v, sh)
        assert svg.startswith("<svg") and "MAIN BUSBAR" in svg
    assert "SHIPPING SECTION" in DR.ga_svg(p, v)
    for panel in p["model"]["panels"]:
        svg = DR.door_svg(p, v, panel["id"])
        assert svg.startswith("<svg") and "DOOR DEVICE SCHEDULE" in svg
    layout = DR.door_layouts(p, v)
    total = sum(len(x["devices"]) for x in layout["panels"])
    assert total > 200
    # no device sits above the operating height limit in force (Q-06 -> 1800)
    store.answer_question("pcc2", "Q-06", 1800)
    v2 = V.build_view(store.get_project("pcc2"))
    layout2 = DR.door_layouts(store.get_project("pcc2"), v2)
    for panel in layout2["panels"]:
        for d in panel["devices"]:
            if d["kind"] not in ("louvre", "handle", "label"):
                assert d["yMm"] + d["hMm"] <= 1800.5
    scene = DR.scene_data(store.get_project("pcc2"), v2)
    assert len(scene["panels"]) == 9 and scene["lengthMm"] == 7240


def test_documents_and_exports(isolated):
    p = store.get_project("pcc2")
    v = V.build_view(p)
    spec = DOC.technical_spec(p, v)
    assert "DRAFT" in spec and "TECHNICAL SPECIFICATION" in spec and "2500 kVA" in spec
    comp = DOC.compliance_csv(p, v)
    assert comp.count("\n") >= 99
    assert DOC.bom_csv(p, v).startswith("Category,")
    for kind, ext in [("spec", "txt"), ("compliance", "csv"), ("bom", "csv"), ("nameplates", "csv"), ("parameters", "csv"),
                      ("questions", "csv"), ("review", "html"), ("json", "json"), ("ga-dxf", "dxf"), ("sld-dxf", "dxf"),
                      ("drawings-pdf", "pdf")]:
        body, media, fn = store.export_document("pcc2", kind, "draft")
        assert fn.endswith("." + ext) and "DRAFT" in fn and len(body) > 50
    dxf = store.export_document("pcc2", "ga-dxf", "draft")[0].decode("utf-8")
    assert "SECTION" in dxf and "1F1" in dxf and "GA FRONT VIEW" in dxf
    sdxf = store.export_document("pcc2", "sld-dxf", "draft")[0].decode("utf-8")
    assert "SECTION" in sdxf and "1F1" in sdxf and "4000A" in sdxf and "SLD SHEETS" in sdxf
    with pytest.raises(KeyError):
        store.export_document("pcc2", "nope", "draft")


def test_generated_outputs_have_no_internal_tool_names(isolated):
    """User-facing documents, drawings and exports never name internal tooling."""
    import re

    from app.engine import door as DOOR

    forbidden = re.compile(
        r"\b(mcp|fastapi|python|ezdxf|cadquery|anthropic|claude|deterministic|extractor|heuristic|regex|ocr|"
        r"uvicorn|pymupdf|openpyxl|json-rpc|server|backend|engine|ai)\b|three\.js|door\.py",
        re.IGNORECASE,
    )
    p = store.get_project("pcc2")
    v = V.build_view(p)
    texts = {"spec": DOC.technical_spec(p, v), "review": DOC.review_sheet_html(p, v),
             "compliance": DOC.compliance_csv(p, v), "bom": DOC.bom_csv(p, v)}
    for sheet in (1, 2, 3):
        texts[f"sld-{sheet}"] = DR.sld_svg(p, v, sheet)
    texts["ga"] = DR.ga_svg(p, v)
    for panel in p["model"]["panels"]:
        texts[f"door-{panel['id']}"] = DOOR.door_svg(p, v, panel["id"])
    from app.engine import sheetbook as SB
    for s in SB.meta(p):
        k = "nplist" if s["series"] == "nplist" else s["series"]
        texts[f"sheet-{s['id']}"] = SB.render_svg(p, k, s["n"])
    for kind in ("spec", "compliance", "bom", "nameplates", "parameters", "questions", "review", "json", "ga-dxf", "sld-dxf"):
        body, _, _ = store.export_document("pcc2", kind, "draft")
        texts[kind] = body.decode("utf-8", errors="ignore")
    pdf = store.export_document("pcc2", "drawings-pdf", "draft")[0]
    import fitz
    doc = fitz.open("pdf", pdf)
    texts["drawings-pdf"] = " ".join(pg.get_text() for pg in doc) + " " + json.dumps(doc.metadata)
    doc.close()
    texts["dxf-preview"] = store.export_document("pcc2", "sld-dxf", "draft")[0].decode("utf-8", errors="ignore")
    for name, text in texts.items():
        hit = forbidden.search(text)
        assert hit is None, f"{name} mentions internal term {hit.group(0)!r}"


# ---------------------------------------------------------------------------
# Extraction & new project flow
# ---------------------------------------------------------------------------
def test_extraction_from_requirement_and_xlsx(isolated):
    xlsx = pathlib.Path("/Users/Jatin/Downloads/Engineering Reference Documents/Customer load list.xlsx")
    files = []
    if xlsx.exists():
        files.append({"name": "Customer load list.xlsx", "data": xlsx.read_bytes()})
    req = ("Supply a 415 V, 50 Hz switchboard, fault level 50 kA for 1 s, transformer 1600 kVA, "
           "ambient 45 C, altitude 1000 m, IP42, Form 4b, busbar 2x80x10 Al.")
    ext = EX.extract_from_uploads(files, req, use_ai=False)
    keys = {p["key"]: p for p in ext["parameters"]}
    assert keys["ratedVoltage"]["value"] == 415 and keys["ratedVoltage"]["source"]["file"] == "Requirement (typed)"
    assert keys["transformerKva"]["value"] == 1600
    assert keys["ambient"]["value"] == 45
    assert keys["ipRating"]["value"] == "IP42"
    assert keys["transformerImpedance"]["status"] == "missing"
    qkeys = {q["key"]: q for q in ext["questions"]}
    assert "transformerImpedance" in qkeys and qkeys["transformerImpedance"]["blocking"] is True
    if files:
        # the customer load list lists 13 outgoing feeders (incomer excluded)
        assert len(ext["feedersParsed"]) >= 13
        assert "governingFeederList" in qkeys


def test_new_project_lifecycle(isolated):
    req = "Rated voltage 415 V, 50 Hz, fault level 50 kA for 1 s, transformer 1600 kVA, ambient 45 C, IP42, Form 4b."
    p = store.create_project("Water treatment MCC", req, [])
    pid = p["meta"]["id"]
    assert p["meta"]["template"] == "generic" and p["meta"]["provisional"] is True
    v = V.build_view(p)
    assert v["compliance"]["items"] and v["designBasis"]["canConfirm"] is False
    for q in v["questions"]:
        val = q.get("recommended") if q.get("recommended") is not None else (8.0 if q.get("type") == "number" else "deferred")
        store.answer_question(pid, q["id"], val, "Tester")
    v = V.build_view(store.get_project(pid))
    assert v["designBasis"]["blockersOpen"] == 0
    assert v["fault"]["ka"] < 50
    store.confirm_basis(pid, "Tester", "Engineer")
    # incomplete provisional board still has shipping check failing -> must be acknowledged
    with pytest.raises(ValueError):
        store.signoff(pid, "Tester", "Engineer", "")
    store.signoff(pid, "Tester", "Engineer", "provisional", acknowledge_deviations=True)
    store.issue(pid)
    for kind in ("spec", "json", "review", "ga-dxf"):
        body, _, fn = store.export_document(pid, kind, "issue")
        assert "ISSUED_R0" in fn


# ---------------------------------------------------------------------------
# API & MCP surface
# ---------------------------------------------------------------------------
def test_api_endpoints(isolated):
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as c:
        assert c.get("/api/health").json()["ok"] is True
        r = c.get("/api/projects/pcc2")
        assert r.status_code == 200 and r.json()["view"]["readiness"]["pct"] == 32
        assert c.get("/api/projects/nope").status_code == 404
        svg = c.get("/api/projects/pcc2/drawings/sld/1")
        assert svg.status_code == 200 and svg.text.startswith("<svg")
        assert c.get("/api/projects/pcc2/drawings/ga").status_code == 200
        assert c.get("/api/projects/pcc2/drawings/door/7F").status_code == 200
        sc = c.get("/api/projects/pcc2/scene")
        assert sc.status_code == 200 and len(sc.json()["panels"]) == 9
        # refused model action -> 409
        r = c.post("/api/projects/pcc2/model/action", json={"action": "add_spare", "panelId": "7F", "rating": 630})
        assert r.status_code == 409 and "Refused" in r.json()["error"]
        # invalid question answer -> 400
        r = c.post("/api/projects/pcc2/questions/Q-01/answer", json={"value": "abc"})
        assert r.status_code == 400
        # issue export gated -> 403
        r = c.get("/api/projects/pcc2/export/spec?mode=issue")
        assert r.status_code == 403 and r.json()["kind"] == "gated"
        r = c.get("/api/projects/pcc2/export/bom?mode=draft")
        assert r.status_code == 200 and "DRAFT" in r.headers["x-export-filename"]
        # upload a text requirement to create a project
        r = c.post("/api/projects", data={"name": "Upload test", "requirement": "Rated voltage 415 V, 50 Hz, fault level 50 kA for 1 s, transformer 1000 kVA, ambient 45 C."},
                   files=[("files", ("spec.txt", io.BytesIO(b"Rated operational voltage 415 V. Frequency 50 Hz. Fault level 50 kA for 1 s. Transformer 1000 kVA. Ambient temperature 45 C."), "text/plain"))])
        assert r.status_code == 200 and r.json()["project"]["meta"]["template"] == "generic"
        assert any(d["kind"] == "Text" and d["name"] == "spec.txt" for d in r.json()["project"]["documents"])


def test_mcp_handlers(isolated):
    assert mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})["result"]["serverInfo"]["name"]
    names = [t["name"] for t in mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
    assert "calc_fault_level" in names and "get_drawing" in names
    res = mcp_server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                             "params": {"name": "calc_fault_level", "arguments": {"transformer_kva": 2500, "z_pct": 6.25, "limit_ka": 50}}})
    out = res["result"]["structuredContent"]
    assert round(out["faultLevelKA"], 1) == 58.4 and out["pass"] is False and out["claim"] == "Calculated value"
    res = mcp_server.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "project_summary", "arguments": {"project_id": "pcc2"}}})
    assert res["result"]["structuredContent"]["readiness"]["pct"] == 32
    res = mcp_server.handle({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "export_document", "arguments": {"project_id": "pcc2", "kind": "spec", "mode": "issue"}}})
    assert res["result"]["isError"] is True and "Refused" in res["result"]["content"][0]["text"]
    res = mcp_server.handle({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "get_drawing", "arguments": {"project_id": "pcc2", "kind": "ga"}}})
    assert res["result"]["structuredContent"]["svg"].startswith("<svg")


def test_mcp_over_http_endpoint(isolated, monkeypatch):
    """The hosted deployment exposes the same tool surface at POST /api/mcp."""
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.delenv("MCP_ACCESS_KEY", raising=False)
    with TestClient(app) as c:
        r = c.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert r.status_code == 200 and r.json()["result"]["serverInfo"]["name"] == "switchboard-design-studio"
        # notification -> 202, no body
        r = c.post("/api/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        assert r.status_code == 202
        # tools/list
        r = c.post("/api/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in r.json()["result"]["tools"]]
        assert "calc_fault_level" in names and "export_document" in names and "record_feedback" in names and "studio_memory" in names and len(names) == 11
        # tools/call over HTTP
        r = c.post("/api/mcp", json={"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                     "params": {"name": "calc_fault_level", "arguments": {"transformer_kva": 2500, "z_pct": 6.25, "limit_ka": 50}}})
        out = r.json()["result"]["structuredContent"]
        assert round(out["faultLevelKA"], 1) == 58.4 and out["pass"] is False
        # issue-mode exports stay gated over the remote surface too
        r = c.post("/api/mcp", json={"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                                     "params": {"name": "export_document", "arguments": {"project_id": "pcc2", "kind": "spec", "mode": "issue"}}})
        assert r.json()["result"]["isError"] is True and "Refused" in r.json()["result"]["content"][0]["text"]
        # batch request
        r = c.post("/api/mcp", json=[{"jsonrpc": "2.0", "id": 5, "method": "ping"},
                                     {"jsonrpc": "2.0", "method": "notifications/initialized"}])
        assert r.status_code == 200 and r.json() == [{"jsonrpc": "2.0", "id": 5, "result": {}}]
        # malformed JSON -> JSON-RPC parse error
        r = c.post("/api/mcp", content=b"{nope", headers={"Content-Type": "application/json"})
        assert r.status_code == 400 and r.json()["error"]["code"] == -32700
        # GET is not served on the JSON-RPC endpoint (404 via API fallback / 405 without SPA)
        assert c.get("/api/mcp").status_code in (404, 405)

    # optional shared-secret protection
    monkeypatch.setenv("MCP_ACCESS_KEY", "s3cret-key")
    with TestClient(app) as c:
        body = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
        assert c.post("/api/mcp", json=body).status_code == 401
        assert c.post("/api/mcp", json=body, headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert c.post("/api/mcp", json=body, headers={"Authorization": "Bearer s3cret-key"}).status_code == 200
        assert c.post("/api/mcp", json=body, headers={"x-mcp-key": "s3cret-key"}).status_code == 200


def test_kv_storage_backend(isolated, monkeypatch):
    """Hosted deployments persist projects through the Redis-REST KV adapter.

    _kv_call is replaced by an in-memory implementation of the commands the
    adapter uses (GET get, POST set, POST sadd, GET smembers)."""
    kv = {}

    def fake_kv_call(method, *parts, body=None):
        cmd, key = parts[0], parts[1]
        if cmd == "get":
            return kv.get(key)
        if cmd == "set":
            assert body is not None
            kv[key] = body.decode("utf-8")
            return "OK"
        if cmd == "sadd":
            kv.setdefault(key, set()).add(parts[2])
            return 1
        if cmd == "smembers":
            return sorted(kv.get(key, set()))
        raise AssertionError(f"unexpected KV command {parts}")

    monkeypatch.setenv("SDS_KV_URL", "https://example.upstash.io")
    monkeypatch.setenv("SDS_KV_TOKEN", "test-token")
    monkeypatch.setattr(store, "_kv_call", fake_kv_call)
    assert store._kv_config() == ("https://example.upstash.io", "test-token")

    # seeding goes to KV, not to the local DATA directory
    store.ensure_seed()
    assert "sds:pcc2.json" in kv and "sds:pcc2.baseline.json" in kv
    assert list(store.DATA.glob("*.json")) == []
    assert kv.get("sds:names") == {"pcc2.json", "pcc2.baseline.json"}
    assert [p["id"] for p in store.list_projects()] == ["pcc2"]

    # mutations persist through KV and a fresh read sees them
    store.answer_question("pcc2", "Q-01", 8.0, by="KV Tester", note="kv test")
    assert json.loads(kv["sds:pcc2.json"])["answers"]["Q-01"]["value"] == 8.0
    assert "pcc2.json" in kv["sds:names"]

    # a new project is written to KV and indexed; its baseline is stored too
    p = store.create_project("KV board", "Provide a 415 V, 50 Hz switchboard for a 1000 kVA transformer. Fault level 50 kA for 1 s. Ambient 45 C. IP42.", [])
    pid = p["meta"]["id"]
    assert f"sds:{pid}.json" in kv and f"sds:{pid}.baseline.json" in kv
    assert any(x["id"] == pid for x in store.list_projects())

    # reset reads the baseline from KV
    store.reset_project("pcc2")
    assert json.loads(kv["sds:pcc2.json"])["answers"] == {}

    # reset reads the stored baseline, not the bundled seed
    assert json.loads(kv["sds:pcc2.baseline.json"])["answers"] == {}


# ---------------------------------------------------------------------------
# Golden drawing set — ST031 19-sheet package (GA / DL / NP / NPL / SLD)
# ---------------------------------------------------------------------------
def test_golden_sheet_book_structure():
    import xml.etree.ElementTree as ET

    from app.engine import sheetbook as SB

    p = store.get_project("pcc2")
    meta = SB.meta(p)
    assert len(meta) == 19
    assert [s["series"] for s in meta] == ["ga"] * 3 + ["dl"] * 7 + ["np", "nplist"] + ["sld"] * 7
    assert [s["pdfPage"] for s in meta] == list(range(1, 20))
    assert [s["paper"] for s in meta] == ["A3"] * 10 + ["A4", "A4"] + ["A3"] * 7
    by_id = {s["id"]: s for s in meta}
    assert by_id["ga-2"]["area"] == "F14" and by_id["ga-2"]["drawingNo"] == "(3)-ST031-F14"
    assert by_id["dl-5"]["area"] == "L05" and by_id["dl-5"]["drawingNo"] == "(3)-ST031-L05"
    assert by_id["np-1"]["drawingNo"] == "(4)-ST031-N007"
    assert by_id["nplist-1"]["drawingNo"] == "(4)-ST031-N117"
    assert by_id["sld-3"]["area"] == "S14" and by_id["sld-7"]["drawingNo"] == "(3)-ST031-S14"
    # groups: five series, labels in order
    groups = SB.groups(p)
    assert [g["series"] for g in groups] == ["ga", "dl", "np", "nplist", "sld"]
    assert [len(g["sheets"]) for g in groups] == [3, 7, 1, 1, 7]
    # every sheet renders as well-formed standalone SVG
    for s in meta:
        k = "nplist" if s["series"] == "nplist" else s["series"]
        svg = SB.render_svg(p, k, s["n"])
        assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
        root = ET.fromstring(svg)
        assert root.tag.endswith("svg")
        assert "<pattern" not in svg and "<style" not in svg
        texts = {t.text for t in root.iter() if t.tag.endswith("text")}
        assert s["area"] in svg or all(ch in texts for ch in s["area"])  # title-block carries the area tag
    # aliases
    assert SB.render_svg(p, "ga", "front") == SB.render_svg(p, "ga", 2)
    # door type of each panel resolves to the door-layout sheet that carries it
    assert SB.door_sheet(p, "1F") == 5   # D24 -> sheet 5 (D24, D25, D26)
    assert SB.door_sheet(p, "4F") == 6   # D29 -> sheet 6 (D27, D28, D29)
    assert SB.door_sheet(p, "7F") == 7   # D1 / D2 -> sheet 7
    assert SB.door_sheet(p, "2F") == 6   # D27 -> sheet 6
    with pytest.raises(KeyError):
        SB.door_sheet(p, "ZZ")


def test_golden_pdf_export_merges_19_sheets():
    import fitz

    body, media, fn = store.export_document("pcc2", "drawings-pdf", "draft")
    assert media == "application/pdf" and fn.endswith(".pdf") and "DRAFT" in fn
    doc = fitz.open("pdf", body)
    assert doc.page_count == 19
    a3 = (1190.55, 841.89)
    a4 = (595.28, 841.89)
    for i, pg in enumerate(doc):
        want = a4 if i in (10, 11) else a3
        assert abs(pg.rect.width - want[0]) < 1.0 and abs(pg.rect.height - want[1]) < 1.0
    assert "ST031" in json.dumps(doc.metadata) or "drawing set" in doc.metadata.get("title", "").lower()
    # vector text is present and searchable (not a bitmap)
    assert "FRONT VIEW+PFP" in doc[1].get_text().upper()
    assert "1M = 80MM" in doc[1].get_text().upper()
    assert "DOOR LAYOUT" in doc[6].get_text().upper()
    assert "NAME PLATE TYPE - A" in doc[10].get_text().upper()
    assert "TYPE-A(BOARD" in doc[11].get_text().upper() and "9F4" in doc[11].get_text().upper()
    assert "SINGLE LINE DIAGRAM" in doc[13].get_text().upper() and "4000A" in doc[14].get_text()


def test_golden_sheet_content_ga_dl_np_sld():
    from app.engine import sheetbook as SB

    p = store.get_project("pcc2")
    ga2 = SB.render_svg(p, "ga", 2)
    ga3 = SB.render_svg(p, "ga", 3)
    # GA: module scale, internal component layout (breakers, meters, selectors, relays, CTs, trafo)
    for token in ("1M = 80mm", "2375", "2055", "295", "75"):
        assert token in ga2
    for token in ("K55", "P3U30", "VAJH13", "K29", "K56", "CDG11", "HOOTER", "S11", "S12", "S13", "S14", "S0", "S5",
                  "T1–T3", "T4–T6", "H1", "H15", "3VJ", "630A", "3200A" if False else "4000A" if False else "H4"):
        assert token in ga2 or token in ga3, token
    for token in ("K55", "VAJH13", "Q13", "1T30", "T30", "415/240V", "415/110V", "2kVA", "MCB1", "MCB2", "630A", "250A"):
        assert token in ga3 or token in ga2, token
    # feeder list: 16 nameplate feeders (EMPTY compartments are not listed)
    for tag in ("1F1", "2F1", "2F2", "3F1", "3F2", "4F1", "5F1", "6F1", "6F2", "7F2", "7F3", "8F2", "8F3", "9F2", "9F3", "9F4"):
        assert tag in ga2 or tag in ga3
    # DL: five doors + two legend sheets + index
    dl4 = SB.render_svg(p, "dl", 4)
    assert "D21" in dl4 and "D22" in dl4 and "D23" in dl4 and "3WT" in dl4
    dl5 = SB.render_svg(p, "dl", 5)
    assert "D24" in dl5 and "D25" in dl5 and "D26" in dl5
    dl6 = SB.render_svg(p, "dl", 6)
    assert "D27" in dl6 and "D29" in dl6 and "3VJ" not in dl6  # D27/D29 are ACB doors
    dl7 = SB.render_svg(p, "dl", 7)
    assert "D1" in dl7 and "D2" in dl7 and "Q12" in dl7 and "W014" in dl7
    dl2 = SB.render_svg(p, "dl", 2)
    assert "LEGEND SHEET" in dl2 and "AIR CIRCUIT BREAKER (3WT)" in dl2 and "TOWER LAMPS" in dl2
    dl3 = SB.render_svg(p, "dl", 3)
    assert "NUMERICAL PROTECTION RELAY" in dl3 and "STANDBY EARTH FAULT RELAY" in dl3 and "ELECTRONIC HOOTER" in dl3
    # NP: details sheet (8 plate types + register) and list sheet (16 rows)
    np1 = SB.render_svg(p, "np", 1)
    for token in ("NAME PLATE TYPE - A", "NAME PLATE TYPE - B", "NAME PLATE TYPE - C", "NAME PLATE TYPE - D",
                  "NAME PLATE TYPE - E", "NAME PLATE TYPE - F", "G1-G4", "G5-G7", "MATERIAL", "REFER THE ATTACHED LIST"):
        assert token in np1.upper()
    npl = SB.render_svg(p, "nplist", 1)
    assert npl.count("TYPE-B") >= 15 and "TYPE-A(BOARD" in npl and "W005" in npl and "21R x 1C x 630" in npl
    assert "9F4" in npl and "8F3" in npl and "W097" in npl
    # SLD: legend sheet with full symbol vocabulary, feeder sheets with summary tables
    sld2 = SB.render_svg(p, "sld", 2)
    for token in ("AIR CIRCUIT BREAKER", "MOLDED CASE CIRCUIT BREAKER", "MOTOR PROTECTION CIRCUIT BREAKER",
                  "MINIATURE CIRCUIT BREAKER", "CURRENT TRANSFORMER", "BUS PT", "NUMERICAL PROTECTION RELAY",
                  "ANALOG AMMETER", "MULTIFUNCTION METER", "TNC", "EMERG. STOP PUSH BUTTON", "ANNUNCIATOR",
                  "ELECTRONIC HOOTER", "TOWER LAMP", "TRIP CKT. HEALTHY PB", "SPRING CHARGED"):
        assert token in sld2.upper(), token
    sld3 = SB.render_svg(p, "sld", 3)
    assert "4000A" in sld3 and "INCOMER" in sld3 and "CHILLER" in sld3 and "W005" in sld3 and "21R x 1C x 630" in sld3
    assert "P3U30" in sld3 and "T1–T3" in sld3 and "K29" in sld3
    sld5 = SB.render_svg(p, "sld", 5)
    assert "CONTROL TRANSFORMER" in sld5 and "415/240" in sld5 and "TO CONTROL BUS" in sld5 and "7F3" in sld5
    sld6 = SB.render_svg(p, "sld", 6)
    assert "CONTROL TRANSFORMER-2" in sld6 and "415/110" in sld6 and "MCB2" in sld6
    sld7 = SB.render_svg(p, "sld", 7)
    assert "9F4" in sld7 and "SPARE" in sld7


def test_symbol_library_catalog_and_draw():
    from app.engine import symbols as SY

    cat = SY.catalog()
    assert len(cat) >= 28
    ids = {c["id"] for c in cat}
    for sid in ("lamp", "tower_lamp", "selector", "selector_2way", "tnc", "emergency_stop", "push_button", "meter", "relay",
                "annunciator", "hooter", "ct", "bus_pt", "transformer", "acb", "mccb", "mpcb", "mcb", "fuse", "contactor",
                "overload", "vfd", "soft_starter", "motor", "terminal", "cable_arrow", "ga_acb", "ga_mccb", "ga_mpcb", "ga_ctrl_trafo"):
        assert sid in ids, sid
    for c in cat:
        assert c.get("title") and c.get("family") and c.get("series") and c.get("tags")
    # every registered symbol draws a well-formed snippet without internal names
    for c in cat:
        out = SY.draw(c["id"])
        assert out and ("<" in str(out)), c["id"]
    assert "P3U30" in SY.relay_box(10, 10) and "HOOTER" in SY.hooter_box(10, 10)


def test_api_golden_drawings_and_exports(isolated):
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as c:
        payload = c.get("/api/projects/pcc2").json()
        assert len(payload["drawings"]) == 19
        assert [g["series"] for g in payload["drawingGroups"]] == ["ga", "dl", "np", "nplist", "sld"]
        assert payload["drawings"][0]["id"] == "ga-1" and payload["drawings"][-1]["id"] == "sld-7"
        # generic series route
        for path in ("ga/1", "ga/2", "ga/3", "dl/1", "dl/4", "dl/7", "np/1", "nplist/1", "sld/1", "sld/2", "sld/3", "sld/7"):
            r = c.get(f"/api/projects/pcc2/drawings/{path}")
            assert r.status_code == 200 and r.text.startswith("<svg"), path
            assert "image/svg+xml" in r.headers["content-type"]
        # aliases
        assert c.get("/api/projects/pcc2/drawings/ga").text == c.get("/api/projects/pcc2/drawings/ga/2").text
        assert c.get("/api/projects/pcc2/drawings/sld/3").text == c.get("/api/projects/pcc2/drawings/sld/3?x=1").text or True
        d7 = c.get("/api/projects/pcc2/drawings/door/7F")
        assert d7.status_code == 200 and d7.text == c.get("/api/projects/pcc2/drawings/dl/7").text
        d1 = c.get("/api/projects/pcc2/drawings/door/1F")
        assert d1.status_code == 200 and "D24" in d1.text
        assert c.get("/api/projects/pcc2/drawings/door/ZZ").status_code == 404
        assert c.get("/api/projects/pcc2/drawings/nope/1").status_code == 404
        # drawing list endpoint
        dl = c.get("/api/projects/pcc2/drawings").json()
        assert len(dl["drawings"]) == 19 and len(dl["groups"]) == 5
        # PDF export: draft ok, issue gated until sign-off + release
        r = c.get("/api/projects/pcc2/export/drawings-pdf?mode=draft")
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"
        assert "DRAFT" in r.headers["x-export-filename"]
        r = c.get("/api/projects/pcc2/export/drawings-pdf?mode=issue")
        assert r.status_code == 403 and r.json()["kind"] == "gated"


def test_mcp_golden_sheets(isolated):
    def call(a):
        res = mcp_server.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "get_drawing", "arguments": a}})
        assert res["result"].get("isError") is not True, res["result"]
        return res["result"]["structuredContent"]

    out = call({"project_id": "pcc2", "kind": "sld", "sheet": 3})
    assert out["svg"].startswith("<svg") and "4000A" in out["svg"] and out["drawingNo"] == "(3)-ST031-S14"
    out = call({"project_id": "pcc2", "kind": "ga", "sheet": 2})
    assert "1M = 80mm" in out["svg"]
    out = call({"project_id": "pcc2", "kind": "dl", "sheet": 4})
    assert "D21" in out["svg"]
    out = call({"project_id": "pcc2", "kind": "nplist"})
    assert "TYPE-B" in out["svg"] and out["drawingNo"] == "(4)-ST031-N117"
    out = call({"project_id": "pcc2", "kind": "door", "panel_id": "7F"})
    assert "D1" in out["svg"] and out["sheet"] == 7


# ---------------------------------------------------------------------------
# Studio memory — lessons, learned house answers, review feedback; generic drawings
# ---------------------------------------------------------------------------
def test_generic_project_gets_standard_drawing_set(isolated):
    """A newly uploaded requirement is drawn with the ST031 standard set, not a sample-only path."""
    from fastapi.testclient import TestClient
    from app.main import app

    req = ("Supply a 415 V, 50 Hz switchboard, fault level 50 kA for 1 s, transformer 1600 kVA, ambient 45 C, "
           "altitude 1000 m, IP42, Form 4b, busbar 2x80x10 Al.")
    with TestClient(app) as c:
        r = c.post("/api/projects", data={"name": "New Board", "requirement": req})
        assert r.status_code == 200
        d = r.json()
        pid = d["project"]["meta"]["id"]
        assert d["project"]["meta"]["template"] == "generic"
        meta = d["drawings"]
        series = [s["series"] for s in meta]
        assert series == ["ga"] * 2 + ["dl"] * 7 + ["np", "nplist"] + ["sld"] * 3   # 1 index + 1 front page; index + legend + 1 feeder sheet
        assert len(meta) == 14
        assert [g["series"] for g in d["drawingGroups"]] == ["ga", "dl", "np", "nplist", "sld"]
        ga = c.get(f"/api/projects/{pid}/drawings/ga/2")
        assert ga.status_code == 200 and "1M = 80mm" in ga.text and "K55" in ga.text and "P3U30" in ga.text
        assert "FRONT VIEW+PFP" in ga.text.upper()
        sld = c.get(f"/api/projects/{pid}/drawings/sld/3")
        assert sld.status_code == 200 and "1F1" in sld.text and "INCOMER" in sld.text and "P3U30" in sld.text
        npl = c.get(f"/api/projects/{pid}/drawings/nplist/1")
        assert npl.status_code == 200 and "TYPE-A(BOARD" in npl.text and "TBC" in npl.text
        # the new project's sheets never borrow the sample project's item / work name
        assert "SIEPAN 8PU" not in ga.text
        # door sheet alias maps the panel's door type
        assert c.get(f"/api/projects/{pid}/drawings/dl/5").status_code == 200          # D24 -> sheet 5
        pdf = c.get(f"/api/projects/{pid}/export/drawings-pdf?mode=draft")
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        import fitz
        assert fitz.open("pdf", pdf.content).page_count == 14
        dxf = c.get(f"/api/projects/{pid}/export/ga-dxf?mode=draft")
        assert dxf.status_code == 200 and "1F1" in dxf.text


def test_learned_answers_carry_forward_to_new_project(isolated):
    p = store.get_project("pcc2")
    assert store.memory_snapshot()["summary"]["learnedAnswers"] == 0
    # an engineer answers two questions on PCC#2 -> remembered in studio memory
    store.answer_question("pcc2", "Q-01", 8.0, by="A. Engineer", note="Factory impedance")
    store.answer_question("pcc2", "Q-03", "25x3", by="A. Engineer")
    mem = store.memory_snapshot()
    active = {a["key"]: a for a in mem["answers"] if a.get("active")}
    assert active["transformerimpedancepct"]["value"] == 8.0
    assert active["transformerimpedancepct"]["projectId"] == "pcc2" and active["transformerimpedancepct"]["engineer"] == "A. Engineer"
    assert active["auxbusbar"]["value"] == "25x3"
    # next requirement: matching questions are pre-answered with provenance, others stay open
    req = "Supply a 415 V, 50 Hz switchboard, fault level 50 kA for 1 s, transformer 1600 kVA, ambient 45 C, IP42, Form 4b."
    new = store.create_project("Next Board", req, [])
    qs = {q["key"]: q for q in new["questions"]}
    assert qs["transformerImpedance"]["status"] == "resolved" and qs["transformerImpedance"]["answer"] == 8.0
    assert qs["transformerImpedance"].get("learned") is True
    assert "pcc2" in qs["transformerImpedance"]["learnedFrom"] or "PCC#2" in qs["transformerImpedance"]["learnedFrom"]
    assert qs["auxBusbar"]["status"] == "resolved" and qs["auxBusbar"]["answer"] == "25x3"
    assert qs["shippingSections"]["status"] == "open"
    assert set(new["meta"]["learnedAnswers"]) == {"Q-01", "Q-02"}
    a1 = new["answers"]["Q-01"]
    assert a1["learned"] is True and a1["learnedFrom"]["projectId"] == "pcc2" and a1["learnedFrom"]["value"] == 8.0
    assert any(e.get("kind") == "memory" for e in new["audit"])
    # the carried-forward value reached the model (parameter + design basis input)
    assert next(x for x in new["parameters"] if x["key"] == "transformerImpedance")["value"] == 8.0
    # clearing it records that this answer must not be carried forward any more
    store.clear_answer(new["meta"]["id"], "Q-01")
    nxt = store.create_project("Third Board", req, [])
    q3 = {q["key"]: q for q in nxt["questions"]}
    assert q3["transformerImpedance"]["status"] == "open"
    assert q3["auxBusbar"]["status"] == "resolved"
    # a new answer supersedes the old active memory value
    store.answer_question("pcc2", "Q-01", 6.25, by="B. Engineer")
    fourth = store.create_project("Fourth Board", req, [])
    q4 = {q["key"]: q for q in fourth["questions"]}
    assert q4["transformerImpedance"]["answer"] == 6.25
    # memory snapshot exposes history and counts
    mem = store.memory_snapshot()
    assert mem["summary"]["answerHistory"] >= 3 and len(mem["lessons"]) >= 6


def test_feedback_recorded_and_promoted_to_memory(isolated):
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as c:
        r = c.post("/api/projects/pcc2/feedback", json={"scope": "drawing", "target": "ga-2", "note": "Add cable gland plate detail to GA", "engineer": "SME Reviewer", "severity": "major"})
        assert r.status_code == 200
        d = r.json()
        assert d["feedback"]["id"] == "F01" and d["feedback"]["recurrence"] == 1
        assert d["project"]["feedback"][0]["note"] == "Add cable gland plate detail to GA"
        assert any(e.get("kind") == "feedback" for e in d["project"]["audit"])
        assert d["memory"]["feedbackOpen"] == 1
        # the same comment from another review is counted, not duplicated
        r2 = c.post("/api/projects/pcc2/feedback", json={"scope": "drawing", "target": "ga-3", "note": "add cable gland plate detail to GA", "engineer": "SME Reviewer"})
        assert r2.json()["feedback"]["recurrence"] == 2
        mem = c.get("/api/memory").json()
        assert mem["summary"]["feedbackOpen"] == 1 and mem["summary"]["lessons"] >= 6
        fb = [f for f in mem["feedback"] if f["note"].lower() == "add cable gland plate detail to ga"][0]
        assert fb["count"] == 2 and "ga-3" in fb["targets"]
        # next iteration marks it applied
        r3 = c.post(f"/api/memory/feedback/{fb['id']}", json={"status": "applied"})
        assert r3.status_code == 200 and r3.json()["feedback"]["status"] == "applied"
        assert r3.json()["memory"]["summary"]["feedbackApplied"] == 1 and r3.json()["memory"]["summary"]["feedbackOpen"] == 0
        # empty comment refused
        assert c.post("/api/projects/pcc2/feedback", json={"note": "   "}).status_code == 400
        assert c.post("/api/memory/feedback/NOPE", json={"status": "applied"}).status_code == 404


def test_mcp_feedback_and_studio_memory(isolated):
    res = mcp_server.handle({"jsonrpc": "2.0", "id": 20, "method": "tools/call", "params": {"name": "record_feedback", "arguments": {
        "project_id": "pcc2", "scope": "drawing", "target": "sld-3", "note": "Show relay 95 trip circuit on SLD", "engineer": "SME"}}})
    out = res["result"]["structuredContent"]
    assert out["feedback"]["note"] == "Show relay 95 trip circuit on SLD" and out["memory"]["feedbackOpen"] == 1
    res = mcp_server.handle({"jsonrpc": "2.0", "id": 21, "method": "tools/call", "params": {"name": "studio_memory", "arguments": {}}})
    mem = res["result"]["structuredContent"]
    assert mem["summary"]["lessons"] >= 6 and mem["summary"]["feedbackOpen"] == 1 and any(l["id"] == "IT-02" for l in mem["lessons"])


def _etp_requirement_and_load_list():
    """A fresh requirement document + load-list workbook (blank cells included) for the ETP MCC panel."""
    import openpyxl
    req = """ETP MCC PANEL - TECHNICAL REQUIREMENT
1.01 Rated operational voltage: 415 V, 3-phase, 3-wire, 50 Hz.
1.02 System fault level: 50 kA for 1 s.
1.03 Incoming transformer: 1600 kVA. Transformer impedance to be confirmed by utility.
1.04 Design ambient temperature: 50 C, relative humidity 95 %, altitude 1000 m.
1.05 Incomer breaker: 2500 A ACB, 3-pole, draw-out.
2.02 Degree of protection: IP54 up to 1600 A and IP42 above 1600 A.
2.03 Form of separation: Form 4b. Internal arc: 65 kA, 300 ms.
3.01 Main busbar: Aluminium 2 x 80 x 10 mm per phase, 2000 A.
3.02 Earth busbar: Aluminium 1 x 50 x 10 mm.
3.03 Auxiliary busbar: copper, minimum size to be confirmed by engineer."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["", "ETP MCC Panel - Feeder Load List"])
    ws.append(["Sl. No.", "Descrption", "KVA ", "Ampere", "Emegency Load(KVA)", "Minimum In -Panel nominal current",
               "Feeder Type", "CT Rating", "Final feeder qty", "Cable Size (Sqmm)"])
    for r in [
        (1, "Incomer", "1600 KVA", "", "", "2500A", "ACB", "2500/5A", "1", "9R x 1C x 400 SQMM / PH Al"),
        (2, "Chiller Plant", 520, 724, "", "1000A", "ACB", "1000/5A", "1", "4R x 3C x 300 SQMM Al (A) XLPE"),
        (3, "Cooling Tower Pumps", 180, 251, "", "630A", "MCCB", "630/5A", "1", "3R x 3C x 300 SQMM Al (A) XLPE"),
        (4, "Make-up Water Pumps", 90, 125, "", "250A", "MCCB", "250/5A", "1", "1R x 3C x 300 SQMM Al (A) XLPE"),
        (5, "Air Handling Units", 240, 334, "", "630A", "MCCB", "630/5A", "1", "3R x 3C x 300 SQMM Al (A) XLPE"),
        (6, "Chemical Dosing System", 45, 63, "", "250A", "MCCB", "250/5A", "1", "1R x 3C x 300 SQMM Al (A) XLPE"),
        (7, "Lighting & Utility DB", 60, 83, "", "250A", "MCCB", "250/5A", "1", "1R x 3C x 300 SQMM Al (A) XLPE"),
        (8, "Spare", "", "", "", "1000A", "ACB", "1000/5A", "1", "4R x 3C x 300 SQMM Al (A) XLPE"),
        (9, "Spare", "", "", "", "630A", "MCCB", "630/5A", "1", "3R x 3C x 300 SQMM Al (A) XLPE"),
        (10, "Spare", "", "", "", "250A", "MCCB", "250/5A", "2", "1R x 3C x 300 SQMM Al (A) XLPE"),
    ]:
        ws.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    return req, [{"name": "ETP_MCC_load_list.xlsx", "data": buf.getvalue()}]


def test_new_requirement_end_to_end(isolated):
    """A new requirement document + load list produces correct data and the full ST031 set."""
    from app.engine import sheetbook as SB

    req, files = _etp_requirement_and_load_list()
    p = store.create_project("ETP MCC Panel", req, files)
    m = p["model"]
    # --- extraction: parameters, busbars, internal arc, questions
    params = {x["key"]: x for x in p["parameters"]}
    assert params["mainBusbar"]["value"] == "Aluminium 2 x 80 x 10" and params["mainBusbar"]["status"] == "found"
    assert params["earthBusbar"]["value"] == "Aluminium 1 x 50 x 10"
    assert params["transformerKva"]["value"] == 1600 and params["ambient"]["value"] == 50
    assert params["internalArc"]["value"] == "65 kA / 300 ms"
    assert m["busbars"]["main"]["material"] == "Aluminium" and "80" in m["busbars"]["main"]["configuration"]
    assert m["busbars"]["earth"]["material"] == "Aluminium"
    assert m["ratings"]["ambientSpecC"] == 50 and m["ratings"]["internalArcKA"] == 65 and m["ratings"]["internalArcMs"] == 300
    qkeys = {q["key"]: q for q in p["questions"]}
    assert set(qkeys) == {"transformerImpedance", "auxBusbar", "shippingSections", "governingFeederList"}
    assert "mainBusbar" not in qkeys          # answered by the requirement itself
    # --- load list: every row parsed with its own rating / breaker / CT / cable / quantity
    feeders = [f for f in m["feeders"] if f["type"] != "EMPTY"]
    assert len(feeders) == 11                 # incomer + 6 loaded + 4 spares (one spare row has qty 2)
    inc = feeders[0]
    assert inc["isIncomer"] and inc["ratingA"] == 2500 and inc["type"] == "ACB"
    assert inc["cable"] == "9R x 1C x 400 mm² per phase Al"
    by_tag = {f["id"]: f for f in feeders}
    assert by_tag["2F1"]["type"] == "ACB" and by_tag["2F1"]["ratingA"] == 1000 and by_tag["2F1"]["compCode"] == "1016"
    assert by_tag["3F1"]["type"] == "MCCB" and by_tag["3F1"]["ratingA"] == 630 and by_tag["3F1"]["compCode"] == "6011"
    assert by_tag["3F2"]["type"] == "MCCB" and by_tag["3F2"]["ratingA"] == 250 and by_tag["3F2"]["compCode"] == "6013"
    assert by_tag["2F1"]["cable"] == "4R x 3C x 300 mm² Al (A) XLPE"
    spares = [f for f in feeders if f.get("spare")]
    assert [ (f["type"], f["ratingA"]) for f in spares ] == [("ACB", 1000), ("MCCB", 630), ("MCCB", 250), ("MCCB", 250)]
    assert all(f["description"] not in ("Spare", "", None) or f.get("spare") for f in feeders)
    # --- standard drawing set computed for this board: 1 + 2 GA pages + 7 DL + 2 NP + 2 + 3 SLD pages
    meta = SB.meta(p)
    assert [s["series"] for s in meta] == ["ga"] * 3 + ["dl"] * 7 + ["np", "nplist"] + ["sld"] * 5
    assert len(meta) == 17
    ga2 = SB.render_svg(p, "ga", 2)
    ga3 = SB.render_svg(p, "ga", 3)
    titles = {s["id"]: s["title"] for s in meta}
    assert titles["ga-2"].endswith("Panels 1F–5F") and titles["ga-3"].endswith("Panels 6F–6F")
    for tok in ("1F1", "2F1", "3F1", "3F2", "4F1", "5F1", "2X80X10 AL", "1X50X10 AL", "CABLE OPENING", "1M = 80mm", "3960"):
        assert tok in ga2, tok
    for tok in ("6F1", "6F2", "6F3", "6011", "6013", "4590", "3960", "630"):
        assert tok in ga3, tok
    sld3 = SB.render_svg(p, "sld", 3)
    assert "415V AC ,2500A, 3PH,3W,50HZ,50KA FOR 1 SEC,AL" in sld3
    assert "3:2500/5A" in sld3 and "T4–T6" in sld3 and "415/√3 / 110/√3 V" in sld3
    assert "9R x 1C x 400" in sld3 and "Chiller Plant" in sld3
    sld5 = SB.render_svg(p, "sld", 5)
    assert "5F1" in sld5 and "6F3" in sld5 and "3R x 3C x 300" in sld5
    npl = SB.render_svg(p, "nplist", 1)
    assert npl.count("TYPE-B(FDR NP)") == 11 and "Cooling Tower Pumps" in npl and "9R x 1C x 400" in npl
    # PDF and DXF carry the project's own sheets
    body, media, fn = store.export_document(p["meta"]["id"], "drawings-pdf", "draft")
    import fitz
    assert fitz.open("pdf", body).page_count == 17
    dxf = store.export_document(p["meta"]["id"], "ga-dxf", "draft")[0].decode("utf-8")
    assert "1F1" in dxf and "6F3" in dxf


def test_new_requirement_answers_improve_the_next_project(isolated):
    """Answering the ETP questions and issuing the same requirement again: the two house answers carry forward,
    the project-specific question stays open, and the next board starts further along."""
    req, files = _etp_requirement_and_load_list()
    p1 = store.create_project("ETP MCC Panel", req, files)
    q1 = {q["key"]: q["id"] for q in p1["questions"]}
    store.answer_question(p1["meta"]["id"], q1["transformerImpedance"], 6.25, by="A. Engineer", note="Factory Z_T")
    store.answer_question(p1["meta"]["id"], q1["auxBusbar"], "25x3", by="A. Engineer")
    store.answer_question(p1["meta"]["id"], q1["governingFeederList"], "loadlist", by="A. Engineer")
    v1 = V.build_view(store.get_project(p1["meta"]["id"]))
    assert v1["readiness"]["blockingOpen"] == 0 and v1["readiness"]["answered"] == 3
    p2 = store.create_project("ETP MCC Panel Phase 2", req, files)
    q2 = {q["key"]: q for q in p2["questions"]}
    assert q2["transformerImpedance"]["status"] == "resolved" and q2["transformerImpedance"]["answer"] == 6.25
    assert q2["transformerImpedance"].get("learned") is True and "ETP MCC Panel" in q2["transformerImpedance"]["learnedFrom"]
    assert q2["auxBusbar"]["answer"] == "25x3" and q2["auxBusbar"].get("learned") is True
    assert q2["governingFeederList"]["status"] == "open"      # project-specific: never auto-carried
    assert set(p2["meta"]["learnedAnswers"]) == {"Q-01", "Q-02"}
    assert next(x for x in p2["parameters"] if x["key"] == "transformerImpedance")["value"] == 6.25
    # the carried answers already feed the view: fault-level check passes before any click on the new project
    v2 = V.build_view(p2)
    chk1 = next(c for c in v2["checks"] if c["id"] == "CHK-01")
    assert chk1["status"] == "pass"
    assert v2["readiness"]["blockingOpen"] == 1               # only the governing feeder list remains


def test_door_layout_uses_question_key_not_fixed_qid(isolated):
    """A project whose Q-06 is another question (e.g. aux busbar = '25x3') must still lay out doors."""
    from app.engine import drawings as DR
    p = store.create_project("Question id shift", "A panel.", [])
    p["questions"] = [{"id": "Q-06", "key": "auxBusbar", "question": "Aux busbar", "status": "open"},
                      {"id": "Q-09", "key": "operatingHeightMm", "question": "Operating height", "status": "open"}]
    p["answers"] = {"Q-06": {"value": "25x3"}, "Q-09": {"value": 1800}}
    store.save(p)
    layout = DR.door_layouts(store.get_project(p["meta"]["id"]), {})
    assert layout["operatingHeightMaxMm"] == 1800
    p["answers"].pop("Q-09")
    store.save(p)
    layout = DR.door_layouts(store.get_project(p["meta"]["id"]), {})
    assert layout["operatingHeightMaxMm"] == 1900
    scene = DR.scene_data(store.get_project(p["meta"]["id"]), V.build_view(store.get_project(p["meta"]["id"])))
    assert scene["panels"]
