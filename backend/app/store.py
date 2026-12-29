"""Project store and controlled mutations.

Everything the user can change goes through this module so that audit entries,
revision bumps and sign-off invalidation are applied consistently.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import re
import threading
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from .engine import calculations as C
from .engine import documents as DOC
from .engine import drawings as DR
from .engine import dxf_export as DXF
from .engine import extraction as EX
from .engine import knowledge as K
from .engine import view as V

ROOT = pathlib.Path(__file__).resolve().parent.parent  # backend/
# Local development stores projects as JSON files under backend/data/projects.
# On a serverless host (VERCEL=1) the bundle is read-only, so state falls back to
# /tmp unless a hosted Redis-compatible KV store is configured through env vars
# (see _kv_config).  Tests monkeypatch DATA directly.
if os.environ.get("SDS_DATA_DIR"):
    DATA = pathlib.Path(os.environ["SDS_DATA_DIR"])
elif os.environ.get("VERCEL"):
    DATA = pathlib.Path("/tmp/sds-data/projects")
else:
    DATA = ROOT / "data" / "projects"
SEED_PATH = ROOT / "app" / "seed_data" / "pcc2.json"
SEED_PID = "pcc2"
KV_PREFIX = "sds:"
KV_INDEX_KEY = "sds:names"

_LOCK = threading.RLock()

ACB_RATINGS = [800, 1000, 1250, 1600, 2000]
MCCB_RATINGS = [250, 630]
ACB_MODULES = {4000: 22, 2000: 22, 1600: 12, 1250: 10, 1000: 12, 800: 10}
MCCB_MODULES = {630: 8, 250: 5}
ACB_COMP = {4000: "1002", 2000: "1021", 1600: "1020", 1250: "1018", 1000: "1016", 800: "1014"}
MCCB_COMP = {630: "6011", 250: "6013"}
CABLES = {4000: "21R × 1C × 630 mm² Al (7R per phase)", 2000: "7R × 3C × 300 mm² Al", 1600: "6R × 3C × 300 mm² Al",
          1250: "5R × 3C × 300 mm² Al", 1000: "4R × 3C × 300 mm² Al", 800: "3R × 3C × 300 mm² Al",
          630: "3R × 3C × 300 mm² Al", 250: "1R × 3C × 300 mm² Al"}

LEVER_RANGES = {"ambientC": (20, 60), "loadingPct": (25, 150), "altitudeM": (0, 4000), "clearingTimeS": (0.04, 1.0),
                "workingDistanceMm": (300, 1500)}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _audit(project, actor, kind, action, detail=""):
    n = len(project.get("audit", [])) + 1
    project.setdefault("audit", []).insert(0, {"id": f"A{n:03d}", "at": now_iso(), "actor": actor, "kind": kind,
                                               "action": action, "detail": detail})


def normalize(project):
    project.setdefault("answers", {})
    project.setdefault("levers", {})
    project.setdefault("signoff", {"status": "pending", "by": None, "role": None, "at": None, "note": ""})
    project.setdefault("revisions", [])
    project.setdefault("audit", [])
    meta = project.setdefault("meta", {})
    meta.setdefault("designBasis", {"confirmed": False})
    meta.setdefault("issued", False)
    meta.setdefault("revision", "R0")
    meta.setdefault("provisional", False)
    meta.setdefault("template", "pcc2" if project.get("complianceBase") else "generic")
    for f in project.get("model", {}).get("feeders", []):
        f.setdefault("added", False)
    return project


def _next_revision(rev):
    m = re.match(r"R(\d+)", str(rev or "R0"))
    nxt = (int(m.group(1)) + 1) if m else 1
    return f"R{nxt}"


def _bump_revision(project, actor, note):
    meta = project["meta"]
    old = meta.get("revision", "R0")
    new = _next_revision(old)
    meta["revision"] = new
    project["revisions"].append({"rev": new, "at": now_iso(), "actor": actor, "note": note})
    meta["updatedAt"] = now_iso()
    _audit(project, actor, "revision", f"Revision {old} → {new}", note)
    return new


def _invalidate_signoff(project, reason):
    so = project.get("signoff", {})
    meta = project["meta"]
    if so.get("status") == "signed" or meta.get("issued"):
        signed_rev = so.get("revision")
        project["signoff"] = {"status": "pending", "by": None, "role": None, "at": None, "note": ""}
        meta["issued"] = False
        meta.pop("issuedAt", None)
        meta["status"] = "draft"
        _audit(project, "System", "invalidated", "Engineer sign-off invalidated", reason)
        # open a new draft revision for the post-sign-off state, unless the change
        # that called us has already bumped it
        if signed_rev is not None and meta.get("revision") == signed_rev:
            _bump_revision(project, "System", f"Draft revision opened after sign-off invalidation — {reason}")


# ---------------------------------------------------------------------------
# Storage backends
#   - filesystem (default, local dev + tests): DATA is read at call time so tests
#     can monkeypatch it
#   - Redis-compatible REST KV (hosted / serverless): Upstash / Vercel KV env vars
#     KV_REST_API_URL + KV_REST_API_TOKEN, UPSTASH_REDIS_REST_URL +
#     UPSTASH_REDIS_REST_TOKEN, or SDS_KV_URL + SDS_KV_TOKEN
# ---------------------------------------------------------------------------
def _kv_config():
    for url_var, token_var in (("KV_REST_API_URL", "KV_REST_API_TOKEN"),
                               ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN"),
                               ("SDS_KV_URL", "SDS_KV_TOKEN")):
        url, token = os.environ.get(url_var), os.environ.get(token_var)
        if url and token:
            return url.rstrip("/"), token
    return None


def _kv_call(method, *parts, body=None):
    base, token = _kv_config()
    path = "/".join(urllib.parse.quote(str(p), safe="") for p in parts)
    req = urllib.request.Request(f"{base}/{path}", data=body, method=method,
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8") or "{}")
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(f"Project store error: {data['error']}")
    return data.get("result") if isinstance(data, dict) else data


def _read_raw(name):
    if _kv_config():
        val = _kv_call("GET", "get", KV_PREFIX + name)
        return val if isinstance(val, str) else None
    p = DATA / name
    return p.read_text() if p.exists() else None


def _write_raw(name, text):
    if _kv_config():
        _kv_call("POST", "set", KV_PREFIX + name, body=text.encode("utf-8"))
        _kv_call("POST", "sadd", KV_INDEX_KEY, name)
        return
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(text)


def _exists(name):
    if _kv_config():
        return _read_raw(name) is not None
    return (DATA / name).exists()


def _names():
    if _kv_config():
        names = _kv_call("GET", "smembers", KV_INDEX_KEY) or []
        return sorted(n for n in names if isinstance(n, str))
    if not DATA.exists():
        return []
    return sorted(p.name for p in DATA.glob("*.json"))


# ---------------------------------------------------------------------------
# Load / save
# ---------------------------------------------------------------------------
def load_seed():
    return normalize(json.loads(SEED_PATH.read_text()))


def save(project):
    project["meta"]["updatedAt"] = now_iso()
    _write_raw(f"{project['meta']['id']}.json", json.dumps(project, indent=1, ensure_ascii=False))


def _load_file(pid):
    raw = _read_raw(f"{pid}.json")
    if raw is None:
        return None
    return normalize(json.loads(raw))


def ensure_seed():
    if not _exists(f"{SEED_PID}.json"):
        seed = load_seed()
        save(seed)
        if not _exists(f"{SEED_PID}.baseline.json"):
            _write_raw(f"{SEED_PID}.baseline.json", json.dumps(seed, indent=1, ensure_ascii=False))


def get_project(pid):
    with _LOCK:
        ensure_seed()
        project = _load_file(pid)
        if project is None:
            raise KeyError(f"Project '{pid}' not found")
        return project


def list_projects():
    with _LOCK:
        ensure_seed()
        out = []
        for name in _names():
            if not name.endswith(".json") or name.endswith(".baseline.json"):
                continue
            try:
                raw = _read_raw(name)
                if raw is None:
                    continue
                p = normalize(json.loads(raw))
            except Exception:
                continue
            v = V.build_view(p)
            out.append({"id": p["meta"]["id"], "name": p["meta"]["name"], "client": p["meta"]["client"],
                        "revision": p["meta"].get("revision"), "status": p["signoff"].get("status"),
                        "provisional": bool(p["meta"].get("provisional")), "updatedAt": p["meta"].get("updatedAt"),
                        "readiness": v["readiness"], "hasCompliance": len(p.get("complianceBase", [])) > 0})
        out.sort(key=lambda x: (x["id"] != SEED_PID, x["name"]))
        return out


# ---------------------------------------------------------------------------
# Create / reset
# ---------------------------------------------------------------------------
def create_project(name, requirement, files):
    name = (name or "").strip() or "Untitled switchboard"
    requirement = (requirement or "").strip()
    if not requirement and not files:
        raise ValueError("Type a requirement or upload at least one document.")
    with _LOCK:
        ext = EX.extract_from_uploads(files, requirement)
        project = EX.build_project_from_extraction(ext, name, requirement)
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "project"
        pid = base
        n = 2
        while _exists(f"{pid}.json"):
            pid = f"{base}-{n}"
            n += 1
        project["meta"]["id"] = pid
        project["meta"]["template"] = "generic"
        project["model"]["id"] = pid
        project["feedback"] = []
        normalize(project)
        applied = _apply_learned_answers(project)
        if applied:
            project["meta"]["learnedAnswers"] = applied
        save(project)
        _write_raw(f"{pid}.baseline.json", json.dumps(project, indent=1, ensure_ascii=False))
        return project


def reset_project(pid):
    with _LOCK:
        project = get_project(pid)
        raw_baseline = _read_raw(f"{pid}.baseline.json")
        if raw_baseline is not None:
            baseline = normalize(json.loads(raw_baseline))
        else:
            baseline = load_seed()
        keep_audit = project.get("audit", [])
        for key in ("model", "bom", "answers", "levers", "questions", "parameters", "conflicts", "checklist"):
            project[key] = copy.deepcopy(baseline[key])
        project["meta"]["revision"] = "R0"
        project["meta"]["designBasis"] = {"confirmed": False}
        project["meta"]["issued"] = False
        project["meta"].pop("issuedAt", None)
        project["meta"]["status"] = "draft"
        project["signoff"] = {"status": "pending", "by": None, "role": None, "at": None, "note": ""}
        project["revisions"] = copy.deepcopy(baseline.get("revisions", []))
        project["audit"] = keep_audit
        _audit(project, "User", "reset", "Design model reset to baseline", "All answers, levers, model edits and sign-off were cleared.")
        save(project)
        return project


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------
def _update_param(project, key, value, qid, status="answered"):
    for p in project.get("parameters", []):
        if p.get("key") == key:
            p["value"] = value
            p["status"] = status
            if not p.get("source") or not p["source"].get("file"):
                p["source"] = {"file": f"Engineer answer ({qid})", "page": None, "clause": qid, "quote": ""}
            return


def _apply_answer_to_model(project, q, value):
    key = q.get("key") or ""
    m = project["model"]
    r = m["ratings"]
    qid = q["id"]
    if key in ("transformerImpedance", "transformerImpedancePct"):
        _update_param(project, "transformerImpedance", value, qid)
    elif key in ("ambientC", "ambient"):
        _update_param(project, "ambient", value, qid, "answered")
        project["levers"]["ambientC"] = value
    elif key == "auxBusbar":
        cfg = "25 × 3 mm Cu minimum" if value == "25x3" else "5 × 5 mm Cu"
        m["busbars"]["aux"]["configuration"] = cfg
        _update_param(project, "auxBusbar", cfg, qid)
    elif key == "mainBusbar":
        v = str(value).strip()
        mb = m.setdefault("busbars", {}).setdefault("main", {})
        mb["configuration"] = v
        up = v.upper()
        if "ALUM" in up or re.search(r"\bAL\b", up):
            mb["material"] = "Aluminium"
        elif "COPPER" in up or re.search(r"\bCU\b", up):
            mb["material"] = "Copper"
        _update_param(project, "mainBusbar", v, qid)
    elif key == "earthBusbar":
        v = str(value).strip()
        eb = m.setdefault("busbars", {}).setdefault("earth", {})
        eb["configuration"] = v
        up = v.upper()
        if "ALUM" in up or re.search(r"\bAL\b", up):
            eb["material"] = "Aluminium"
        elif "COPPER" in up or re.search(r"\bCU\b", up):
            eb["material"] = "Copper"
        _update_param(project, "earthBusbar", v, qid)
    elif key == "auxSource":
        if value == "incomer_line":
            m["auxSupply"]["source"] = "Incomer line side through control transformers (Q-08) — SLD to be revised"
        else:
            m["auxSupply"]["source"] = "Outgoing feeders 7F3 / 8F3 (Q-08) — deviation from spec 3.8.1"
        _update_param(project, "auxSource", m["auxSupply"]["source"], qid)
    elif key == "weightHeat":
        if value == "estimate":
            v = V.build_view(project)
            _update_param(project, "weight", f"≈ {v['weights']['totalKg']:,.0f} kg (design estimate, to confirm)", qid, "assumption")
            _update_param(project, "heatLoad", f"≈ {v['heat']['totalW'] / 1000:.2f} kW (design estimate, to confirm)", qid, "assumption")
    elif key == "ratedVoltage":
        r["ratedVoltageV"] = int(float(value)); _update_param(project, "ratedVoltage", r["ratedVoltageV"], qid)
    elif key == "frequencyHz":
        r["frequencyHz"] = int(float(value)); _update_param(project, "frequencyHz", r["frequencyHz"], qid)
    elif key == "faultLevelKA":
        r["faultLevelKA"] = float(value); _update_param(project, "faultLevelKA", value, qid)
    elif key == "transformerKva":
        r["transformerKva"] = int(float(value)); _update_param(project, "transformerKva", r["transformerKva"], qid)
    elif key == "incomerRatingA":
        r["incomerRatedA"] = int(float(value)); _update_param(project, "incomerRatingA", value, qid)
        inc = next((f for f in m["feeders"] if f.get("isIncomer")), None)
        if inc:
            inc["ratingA"] = int(float(value)); inc["ct"] = f"{int(float(value))}/5 A"
    elif key == "governingFeederList":
        _update_param(project, "governingFeeders", {"sld": "Approved Item 110 schedule / SLD REV3", "loadlist": "Customer load list Dt 15.07.26", "reconcile": "Reconcile before issue"}.get(value, str(value)), qid)
    elif key in ("operatingHeightMm", "auxVoltage", "paintProcess", "sheetSteel", "t21t23", "shippingSections", "controlTransformerSizing"):
        return
    else:
        _update_param(project, key, value, qid)


def _coerce_answer(q, value):
    qtype = q.get("type")
    if qtype == "number":
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError("A numeric answer is required.")
        if q.get("min") is not None and num < q["min"] or q.get("max") is not None and num > q["max"]:
            raise ValueError(f"Answer must be between {q.get('min')} and {q.get('max')} {q.get('unit', '')}.")
        if num.is_integer() and float(q.get("step", 1) or 1).is_integer() and (q.get("min") or 0) == int(q.get("min") or 0) and q.get("step", 1) in (1, 0.05, 0.1):
            return int(num) if float(q.get("step", 1)) == 1 else round(num, 2)
        return round(num, 3)
    if qtype == "choice":
        for o in q.get("options", []):
            if str(o["value"]) == str(value) or o["value"] == value:
                if isinstance(o["value"], (int, float)) and isinstance(value, str):
                    try:
                        return int(value) if float(value).is_integer() else float(value)
                    except ValueError:
                        pass
                return o["value"]
        raise ValueError("Select one of the offered options.")
    text = str(value).strip()
    if not text:
        raise ValueError("An answer is required.")
    return text[:400]


def _apply_learned_answers(project):
    """Pre-answer matching open questions from studio memory (learned house answers).

    Every carried-forward answer is recorded with its source project and engineer,
    stays editable, and the design basis still has to be confirmed by the engineer.
    """
    try:
        mem = K.load()
    except Exception:
        return []
    applied = []
    for q in project.get("questions", []):
        if q.get("status") not in ("open", None) or q.get("answer") not in (None, ""):
            continue
        hit = K.match_answer(mem, q)
        if not hit:
            continue
        val, ent = hit["value"], hit["entry"]
        qid = q["id"]
        src = f"{ent.get('projectName') or ent.get('projectId') or 'earlier project'} — {ent.get('engineer') or 'Engineer'}"
        project.setdefault("answers", {})[qid] = {
            "value": val, "by": f"Studio memory ({ent.get('engineer') or 'Engineer'})", "at": now_iso(),
            "note": "Carried forward from an earlier engineer answer — review and change if this project differs.",
            "learned": True,
            "learnedFrom": {"projectId": ent.get("projectId"), "projectName": ent.get("projectName"),
                            "engineer": ent.get("engineer"), "at": ent.get("at"), "value": ent.get("value")},
        }
        _apply_answer_to_model(project, q, val)
        q["status"] = "resolved"
        q["answer"] = val
        q["learned"] = True
        q["learnedFrom"] = src
        applied.append(qid)
    if applied:
        _audit(project, "Switchboard Design Studio", "memory", f"{len(applied)} question(s) pre-answered from studio memory",
               f"Learned from earlier engineer answers: {', '.join(applied)}. Each answer shows its source, stays editable and does not confirm the design basis.")
    return applied


def answer_question(pid, qid, value, by="Engineer", note="", model_touched=True):
    with _LOCK:
        project = get_project(pid)
        q = next((x for x in project["questions"] if x["id"] == qid), None)
        if not q:
            raise KeyError(f"Question {qid} not found")
        val = _coerce_answer(q, value)
        prev = project["answers"].get(qid)
        project["answers"][qid] = {"value": val, "by": (by or "Engineer").strip()[:60], "at": now_iso(), "note": (note or "").strip()[:300]}
        _apply_answer_to_model(project, q, val)
        changed = prev is None or str(prev.get("value")) != str(val)
        if changed:
            qs = next((x for x in project["questions"] if x["id"] == qid), None)
            if qs is not None:
                qs["status"] = "resolved"
                qs["answer"] = val
            _audit(project, project["answers"][qid]["by"], "answer", f"{qid} answered: {q['title']}",
                   f"Value: {val}. {note}".strip())
            if model_touched:
                _invalidate_signoff(project, f"Answer changed after sign-off ({qid}).")
        save(project)
        # remember the engineer's answer for later projects (studio memory)
        try:
            K.remember_answer(project, q, val, project["answers"][qid]["by"])
        except Exception:
            pass
        return project


def clear_answer(pid, qid):
    with _LOCK:
        project = get_project(pid)
        existed = qid in project["answers"]
        prev = dict(project["answers"].get(qid) or {})
        project["answers"].pop(qid, None)
        q = next((x for x in project["questions"] if x["id"] == qid), None)
        if q:
            q["status"] = "open"; q["answer"] = None
            q.pop("learned", None); q.pop("learnedFrom", None)
        if existed:
            _audit(project, "User", "answer", f"{qid} answer cleared", "")
            _invalidate_signoff(project, f"Answer cleared after sign-off ({qid}).")
        save(project)
        # a cleared answer must not be carried forward any more
        try:
            if q:
                K.forget_answer(key=q.get("key"), value=prev.get("value"))
        except Exception:
            pass
        return project


# ---------------------------------------------------------------------------
# Review feedback & studio memory
# ---------------------------------------------------------------------------
def record_feedback(pid, payload, by=None):
    """Record an engineer's review comment on this project and in studio memory."""
    with _LOCK:
        project = get_project(pid)
        note = re.sub(r"\s+", " ", str((payload or {}).get("note") or "").strip())[:600]
        if not note:
            raise ValueError("Write a short review comment first.")
        scope = str((payload or {}).get("scope") or "drawing").strip().lower()[:40] or "drawing"
        target = str((payload or {}).get("target") or "").strip()[:80]
        engineer = str(by or (payload or {}).get("engineer") or "Engineer").strip()[:60] or "Engineer"
        severity = str((payload or {}).get("severity") or "major").strip().lower()
        severity = severity if severity in ("minor", "major") else "major"
        fb = project.setdefault("feedback", [])
        item = {"id": f"F{len(fb) + 1:02d}", "scope": scope, "target": target, "note": note, "by": engineer,
                "severity": severity, "at": now_iso(), "status": "open"}
        fb.append(item)
        _audit(project, engineer, "feedback", f"Review comment on {scope}{(' ' + target) if target else ''}: {note[:80]}",
               "Recorded in the project and in studio memory; the next generation reads the applied lessons.")
        save(project)
    try:
        mem_entry = K.add_feedback(project, scope, target, note, engineer, severity)
        item["memoryId"] = mem_entry.get("id")
        item["recurrence"] = mem_entry.get("count", 1)
        with _LOCK:
            save(project)
    except Exception:
        pass
    return project, item


