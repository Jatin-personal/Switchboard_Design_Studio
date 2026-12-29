"""Studio knowledge — lessons from iterations, learned house answers and review feedback.

The drawing engine and project builder read this memory on every generation so
that each generation starts from what earlier iterations taught:

* **lessons** — the seeded iteration log (`seed_data/knowledge.json`): what the
  approved sample and SME reviews changed in the standard and where it lives.
* **answers** — engineer answers to questions, remembered when given and
  carried forward to matching questions of later projects as an editable
  default with provenance ("learned from <project> / <engineer>"). The latest
  answer for a question key is the active one; older ones stay as history.
* **feedback** — review comments recorded against a project (scope + target +
  note). Recurring comments are counted; status moves open → applied / declined
  when the next iteration acts on them.

Persistence uses the same pluggable store as projects (KV REST or local JSON)
under a non-project file name so it is never listed as a project.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

SEED_FILE = Path(__file__).resolve().parent.parent / "seed_data" / "knowledge.json"
MEM_FILE = "studio_memory.store"

# question keys that mean the same thing across project templates
KEY_ALIASES = {
    "transformerimpedance": "transformerimpedancepct",
    "ambient": "ambientc",
    "ambienttemperature": "ambientc",
    "auxiliarybusbar": "auxbusbar",
    "shipmentsections": "shippingsections",
}
# free-text / project-specific keys are never carried forward automatically
NON_TRANSFERABLE = {"governingfeederlist", "auxsource", "t21t23", "controltransformersizing"}


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _store():
    from .. import store
    return store


def canon_key(key):
    k = re.sub(r"[^a-z0-9]", "", str(key or "").lower())
    return KEY_ALIASES.get(k, k)


def seed():
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


def load():
    """Memory document: seeded lessons + stored answers / feedback (merged)."""
    mem = seed()
    try:
        raw = _store()._read_raw(MEM_FILE)
    except Exception:
        raw = None
    if raw:
        try:
            stored = json.loads(raw)
        except Exception:
            stored = None
        if isinstance(stored, dict):
            mem["answers"] = list(stored.get("answers") or [])
            mem["feedback"] = list(stored.get("feedback") or [])
            stored_lessons = stored.get("lessons") or []
            ids = {les.get("id") for les in mem["lessons"]}
            mem["lessons"].extend(les for les in stored_lessons if les.get("id") not in ids)
            mem["updatedAt"] = stored.get("updatedAt")
    return mem


def save(mem):
    mem["updatedAt"] = _now()
    payload = {k: mem.get(k, []) for k in ("lessons", "answers", "feedback")}
    payload["schema"] = mem.get("schema", 1)
    payload["updatedAt"] = mem["updatedAt"]
    _store()._write_raw(MEM_FILE, json.dumps(payload, indent=1, ensure_ascii=False))
    return mem


def summary(mem=None):
    mem = mem or load()
    answers = mem.get("answers") or []
    feedback = mem.get("feedback") or []
    return {
        "lessons": len(mem.get("lessons") or []),
        "learnedAnswers": len([a for a in answers if a.get("active", True)]),
        "answerHistory": len(answers),
        "feedbackOpen": len([f for f in feedback if f.get("status") == "open"]),
        "feedbackApplied": len([f for f in feedback if f.get("status") == "applied"]),
        "feedbackTotal": len(feedback),
        "updatedAt": mem.get("updatedAt"),
    }


# ---------------------------------------------------------------------------
# Answers — remember on answer, carry forward on new project
# ---------------------------------------------------------------------------
def _project_ref(project):
    meta = (project or {}).get("meta") or {}
    return meta.get("id") or "", meta.get("name") or ""


def remember_answer(project, question, value, engineer="Engineer"):
    """Remember an engineer's answer (latest answer per question key becomes active)."""
    q = question or {}
    key = canon_key(q.get("key"))
    if not key or key in NON_TRANSFERABLE or value is None or value == "":
        return None
    pid, pname = _project_ref(project)
    mem = load()
    eng = (engineer or "Engineer").strip()[:60] or "Engineer"
    now = _now()
    entry = next((a for a in mem["answers"] if a.get("key") == key and str(a.get("value")) == str(value)), None)
    for a in mem["answers"]:
        if a.get("key") == key:
            a["active"] = False
    if entry is None:
        entry = {"id": f"MA-{len(mem['answers']) + 1:02d}", "key": key, "value": value, "at": now, "count": 0}
        mem["answers"].append(entry)
    entry.update({"title": q.get("title") or q.get("question") or key, "question": q.get("question") or q.get("title") or "",
                  "unit": q.get("unit") or "", "type": q.get("type") or "text", "value": value,
                  "projectId": pid, "projectName": pname, "engineer": eng, "at": now, "active": True,
                  "count": int(entry.get("count") or 0) + 1})
    mem["answers"].sort(key=lambda a: (a.get("key", ""), a.get("at", "")))
    save(mem)
    return entry


