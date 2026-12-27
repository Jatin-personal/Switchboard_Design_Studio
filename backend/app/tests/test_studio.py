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
                      ("questions", "csv"), ("review", "html"), ("json", "json"), ("ga-dxf", "dxf"), ("sld-dxf", "dxf")]:
        body, media, fn = store.export_document("pcc2", kind, "draft")
        assert fn.endswith("." + ext) and "DRAFT" in fn and len(body) > 50
    dxf = store.export_document("pcc2", "ga-dxf", "draft")[0].decode("utf-8")
    assert "SECTION" in dxf and "PANEL 1F" in dxf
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
    for kind in ("spec", "compliance", "bom", "nameplates", "parameters", "questions", "review", "json", "ga-dxf", "sld-dxf"):
        body, _, _ = store.export_document("pcc2", kind, "draft")
        texts[kind] = body.decode("utf-8", errors="ignore")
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
        assert "calc_fault_level" in names and "export_document" in names and len(names) == 9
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