def memory_snapshot():
    mem = K.load()
    return {"summary": K.summary(mem), "answers": mem.get("answers", []), "feedback": mem.get("feedback", []),
            "lessons": mem.get("lessons", []), "updatedAt": mem.get("updatedAt")}


def update_feedback_status(entry_id, status):
    entry = K.set_feedback_status(entry_id, status)
    return entry


def forget_memory_answer(entry_id):
    hit = K.forget_answer(entry_id=entry_id)
    if not hit:
        raise KeyError(f"Memory answer {entry_id} not found")
    return memory_snapshot()


# ---------------------------------------------------------------------------
# Levers
# ---------------------------------------------------------------------------
def set_lever(pid, key, value, by="Engineer"):
    with _LOCK:
        if key not in LEVER_RANGES:
            raise ValueError(f"Unknown lever '{key}'")
        lo, hi = LEVER_RANGES[key]
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError("Lever value must be numeric.")
        if not (lo <= num <= hi):
            raise ValueError(f"{key} must be between {lo} and {hi}.")
        project = get_project(pid)
        old = project["levers"].get(key)
        project["levers"][key] = int(num) if key in ("ambientC", "altitudeM", "loadingPct", "workingDistanceMm") and num.is_integer() else round(num, 3)
        if str(old) != str(project["levers"][key]):
            _audit(project, by, "lever", f"Test lever changed: {key}", f"{old} → {project['levers'][key]} (simulation only; does not change the design model).")
        save(project)
        return project