def _coerce_for_question(q, value):
    """Return the value if it is still valid for the question's options / bounds, else None."""
    qtype = q.get("type")
    if qtype == "choice":
        for o in q.get("options", []):
            if str(o["value"]) == str(value):
                return o["value"]
        return None
    if qtype == "number":
        try:
            num = float(value)
        except (TypeError, ValueError):
            return None
        if q.get("min") is not None and num < float(q["min"]):
            return None
        if q.get("max") is not None and num > float(q["max"]):
            return None
        return int(num) if num.is_integer() and float(q.get("step", 1) or 1).is_integer() else round(num, 3)
    text = str(value).strip()
    return text[:400] if text else None


def match_answer(mem, question):
    """Active remembered answer valid for this question (or None)."""
    q = question or {}
    key = canon_key(q.get("key"))
    if not key or key in NON_TRANSFERABLE:
        return None
    for a in reversed(mem.get("answers") or []):
        if a.get("key") == key and a.get("active", True):
            val = _coerce_for_question(q, a.get("value"))
            if val is not None:
                return {"value": val, "entry": a}
    return None


def forget_answer(entry_id=None, project_id=None, key=None, value=None):
    """Deactivate a remembered answer (by id, or by project + key [+ value])."""
    mem = load()
    ck = canon_key(key) if key else None
    hit = False
    for a in mem["answers"]:
        if entry_id and a.get("id") == entry_id:
            if a.get("active", True):
                a["active"] = False
                hit = True
        elif not entry_id and ck and a.get("key") == ck \
                and (project_id is None or a.get("projectId") == project_id) \
                and (value is None or str(a.get("value")) == str(value)) and a.get("active", True):
            a["active"] = False
            hit = True
    if hit:
        save(mem)
    return hit


# ---------------------------------------------------------------------------
# Feedback — review comments recorded on a project, promoted to memory
# ---------------------------------------------------------------------------
def add_feedback(project, scope, target, note, engineer="Engineer", severity="major"):
    pid, pname = _project_ref(project)
    note_n = re.sub(r"\s+", " ", str(note or "").strip())
    if not note_n:
        raise ValueError("Write a short review comment first.")
    scope = str(scope or "drawing").strip().lower()[:40] or "drawing"
    target = str(target or "").strip()[:80]
    eng = (engineer or "Engineer").strip()[:60] or "Engineer"
    sev = severity if severity in ("minor", "major") else "major"
    mem = load()
    now = _now()
    same = next((f for f in mem["feedback"] if f.get("scope") == scope and f.get("note", "").lower() == note_n.lower()), None)
    if same is not None:
        same["count"] = int(same.get("count") or 1) + 1
        same["lastAt"] = now
        same["lastProjectId"] = pid
        same["engineer"] = eng
        if target and target not in (same.get("targets") or []):
            same.setdefault("targets", []).append(target)
        entry = same
    else:
        entry = {"id": f"FB-{len(mem['feedback']) + 1:02d}", "scope": scope, "target": target, "targets": [target] if target else [],
                 "note": note_n, "engineer": eng, "severity": sev, "status": "open", "count": 1,
                 "projectId": pid, "projectName": pname, "at": now, "lastAt": now}
        mem["feedback"].append(entry)
    save(mem)
    return entry


def set_feedback_status(entry_id, status):
    if status not in ("open", "applied", "declined"):
        raise ValueError("status must be open, applied or declined")
    mem = load()
    for f in mem["feedback"]:
        if f.get("id") == entry_id:
            f["status"] = status
            f["statusAt"] = _now()
            save(mem)
            return f
    raise KeyError(f"Feedback {entry_id} not found")


def add_lesson(lesson, source, applied="", at=None):
    text = re.sub(r"\s+", " ", str(lesson or "").strip())[:600]
    if not text:
        raise ValueError("A lesson is required.")
    mem = load()
    if any((les.get("lesson") or "").lower() == text.lower() for les in mem["lessons"]):
        return None
    entry = {"id": f"IT-{len(mem['lessons']) + 1:02d}", "at": at or _now()[:10], "source": str(source or "Review").strip()[:120],
             "lesson": text, "applied": str(applied or "").strip()[:300]}
    mem["lessons"].append(entry)
    save(mem)
    return entry