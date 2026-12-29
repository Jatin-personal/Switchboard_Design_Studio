# Studio knowledge — how the studio learns from each iteration

The studio is built to improve with use. Every iteration leaves three kinds of
knowledge behind, and the next generation reads all of them before it draws a
single line:

| Memory | What it is | Where it lives | How the next generation uses it |
| --- | --- | --- | --- |
| **Lessons** | The drawing standard distilled from earlier iterations (approved sample + SME reviews) | `backend/app/seed_data/knowledge.json` (`lessons`) | The seeded log of what changed and where it is implemented; each lesson points at the engine module or sheet rule that carries it |
| **Learned answers** | Engineer answers to questions, remembered when given | runtime store `studio_memory.store` (`answers`) — same KV/file store as projects | Matching questions of a new project are pre-answered with the remembered value and provenance; the answer stays editable and the design basis still has to be confirmed |
| **Review feedback** | Comments recorded against a project / sheet / document / calculation | project `feedback` + runtime memory (`feedback`) | Recurring comments are counted; status moves `open → applied / declined` when the next iteration acts on the lesson |

The memory is studio-wide (shared by all projects), stored through the same
pluggable persistence as projects (Upstash KV on Vercel, JSON locally), and
exposed on the API and to tool clients.

## Lessons from iterations (seeded)

| ID | Source | Lesson | Applied in |
| --- | --- | --- | --- |
| IT-01 | Approved Item 110 drawing set (19 sheets) | One drawing standard: 19 sheets in fixed order (GA 3, DL 7, NP 2, SLD 7), A3 landscape / A4 portrait, segmented title blocks and revision strip | `drafting.py`, `golden_*.py`, `sheetbook.py`, `drawing_standard.json` |
| IT-02 | SME review — general arrangement | GA front view must show internal switchgear positioning and control components, with the module scale `1M = 80 mm` — not only panel widths and heights | `golden_ga_detail.py`, `golden_ga.py`, `symbols.py` (`ga_*`) |
| IT-03 | SME review — single line diagram | SLD must carry all symbols as per the sample: legend sheet, breaker symbols, CT ratio / VA / class, incomer cluster, control-transformer feeders, summary tables | `symbols.py`, `golden_sld.py` |
| IT-04 | SME review — symbol reuse | One reusable symbol and component library; every sheet draws from it | `symbols.py`, `docs/SYMBOL_LIBRARY.md` |
| IT-05 | Iteration review — generalise & learn | Every new requirement is drawn in the same standard, not only the sample data set; answers and feedback are remembered and carried forward | `golden_common.py` (`is_golden` / `is_pcc2`), adaptive GA / SLD pages, `knowledge.py`, `store.py` |
| IT-06 | Iteration review — unknown values | A new project shows `TBC` wherever the model has no value; it never borrows the sample project's numbers, item or work name | `golden_common.py` (`rating_text`, `feeder_type_label`, `sheet_meta_vals`), `golden_ga.py`, `golden_sld.py`, `golden_np.py` |
| IT-07 | New-requirement test — ETP MCC panel (1600 kVA, 2500 A incomer, 6 loaded + 4 spare feeders) | Load-list spreadsheets keep blank cells in place so rating / breaker / CT / quantity / cable stay in the right columns; main and earth busbar size & material reach the model and the SLD busbar legend / GA cable-entry table; a board wider than 4400 mm splits across front-view GA sheets with cumulative widths carried forward; MCCB tiers shorter than 8 modules use the compact layout; SLD busbar text, CT protection core and bus PT wording are computed from the model on non-sample boards | `extraction.py` (`read_upload` xlsx cells, `mainBusbar` / `earthBusbar` rules), `golden_ga.py` (4400 mm split, `_cum_before`, `_fmt_bus`, cable-opening note), `golden_ga_detail.py` (`_mccb`), `golden_sld.py` (`_bus_text`, CT / bus-PT text), `store.py` (`mainBusbar` / `earthBusbar` answers update the model) |

New lessons can be appended with `knowledge.add_lesson(lesson, source, applied)`
(the JSON file is the durable seed; runtime additions are stored with the memory).

## Learned answers (carry-forward)

1. **Remember** — every engineer answer saved through the Questions screen (or
   API / tool) is remembered in `knowledge.remember_answer`: key (`transformerImpedance`
   and `transformerImpedancePct` are the same question; `ambient` and `ambientC`
   too), value, unit, type, project, engineer, time and use count. The latest
   answer for a key becomes the **active** one; older values stay as history.
2. **Match** — when a new project is built from an uploaded requirement, each
   open question is matched against the active memory entries. A remembered value
   is only carried forward if it is still valid for the new question (one of the
   offered options for a choice, inside the min/max bounds for a number).
   Project-specific questions (`governingFeederList`, `auxSource`, `t21t23`,
   `controlTransformerSizing`) are never carried forward automatically.
3. **Apply with provenance** — the new project's answer records
   `learned: true` and `learnedFrom {projectId, projectName, engineer, at, value}`;
   the question shows **CARRIED FORWARD** with its source; the audit log gets a
   `memory` entry; the design basis is **not** confirmed. The engineer can change
   or clear the answer like any other.
4. **Forget** — clearing an answer deactivates the matching memory entry so the
   rejected value is not offered again; answering differently makes the new value
   the active default for the following project.

## Review feedback

* Recorded from the Design page ("Review comment" box: sheet / document target,
  severity, note), the HTTP API and the `record_feedback` tool.
* Stored twice: on the project (`project.feedback`, shown on the project and in
  the audit trail) and in studio memory (`memory.feedback`). The same note
  (case-insensitive, same scope) is counted with `count` / `targets` rather than
  duplicated — recurring comments show the standard needs to change.
* Triage: `POST /api/memory/feedback/{id}` with `{"status": "applied" | "declined" | "open"}`
  marks what the next iteration did with it (pair an applied item with a new
  lesson).

## API and tools

| Method | Path / tool | Purpose |
| --- | --- | --- |
| POST | `/api/projects/{pid}/feedback` | `{scope, target, note, engineer, severity}` → `{…full payload, feedback, memory}` |
| GET | `/api/memory` | lessons, answers (active + history), feedback, counts |
| POST | `/api/memory/feedback/{id}` | set status `open` / `applied` / `declined` |
| POST | `/api/memory/answers/{id}/forget` | deactivate a remembered answer by id |
| tool | `record_feedback` (`project_id`, `note`, `scope`, `target`, `engineer`, `severity`) | same as the feedback endpoint |
| tool | `studio_memory` | memory snapshot (lessons, answers, feedback, summary) |

## Code map

* `backend/app/engine/knowledge.py` — `load`, `save`, `summary`, `remember_answer`,
  `match_answer`, `forget_answer`, `add_feedback`, `set_feedback_status`, `add_lesson`.
* `backend/app/seed_data/knowledge.json` — seeded lessons.
* `backend/app/store.py` — `_apply_learned_answers` (called by `create_project`),
  remember on `answer_question`, forget on `clear_answer`, `record_feedback`,
  `memory_snapshot`.
* `backend/app/engine/sheetbook.py`, `golden_common.py` — the drawing standard
  applied to every project model; see `docs/DRAWING_STANDARD.md`.

## Tests

`test_learned_answers_carry_forward_to_new_project`, `test_feedback_recorded_and_promoted_to_memory`,
`test_mcp_feedback_and_studio_memory`, `test_generic_project_gets_standard_drawing_set`
in `backend/app/tests/test_studio.py`.