# ---------------------------------------------------------------------------
# Design basis / sign-off / issue
# ---------------------------------------------------------------------------
def confirm_basis(pid, by, role):
    with _LOCK:
        project = get_project(pid)
        by = (by or "").strip(); role = (role or "").strip()
        if not by or not role:
            raise ValueError("Name and role are required to confirm the design basis.")
        v = V.build_view(project)
        if v["designBasis"]["blockersOpen"] > 0:
            ids = ", ".join(v["designBasis"]["blockerIds"])
            raise ValueError(f"{v['designBasis']['blockersOpen']} blocking question(s) must be answered first: {ids}.")
        if project["meta"]["designBasis"].get("confirmed"):
            raise ValueError("The design basis is already confirmed. Reopen it before confirming again.")
        project["meta"]["designBasis"] = {"confirmed": True, "by": by[:60], "role": role[:60], "at": now_iso(),
                                          "revision": project["meta"].get("revision", "R0")}
        _audit(project, by, "basis", "Design basis confirmed", f"Role: {role}. {v['readiness']['answered']} of {v['readiness']['totalQuestions']} questions answered; {v['designBasis']['nonBlockingOpen']} non-blocking question(s) left open.")
        save(project)
        return project


def reopen_basis(pid, by="Engineer", reason=""):
    with _LOCK:
        project = get_project(pid)
        if not project["meta"]["designBasis"].get("confirmed"):
            raise ValueError("The design basis is not confirmed.")
        project["meta"]["designBasis"] = {"confirmed": False, "by": None, "role": None, "at": None}
        _audit(project, by, "basis", "Design basis reopened", reason or "Reopened for revision.")
        _invalidate_signoff(project, "Design basis reopened after sign-off.")
        save(project)
        return project


