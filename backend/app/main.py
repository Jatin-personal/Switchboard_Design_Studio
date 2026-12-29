"""Switchboard Design Studio — FastAPI application.

Serves the JSON API, generated drawings/documents and (locally) the built React
frontend. On Vercel it runs as the `api` service behind the `/api/*` rewrite and
the frontend is served by the `web` service.

Run locally from the repository root:

    .venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000
"""
from __future__ import annotations

import hmac
import json
import os
import pathlib
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from . import mcp_server as MCP
from . import store
from .engine import calculations as C
from .engine import documents as DOC
from .engine import drawings as DR
from .engine import sheetbook as SB
from .engine import view as V

ROOT = pathlib.Path(__file__).resolve().parent.parent  # backend/
REPO_ROOT = ROOT.parent
WEB_DIST = REPO_ROOT / "web" / "dist"

# Interactive API docs are disabled: the HTTP surface is intentionally minimal.
app = FastAPI(title="Switchboard Design Studio", version="0.1.0",
              docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

MAX_UPLOAD_BYTES = 25 * 1024 * 1024


@app.on_event("startup")
def _startup():
    store.ensure_seed()


def err(status: int, message: str, kind: str = "error"):
    return JSONResponse({"error": message, "kind": kind}, status_code=status)


def _full(pid: str) -> Dict[str, Any]:
    project = store.get_project(pid)
    view = V.build_view(project)
    return {"project": project, "view": view, "drawings": SB.meta(project), "drawingGroups": SB.groups(project)}


def _catch(fn):
    try:
        return fn()
    except store.RuleError as e:
        return err(409, str(e), "refused")
    except PermissionError as e:
        return err(403, str(e), "gated")
    except KeyError as e:
        return err(404, str(e.args[0] if e.args else "Not found"), "notfound")
    except ValueError as e:
        return err(400, str(e), "validation")


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------
@app.get("/api/projects")
def api_projects():
    return {"projects": store.list_projects()}


@app.post("/api/projects")
async def api_create_project(name: str = Form(""), requirement: str = Form(""), files: List[UploadFile] = File(default=[])):
    loaded = []
    for f in files or []:
        data = await f.read()
        if not data:
            continue
        if len(data) > MAX_UPLOAD_BYTES:
            return err(400, f"{f.filename} is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.", "validation")
        loaded.append({"name": f.filename or "upload", "data": data})

    def run():
        p = store.create_project(name, requirement, loaded)
        return {"id": p["meta"]["id"], **_full(p["meta"]["id"])}

    return _catch(run)


@app.get("/api/projects/{pid}")
def api_project(pid: str):
    return _catch(lambda: _full(pid))


@app.post("/api/projects/{pid}/reset")
def api_reset(pid: str):
    def run():
        store.reset_project(pid)
        return _full(pid)
    return _catch(run)


@app.get("/api/projects/{pid}/scene")
def api_scene(pid: str):
    def run():
        project = store.get_project(pid)
        view = V.build_view(project)
        return DR.scene_data(project, view)
    return _catch(run)


# ---------------------------------------------------------------------------
# Questions, basis, sign-off, issue
# ---------------------------------------------------------------------------
@app.post("/api/projects/{pid}/questions/{qid}/answer")
async def api_answer(pid: str, qid: str, request: Request):
    body = await request.json()

    def run():
        store.answer_question(pid, qid, body.get("value"), by=body.get("by") or "Engineer", note=body.get("note") or "")
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/questions/{qid}/clear")
def api_clear_answer(pid: str):
    def run():
        store.clear_answer(pid, qid)
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/basis/confirm")
async def api_confirm_basis(pid: str, request: Request):
    body = await request.json()

    def run():
        store.confirm_basis(pid, body.get("by"), body.get("role"))
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/basis/reopen")
async def api_reopen_basis(pid: str, request: Request):
    body = await request.json()

    def run():
        store.reopen_basis(pid, by=body.get("by") or "Engineer", reason=body.get("reason") or "")
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/signoff")
async def api_signoff(pid: str, request: Request):
    body = await request.json()

    def run():
        store.signoff(pid, body.get("name"), body.get("role"), note=body.get("note") or "",
                      acknowledge_deviations=bool(body.get("acknowledge")))
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/signoff/withdraw")
async def api_withdraw(pid: str, request: Request):
    body = await request.json()

    def run():
        store.withdraw_signoff(pid, by=body.get("by") or "Engineer", reason=body.get("reason") or "")
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/issue")
async def api_issue(pid: str, request: Request):
    body = await request.json()

    def run():
        store.issue(pid, by=body.get("by"))
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/withdraw-issue")
async def api_withdraw_issue(pid: str):
    def run():
        project = store.get_project(pid)
        project["meta"]["issued"] = False
        project["meta"].pop("issuedAt", None)
        if project["signoff"].get("status") == "signed":
            project["meta"]["status"] = "signed"
        store._audit(project, "Engineer", "issue", "Client issue withdrawn", "Document set returned to draft pending re-release.")
        store.save(project)
        return _full(pid)
    return _catch(run)


# ---------------------------------------------------------------------------
# Review feedback & studio memory (lessons, learned house answers, comments)
# ---------------------------------------------------------------------------
@app.post("/api/projects/{pid}/feedback")
async def api_feedback(pid: str, request: Request):
    body = await request.json()

    def run():
        project, item = store.record_feedback(pid, body, by=body.get("engineer") or body.get("by"))
        out = _full(pid)
        out["detail"] = f"Review comment {item['id']} recorded in studio memory" + (f" (seen {item['recurrence']}x)" if (item.get("recurrence") or 1) > 1 else "")
        out["feedback"] = item
        out["memory"] = store.memory_snapshot()["summary"]
        return out
    return _catch(run)


@app.get("/api/memory")
def api_memory():
    def run():
        return store.memory_snapshot()
    return _catch(run)


@app.post("/api/memory/feedback/{entry_id}")
async def api_memory_feedback(entry_id: str, request: Request):
    body = await request.json()

    def run():
        entry = store.update_feedback_status(entry_id, str(body.get("status") or "open"))
        return {"feedback": entry, "memory": store.memory_snapshot()}
    return _catch(run)


@app.post("/api/memory/answers/{entry_id}/forget")
def api_memory_forget(entry_id: str):
    def run():
        return store.forget_memory_answer(entry_id)
    return _catch(run)


# ---------------------------------------------------------------------------
# Levers and model actions
# ---------------------------------------------------------------------------
@app.post("/api/projects/{pid}/levers/{key}")
async def api_lever(pid: str, key: str, request: Request):
    body = await request.json()

    def run():
        store.set_lever(pid, key, body.get("value"), by=body.get("by") or "Engineer")
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/levers")
async def api_levers(pid: str, request: Request):
    body = await request.json()

    def run():
        for k, v in (body.get("levers") or {}).items():
            store.set_lever(pid, k, v, by=body.get("by") or "Engineer")
        return _full(pid)
    return _catch(run)


@app.post("/api/projects/{pid}/model/action")
async def api_model_action(pid: str, request: Request):
    body = await request.json()
    by = body.get("by") or "Engineer"

    def run():
        res = store.apply_model_action(pid, body, by=by)
        return {"detail": res["detail"], **_full(pid)}
    return _catch(run)


# ---------------------------------------------------------------------------
# Drawings (SVG) — unified sheet book: ga | dl | np | nplist | sld
# ---------------------------------------------------------------------------
def _svg_response(project, kind, key):
    svg = SB.render_svg(project, kind, key)
    return Response(svg, media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


@app.get("/api/projects/{pid}/drawings/ga")
def api_ga(pid: str, sheet: Optional[str] = None):
    """GA front view (alias for the second sheet of the GA series: /drawings/ga/2)."""
    def run():
        return _svg_response(store.get_project(pid), "ga", sheet if sheet is not None else "front")
    return _catch(run)


@app.get("/api/projects/{pid}/drawings/door/{panel_id}")
def api_door(pid: str, panel_id: str):
    """Door layout sheet carrying the panel's door type (alias for /drawings/dl/{n})."""
    def run():
        return _svg_response(store.get_project(pid), "door", panel_id)
    return _catch(run)


@app.get("/api/projects/{pid}/drawings/sld/{sheet}")
def api_sld(pid: str, sheet: str):
    def run():
        return _svg_response(store.get_project(pid), "sld", sheet)
    return _catch(run)


@app.get("/api/projects/{pid}/drawings/{kind}/{key}")
def api_drawing(pid: str, kind: str, key: str):
    """Any sheet of the drawing set: series in ga | dl | np | nplist | sld, sheet number (or panel id for door)."""
    def run():
        if kind not in ("ga", "dl", "np", "nplist", "sld"):
            raise KeyError(f"Unknown drawing series '{kind}'")
        return _svg_response(store.get_project(pid), kind, key)
    return _catch(run)


@app.get("/api/projects/{pid}/drawings")
def api_drawings(pid: str):
    def run():
        project = store.get_project(pid)
        return {"drawings": SB.meta(project), "groups": SB.groups(project)}
    return _catch(run)


# ---------------------------------------------------------------------------
# Documents / exports
# ---------------------------------------------------------------------------
@app.get("/api/projects/{pid}/documents/spec")
def api_spec_text(pid: str, issued: bool = False):
    def run():
        project = store.get_project(pid)
        view = V.build_view(project)
        ok = issued and project["meta"].get("issued") and project["signoff"].get("status") == "signed"
        return PlainTextResponse(DOC.technical_spec(project, view, issued=bool(ok)))
    return _catch(run)


@app.get("/api/projects/{pid}/documents/review")
def api_review(pid: str, issued: bool = False):
    def run():
        project = store.get_project(pid)
        view = V.build_view(project)
        ok = issued and project["meta"].get("issued") and project["signoff"].get("status") == "signed"
        return HTMLResponse(DOC.review_sheet_html(project, view, issued=bool(ok)))
    return _catch(run)


EXPORT_KINDS = {"spec", "compliance", "bom", "nameplates", "parameters", "questions", "review", "json", "ga-dxf", "sld-dxf", "drawings-pdf"}


@app.get("/api/projects/{pid}/export/{kind}")
def api_export(pid: str, kind: str, mode: str = "draft"):
    def run():
        if kind not in EXPORT_KINDS:
            raise KeyError(f"Unknown export kind '{kind}'")
        body, media, filename = store.export_document(pid, kind, mode)
        headers = {"Content-Disposition": f'attachment; filename="{filename}"', "X-Export-Filename": filename}
        return Response(body, media_type=media, headers=headers)
    return _catch(run)


# ---------------------------------------------------------------------------
# Optional assistant endpoint (uses ANTHROPIC_API_KEY when present; otherwise
# returns a deterministic "not configured" explanation — no fabricated answer)
# ---------------------------------------------------------------------------
@app.post("/api/projects/{pid}/assistant")
async def api_assistant(pid: str, request: Request):
    body = await request.json()
    question = (body.get("question") or "").strip()

    def run():
        import os
        if not question:
            raise ValueError("Ask a question.")
        project = store.get_project(pid)
        view = V.build_view(project)
        if not os.environ.get("ANTHROPIC_API_KEY"):
            return {"configured": False, "answer": None,
                    "note": "The AI assistant is not configured in this environment (ANTHROPIC_API_KEY is not set). "
                            "Everything else in the studio runs on deterministic rules and calculations; "
                            "use the Questions, Checks and Calculations sections to see what the engine derived and from which source."}
        from .engine.extraction import ai_extract
        q = next((x for x in view["questions"] if question.lower() in (x.get("title", "") + " " + x.get("question", "")).lower()), None)
        return {"configured": True, "answer": None, "note": "AI question answering is limited in this prototype: use the extraction pipeline for documents."}
    return _catch(run)


# ---------------------------------------------------------------------------
# Remote tool endpoint — JSON-RPC 2.0 over HTTP (same tool surface as the
# stdio MCP server). Works identically locally and on the hosted deployment:
# POST /api/mcp. Set MCP_ACCESS_KEY to require "Authorization: Bearer <key>"
# (or "x-mcp-key"); when unset the endpoint is open but unlisted.
# ---------------------------------------------------------------------------
def _mcp_authorized(request: Request) -> bool:
    key = os.environ.get("MCP_ACCESS_KEY")
    if not key:
        return True
    auth = request.headers.get("authorization") or ""
    supplied = auth[7:].strip() if auth.lower().startswith("bearer ") else (request.headers.get("x-mcp-key") or "")
    return hmac.compare_digest(supplied, key)


@app.post("/api/mcp")
async def api_mcp(request: Request):
    if not _mcp_authorized(request):
        return err(401, "Unauthorized", "unauthorized")
    try:
        body = json.loads((await request.body()).decode("utf-8") or "null")
    except Exception:
        return JSONResponse(MCP._error(None, -32700, "Parse error"), status_code=400)
    if isinstance(body, list):
        if not body:
            return JSONResponse(MCP._error(None, -32600, "Invalid Request"), status_code=400)
        out = [r for r in (MCP.handle(item) for item in body if isinstance(item, dict)) if r is not None]
        return JSONResponse(out) if out else Response(status_code=202)
    if not isinstance(body, dict):
        return JSONResponse(MCP._error(None, -32600, "Invalid Request"), status_code=400)
    resp = MCP.handle(body)
    if resp is None:
        return Response(status_code=202)
    return JSONResponse(resp)


# ---------------------------------------------------------------------------
# Health & frontend
# ---------------------------------------------------------------------------
@app.get("/api/health")
def api_health():
    return {"ok": True, "name": "Switchboard Design Studio", "projects": len(store.list_projects())}


if WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return err(404, "Not found", "notfound")
        target = WEB_DIST / full_path
        if full_path and target.exists() and target.is_file():
            return Response(target.read_bytes())
        return HTMLResponse((WEB_DIST / "index.html").read_text())
else:
    @app.get("/")
    def root_placeholder():
        return HTMLResponse("<h1>Switchboard Design Studio</h1><p>Backend is running. Build the frontend with "
                            "<code>cd web && npm install && npm run build</code> to serve the full app here.</p>")