def signoff(pid, name, role, note="", acknowledge_deviations=False):
    with _LOCK:
        project = get_project(pid)
        name = (name or "").strip(); role = (role or "").strip()
        if not name or not role:
            raise ValueError("Name and role are required for sign-off.")
        v = V.build_view(project)
        if not project["meta"]["designBasis"].get("confirmed"):
            raise ValueError("Confirm the one-page design basis before signing off.")
        if v["designBasis"]["blockersOpen"] > 0:
            raise ValueError("Blocking questions remain open.")
        failed = [c for c in v["checks"] if c["status"] == "fail"]
        if failed and not acknowledge_deviations:
            raise ValueError("Failed checks must be resolved or explicitly acknowledged: " +
                             ", ".join(f"{c['id']} {c['title']} ({c['result']})" for c in failed))
        unresolved = [it for it in v["compliance"]["items"] if it["status"] in ("CONFLICT", "NOT MET") and not it.get("resolved")]
        project["signoff"] = {"status": "signed", "by": name[:60], "role": role[:60], "at": now_iso(), "note": (note or "").strip()[:500],
                              "revision": project["meta"].get("revision", "R0"),
                              "acknowledgedFailures": [{"id": c["id"], "title": c["title"], "result": c["result"]} for c in failed],
                              "openComplianceCount": len(unresolved)}
        project["meta"]["status"] = "signed"
        _audit(project, name, "signoff", f"Engineer sign-off — Rev {project['meta'].get('revision', 'R0')}",
               (f"Role: {role}. " + (f"Acknowledged failed checks: {', '.join(c['id'] for c in failed)}. " if failed else "") +
                f"{len(unresolved)} unresolved compliance clause(s) listed in the issue. {note}").strip())
        save(project)
        return project


def issue(pid, by=None):
    with _LOCK:
        project = get_project(pid)
        if project["signoff"].get("status") != "signed":
            raise ValueError("Engineer sign-off is required before a client issue can be made.")
        project["meta"]["issued"] = True
        project["meta"]["issuedAt"] = now_iso()
        project["meta"]["issuedBy"] = by or project["signoff"].get("by")
        project["meta"]["status"] = "issued"
        _audit(project, by or project["signoff"].get("by") or "Engineer", "issue", f"Client issue released — Rev {project['meta'].get('revision', 'R0')}",
               "All documents unlocked for client issue with the signed design basis and open-item register.")
        save(project)
        return project


def withdraw_signoff(pid, by="Engineer", reason=""):
    with _LOCK:
        project = get_project(pid)
        if project["signoff"].get("status") != "signed":
            raise ValueError("There is no sign-off to withdraw.")
        project["signoff"] = {"status": "pending", "by": None, "role": None, "at": None, "note": ""}
        project["meta"]["issued"] = False
        project["meta"].pop("issuedAt", None)
        project["meta"]["status"] = "draft"
        _audit(project, by, "signoff", "Sign-off withdrawn", reason or "Withdrawn by engineer.")
        save(project)
        return project


# ---------------------------------------------------------------------------
# Model edits (the emulator's controlled editing)
# ---------------------------------------------------------------------------
class RuleError(ValueError):
    """A model edit was refused because it falls outside the verified rules."""


def _feeder(project, fid):
    f = next((x for x in project["model"]["feeders"] if x["id"] == fid), None)
    if not f:
        raise RuleError(f"Feeder {fid} was not found.")
    return f


def _emp(project, panel_id):
    emps = [f for f in project["model"]["feeders"] if f["panelId"] == panel_id and f["type"] == "EMPTY"]
    return emps


def _merge_empty(project, panel_id, modules):
    """Return `modules` to the panel's EMPTY compartment(s)."""
    if modules <= 0:
        return
    emps = _emp(project, panel_id)
    if emps:
        emps[0]["modules"] += modules
        emps[0]["description"] = f"EMPTY-1 ({emps[0]['modules']}M)"
    else:
        n = 1
        existing = {f["id"] for f in project["model"]["feeders"]}
        while f"{panel_id}-EMPTY{n}" in existing:
            n += 1
        project["model"]["feeders"].append({
            "id": f"{panel_id}-EMPTY{n}", "tag": f"{panel_id}-EMPTY{n}", "panelId": panel_id, "compCode": "EMPTY-1", "type": "EMPTY",
            "frame": "—", "ratingA": None, "poles": 0, "make": "—", "description": f"EMPTY-1 ({modules}M)", "isIncomer": False,
            "spare": False, "loadKva": None, "loadA": None, "ct": None, "cable": None, "wiring": None, "door": "—",
            "modules": modules, "notes": "Unallocated modules.", "added": False})


def _consume_empty(project, empty, modules):
    if empty["modules"] == modules:
        project["model"]["feeders"].remove(empty)
    else:
        empty["modules"] -= modules
        empty["description"] = f"EMPTY-1 ({empty['modules']}M)"


def _next_tag(project, panel_id):
    """Next free feeder position tag in a panel (CT feeders keep their device tag
    like 1T30 but still occupy the 7F3 position, so ids and tags are both scanned)."""
    nums = []
    for f in project["model"]["feeders"]:
        if f["panelId"] == panel_id:
            for key in ("tag", "id"):
                m = re.match(re.escape(panel_id) + r"(\d+)$", str(f.get(key) or ""))
                if m:
                    nums.append(int(m.group(1)))
    return f"{panel_id}{(max(nums) + 1) if nums else 1}"


def _panel_used_modules(project, panel_id):
    return sum(f["modules"] for f in project["model"]["feeders"] if f["panelId"] == panel_id)


def _model_changed(project, actor, action, detail, bump=True):
    if bump:
        _bump_revision(project, actor, f"{action}: {detail}")
    _audit(project, actor, "model", action, detail)


def apply_model_action(pid, body, by="Engineer"):
    """body: {"action": ..., ...}. Raises RuleError when a combination is refused."""
    with _LOCK:
        project = get_project(pid)
        action = (body.get("action") or "").strip()
        actor = (by or "Engineer").strip()[:60] or "Engineer"
        m = project["model"]
        detail = ""

        if action == "swap_rating":
            fid = body.get("feederId"); new = body.get("rating")
            f = _feeder(project, fid)
            try:
                new = int(float(new))
            except (TypeError, ValueError):
                raise RuleError("A numeric breaker rating is required.")
            if f["type"] == "EMPTY":
                raise RuleError("EMPTY compartments have no breaker to re-rate. Use 'Add spare' to install a feeder.")
            if f["type"] == "CT":
                raise RuleError("The control transformer feeder is fixed at 2 kVA / MPCB 3RV 4.5–6.3 A; rating swap is not offered for CT feeders.")
            if f.get("isIncomer"):
                raise RuleError(f"Incomer {f['tag']} ({f['ratingA']} A) is locked. Changing the incomer rating changes the fault duty and requires a design basis revision, not an emulator edit.")
            allowed = ACB_RATINGS if f["type"] == "ACB" else MCCB_RATINGS
            if new == f["ratingA"]:
                raise RuleError(f"{f['tag']} is already rated {new} A.")
            if new not in allowed:
                raise RuleError(f"{new} A is not a verified {f['type']} rating in the catalogue. Allowed: {', '.join(str(x) for x in allowed)} A.")
            # 125 % check for loaded feeders
            if not f.get("spare") and f.get("loadA"):
                need = f["loadA"] * 1.25
                if new < need:
                    raise RuleError(f"Refused: {new} A is below 125 % of the {f['tag']} full-load current ({f['loadA']:.1f} A × 1.25 = {need:.1f} A). Customer specification 3.2.2 requires the breaker to be at least 125 % of FLC.")
            new_mods = (ACB_MODULES if f["type"] == "ACB" else MCCB_MODULES).get(new, 22)
            used_other = _panel_used_modules(project, f["panelId"]) - f["modules"]
            if used_other + new_mods > 22:
                raise RuleError(f"Refused: {f['tag']} at {new} A (comp {ACB_COMP.get(new) or MCCB_COMP.get(new)}) needs {new_mods} modules; panel {f['panelId']} has 22 modules with {used_other} already used. No verified compartment layout fits.")
            old = f["ratingA"]
            f["ratingA"] = new
            f["modules"] = new_mods
            f["compCode"] = (ACB_COMP if f["type"] == "ACB" else MCCB_COMP).get(new, "TBC")
            f["cable"] = CABLES.get(new, f.get("cable"))
            f["ct"] = f"{new}/5 A"
            f["ctClass"] = "Cl 1.0, 10 VA"
            detail = f"{fid} rating {old} A → {new} A (comp {f['compCode']}, {new_mods} modules, CT {new}/5 A)"
            _apply_feeder_question_flags(f)
            _model_changed(project, actor, "Rating swap", detail)

        elif action == "add_spare":
            panel_id = body.get("panelId"); rating = body.get("rating")
            try:
                rating = int(float(rating))
            except (TypeError, ValueError):
                raise RuleError("A spare rating (250 A or 630 A MCCB) is required.")
            panel = next((p for p in m["panels"] if p["id"] == panel_id), None)
            if not panel:
                raise RuleError(f"Panel {panel_id} was not found.")
            if panel["type"].startswith("L4.5") or panel["type"].startswith("T3.5"):
                raise RuleError(f"Refused: panel {panel_id} is a {panel['type']} ACB panel. Spare MCCB feeders are only offered in F4.6 panels (7F, 8F, 9F) with an EMPTY compartment.")
            if rating not in MCCB_RATINGS:
                raise RuleError(f"Only verified 3VJ MCCB spares are offered: {', '.join(str(x) for x in MCCB_RATINGS)} A MCCB. {rating} A is outside the verified spare catalogue.")
            need = MCCB_MODULES[rating]
            emps = [e for e in _emp(project, panel_id) if e["modules"] >= need]
            if not emps:
                avail = ", ".join(f"{e['modules']} modules" for e in _emp(project, panel_id)) or "no EMPTY compartment"
                raise RuleError(f"Refused: {rating} A MCCB 3VJ (comp {MCCB_COMP[rating]}) needs {need} modules; panel {panel_id} has {avail}. No verified free space.")
            empty = max(emps, key=lambda e: e["modules"])
            tag = _next_tag(project, panel_id)
            _consume_empty(project, empty, need)
            m["feeders"].append({
                "id": tag, "tag": tag, "panelId": panel_id, "compCode": MCCB_COMP[rating], "type": "MCCB", "frame": "3VJ",
                "ratingA": rating, "poles": 3, "make": "Siemens", "description": "SPARE (added in emulator)", "isIncomer": False,
                "spare": True, "loadKva": None, "loadA": None, "ct": f"{rating}/5 A", "cable": CABLES[rating], "wiring": "W014",
                "door": "D1", "modules": need, "notes": "Added in the 3D emulator as a spare feeder.", "ctClass": "Cl 1.0, 10 VA", "added": True,
            })
            detail = f"{tag} added: {rating} A MCCB spare (comp {MCCB_COMP[rating]}, {need} modules) in panel {panel_id}"
            _model_changed(project, actor, "Spare added", detail)

        elif action == "remove_spare":
            f = _feeder(project, body.get("feederId"))
            if not f.get("added"):
                raise RuleError(f"Refused: {f['tag']} is a scheduled spare from the approved Item 110 schedule. Scheduled spares can only be changed through a design revision, not removed in the emulator.")
            if not f.get("spare") or f["type"] != "MCCB":
                raise RuleError("Only spares added in the emulator can be removed.")
            pid_panel = f["panelId"]; mods = f["modules"]; fid = f["id"]
            m["feeders"].remove(f)
            _merge_empty(project, pid_panel, mods)
            detail = f"{fid} removed; {mods} modules returned to EMPTY in panel {pid_panel}"
            _model_changed(project, actor, "Spare removed", detail)

        elif action == "move_feeder":
            f = _feeder(project, body.get("feederId")); target = body.get("targetPanelId")
            if f["type"] != "MCCB":
                raise RuleError("Refused: only MCCB feeders can be moved between F4.6 panels in this prototype. ACB compartments are set by the factory panel type and cannot be re-planned in the emulator.")
            panel = next((p for p in m["panels"] if p["id"] == target), None)
            if not panel:
                raise RuleError(f"Target panel {target} was not found.")
            if target == f["panelId"]:
                raise RuleError(f"{f['tag']} is already in panel {target}.")
            if not (panel["type"].startswith("F4.6") or "F4.6" in panel["type"]):
                raise RuleError(f"Refused: panel {target} ({panel['type']}) does not take MCCB feeders; only F4.6 panels accept 3VJ MCCBs.")
            emps = [e for e in _emp(project, target) if e["modules"] >= f["modules"]]
            if not emps:
                avail = ", ".join(f"{e['modules']} modules" for e in _emp(project, target)) or "no EMPTY compartment"
                raise RuleError(f"Refused: panel {target} has {avail}; {f['tag']} needs {f['modules']} modules.")
            old_panel = f["panelId"]; old_tag = f["tag"]; mods = f["modules"]
            empty = max(emps, key=lambda e: e["modules"])
            _consume_empty(project, empty, mods)
            _merge_empty(project, old_panel, mods)
            new_tag = _next_tag(project, target)
            f["panelId"] = target; f["tag"] = new_tag; f["id"] = new_tag
            detail = f"{old_tag} moved to panel {target} as {new_tag} ({mods} modules); {mods} modules returned to EMPTY in panel {old_panel}"
            _model_changed(project, actor, "Feeder moved", detail)

        else:
            raise RuleError(f"Unknown model action '{action}'.")

        # any accepted model edit invalidates a previous sign-off
        _invalidate_signoff(project, f"Model edited after sign-off: {detail}")
        save(project)
        return {"project": project, "detail": detail}


def _apply_feeder_question_flags(f):
    # keep the feeder note aligned with the rating swap
    base = f.get("notes", "")
    if "Re-rated in emulator" not in base:
        f["notes"] = (base + " Re-rated in emulator.").strip()


# ---------------------------------------------------------------------------
# Export gating
# ---------------------------------------------------------------------------
def export_filename(project, kind, ext):
    pid = project["meta"]["id"]
    rev = project["meta"].get("revision", "R0")
    signed = project["signoff"].get("status") == "signed" and project["meta"].get("issued")
    tag = f"ISSUED_{rev}" if signed else f"DRAFT_{rev}"
    return f"{pid}_{kind}_{tag}.{ext}"


def export_document(pid, kind, mode="draft"):
    """Return (bytes, media_type, filename). mode='issue' requires sign-off + issue release."""
    with _LOCK:
        project = get_project(pid)
        issued = bool(project["meta"].get("issued")) and project["signoff"].get("status") == "signed"
        if mode == "issue" and not issued:
            if project["signoff"].get("status") != "signed":
                raise PermissionError("Client issue blocked: engineer sign-off has not been recorded.")
            raise PermissionError("Client issue blocked: the signed revision has not been released for issue.")
        if mode not in ("draft", "issue"):
            raise ValueError("mode must be 'draft' or 'issue'")
        issue_flag = mode == "issue"
        view = V.build_view(project)
        if kind == "spec":
            text = DOC.technical_spec(project, view, issued=issue_flag)
            return text.encode("utf-8"), "text/plain; charset=utf-8", export_filename(project, "technical-specification", "txt")
        if kind == "compliance":
            return DOC.compliance_csv(project, view).encode("utf-8-sig"), "text/csv; charset=utf-8", export_filename(project, "compliance-matrix", "csv")
        if kind == "bom":
            return DOC.bom_csv(project, view).encode("utf-8-sig"), "text/csv; charset=utf-8", export_filename(project, "bom", "csv")
        if kind == "nameplates":
            return DOC.nameplates_csv(project, view).encode("utf-8-sig"), "text/csv; charset=utf-8", export_filename(project, "nameplate-list", "csv")
        if kind == "parameters":
            return DOC.parameters_csv(project).encode("utf-8-sig"), "text/csv; charset=utf-8", export_filename(project, "parameters", "csv")
        if kind == "questions":
            return DOC.questions_csv(project, view).encode("utf-8-sig"), "text/csv; charset=utf-8", export_filename(project, "questions", "csv")
        if kind == "review":
            html = DOC.review_sheet_html(project, view, issued=issue_flag)
            return html.encode("utf-8"), "text/html; charset=utf-8", export_filename(project, "design-basis", "html")
        if kind == "json":
            from .engine import view as VV
            payload = {
                "export": {"mode": mode, "issued": issue_flag, "generatedAt": now_iso(), "revision": project["meta"].get("revision"),
                           "banner": DOC.draft_banner(project, issue_flag)},
                "metadata": project["meta"], "signoff": project["signoff"], "documents": project["documents"],
                "parameters": project["parameters"], "conflicts": project["conflicts"], "questions": view["questions"],
                "designBasis": view["designBasis"], "model": project["model"],
                "calculations": view["calculations"], "checks": view["checks"], "compliance": view["compliance"],
                "bom": view["bom"], "nameplates": view["nameplates"], "audit": project["audit"], "revisions": project["revisions"],
                "openItems": {"blockingQuestions": [q["id"] for q in view["questions"] if q["status"] == "open" and q.get("blocking")],
                              "failedChecks": [c["id"] for c in view["checks"] if c["status"] == "fail"],
                              "unresolvedCompliance": [i["clause"] for i in view["compliance"]["items"] if i["status"] in ("CONFLICT", "NOT MET") and not i.get("resolved")]},
            }
            return json.dumps(payload, indent=1, ensure_ascii=False).encode("utf-8"), "application/json", export_filename(project, "design-package", "json")
        if kind == "ga-dxf":
            return DXF.ga_dxf(project, view).encode("utf-8"), "application/dxf", export_filename(project, "ga-front-view", "dxf")
        if kind == "sld-dxf":
            return DXF.sld_dxf(project, view).encode("utf-8"), "application/dxf", export_filename(project, "sld", "dxf")
        if kind == "drawings-pdf":
            from .engine import sheetbook as SB
            set_no = SB.G.standard().get("set", "ST031")
            return SB.pdf_bytes(project), "application/pdf", export_filename(project, f"drawing-set-{set_no}", "pdf")
        raise KeyError(f"Unknown export kind '{kind}'")
