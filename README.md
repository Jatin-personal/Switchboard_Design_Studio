# Switchboard Design Studio — working prototype

Built from `Switchboard Design Studio project plan.pdf`, using the attached PCC#2 (Utility + PCT02, Exit ECR — Siemens, 415 V, 4000 A) package and `Customer load list.xlsx` as the preloaded demo project.

> **The core rule of the studio:** AI reads and asks, ordinary software calculates and draws, the engineer decides and approves. Every value carries a source; unknowns stay marked TBC; nothing is issued to a client without engineer sign-off.

> **Confidentiality note (repo-level only, never shown in the app):** this README and the code describe internal implementation for maintainers. The website UI, generated documents, drawings and DXF exports do not name internal tools, libraries or protocols (enforced by `test_generated_outputs_have_no_internal_tool_names`). The GitHub repository is **public** — make it private if the implementation itself must stay confidential. Hosted secrets belong only in Vercel environment variables.

---

## Quick start (local)

```bash
./run.sh            # → http://127.0.0.1:8000
```

`run.sh` creates `.venv` from `requirements-dev.txt` if missing, builds the React app (`web/`) if `web/dist` is missing, seeds the PCC#2 demo project and starts FastAPI (API + static frontend on one port).

Manual equivalents:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # runtime + pytest/httpx
cd web && npm install && npm run build && cd ..                          # Node 18+
.venv/bin/uvicorn app.main:app --app-dir backend --port 8000
.venv/bin/pytest backend/app/tests -q                                    # 18 tests
./run.sh --mcp                                                           # stdio MCP server (optional, local)
```

Requirements: Python 3.9+ locally (developed on 3.9; Vercel runs 3.12 via `backend/.python-version`), Node 18+ for rebuilding the frontend. A prebuilt `web/dist` works with Python alone.

### Environment variables

| Variable | Effect |
| --- | --- |
| `KV_REST_API_URL` + `KV_REST_API_TOKEN` | Redis-compatible REST KV store used for project persistence (these are the names injected by the Vercel Marketplace Upstash Redis integration). When present, all project JSON is read/written through the KV store instead of local files. |
| `UPSTASH_REDIS_REST_URL` + `UPSTASH_REDIS_REST_TOKEN` | Alternative names for the same KV backend (native Upstash naming). |
| `SDS_KV_URL` + `SDS_KV_TOKEN` | Alternative names for the same KV backend (generic/self-hosted). Checked in the order above. |
| `SDS_DATA_DIR` | Local filesystem directory for project JSON (default `backend/data/projects`; `/tmp/sds-data/projects` when `VERCEL` is set). Ignored when a KV store is configured. |
| `MCP_ACCESS_KEY` | If set, `POST /api/mcp` requires `Authorization: Bearer <key>` (or `x-mcp-key: <key>`). Strongly recommended on any public deployment. |
| `ANTHROPIC_API_KEY` (+ `ANTHROPIC_MODEL`) | Optional: enables the Claude-assisted extraction path (`ai_extract`) and `/api/projects/{pid}/assistant`. Proposals are stored with status `ai` and never treated as confirmed facts; they are displayed as **UNVERIFIED PROPOSAL**. Without a key the built-in parser is used and `/assistant` returns `configured: false`. |

The demo project is (re)seeded from `backend/app/seed_data/pcc2.json` on first access if `pcc2.json` is missing from the active store; its R0 baseline is stored alongside it. The app's **Reset** button restores it to that baseline.

---

## What you get (7 sections in the left nav)

1. **Overview** — readiness ring, 6-stage pipeline, gate-check list, open questions, project record, compliance snapshot, recent activity, next best step.
2. **Requirements & sources** — the source-document register, every captured parameter with status (`found` / `conflict` / `missing` / `derived` / `ai`), source file, page, clause and quote, plus each detected conflict shown side-by-side for the engineer to decide.
3. **Questions** — only the missing / conflicting items, with recommendations and *why it matters*. Blocking questions gate the design basis. Engineer name is remembered in `localStorage`.
4. **Design basis** — the one-page basis (requirements, assumptions, calculations summary, deviations) that the engineer confirms or reopens with a reason.
5. **Design & 3D emulator** — interactive three.js cabinet view (orbit / zoom), hover any device for tag → rating → make → feeder → source clause → check status; click to select. Swap an ACB/MCCB rating, move an MCCB feeder, add or remove a spare — the studio **refuses** anything outside verified combinations (module budget 22M/panel, catalogue ratings, 125 % feeder rule, locked incomer). Right below: test levers (ambient, loading, altitude, clearing time, working distance) that re-run checks live with honest labels (`derating check`, `calculated value`, `safety estimate`, `design estimate only`, `certificate status: NOT CERTIFIED`). Tabs also show the generated SLD sheets, GA front view and door layouts.
6. **Documents & checks** — calculations (fixed formulas, grouped, labelled by claim type), compliance matrix (filterable 99-clause matrix for PCC#2, or the check list for provisional projects), BOM, nameplate schedule, technical specification, parameter register, questions & answers, print-ready design-basis review sheet.
7. **Review & release** — gate strip (blockers → basis → sign-off → release), engineer sign-off (must acknowledge failed checks as recorded deviations), withdraw sign-off, release / withdraw client issue, exports in **Draft** (always, DRAFT banner) and **Client issue** (locked until signed off *and* released), revision history and audit timeline.

**＋ New project** (`#/new`): type a requirement and/or drop PDF / XLSX / TXT / MD / CSV / JSON files. The reader (`backend/app/engine/extraction.py`) returns parameters with sources, raises conflict/missing questions, parses an XLSX load list into feeders, and builds a **provisional** starter model (panels, incomer, breaker groups, shipping sections) driven by `backend/app/engine/generic_view.py`. No values are invented; missing ones stay TBC.

---

## Preloaded demo — PCC#2

| | |
| --- | --- |
| Board | SIEPAN 8PU-L4.5/T3.5/F4.6, 415 V ±10 %, 3Ph 3W, 50 Hz, 4000 A incomer ACB 3WT, 50 kA / 1 s |
| Main bus | Al 2×2×160×10 mm; earth bus Al 1×50×10 mm; Form 4B type 6; internal arc 65 kA 300 ms; IP42 >1600 A / IP54 ≤1600 A |
| Layout | 9 panels (1 front + rear cable alley), widths 1000/850×5/630×2/730 = 7240 mm, depth 1360/1120 mm, height 2375 mm, zones base/cable/device/bus, 1M = 80 mm |
| Feeders | 19 rows: incomer 1F1 + 15 outgoing (13 power + 2 control transformers 7F3/8F3) + 3 EMPTY (7F1, 8F1, 9F1, 7M each); 8 spares in schedule; connected load 2325 kVA (93 %) |
| Sources | 13 documents, 67 parameters, 11 conflicts (CF-01…CF-11), 13 questions (Q-01…Q-05 blocking), 99-clause compliance matrix |
| Baseline state | Rev R0, readiness 32 %, 5 blocking questions open, checks: 6 pass, 2 fail (CHK-06 shipping at 1990 mm below 2400 mm; CHK-08 auxiliary busbar 5×5 mm), 1 open (CHK-01 awaiting Z_T) |

Calculations verified against the source numbers: transformer FLC 3478 A, IEC 60909 fault level 3478·1.05 / Z_T → 50.0 kA at Z_T = 7.30 % (threshold 7.304 %), 45.6 kA at 8.0 %, 58.4 kA at 6.25 %. Shipping split is exhaustively analysed — **no** solution exists at panel boundaries: best 3-section split 2700 / 2550 / 1990 mm, 4 sections impossible (min 2700 mm, max 2790 mm). Control transformer 2 kVA at 80 % loading.

A typical walkthrough: answer Q-01 (Z_T = 8.0 %) and Q-02 (aux busbar 25×3) → fault level and CHK-08 pass; answer Q-03, Q-04, Q-05 → confirm design basis → sign off with the failed-check acknowledgement → release client issue. Any later answer change, cleared answer, model edit or basis reopen invalidates sign-off, clears `issued` and opens a new revision.

---

## Architecture

```
vercel.json             Vercel Services: `web` (Vite, root web/) + `api` (FastAPI, root backend/, entrypoint app.main:app)
backend/
  .python-version       Python 3.12 on Vercel
  requirements.txt      runtime dependencies only (installed by Vercel)
  app/
    main.py             FastAPI endpoints, POST /api/mcp, local static SPA serving
    store.py            pluggable persistence (KV REST or local JSON), lifecycle, sign-off/release gating, model actions
    mcp_server.py       stdio + HTTP JSON-RPC 2.0 MCP server (zero dependencies) with 11 tools
    engine/
      calculations.py   plain fixed formulas (FLC, fault, shipping, derating, arc screening, temp rise, CT, …)
      view.py           computed view for the curated pcc2 template
      generic_view.py   computed view for new/provisional projects
      extraction.py     PDF/XLSX/TXT readers, 18 regex rules, load-list parser, questions, starter model builder
      drawings.py       generic SLD sheets, GA front view, door wrappers, 3D scene data (SVG generated server-side)
      door.py           door layout in mm (shared by door SVG and three.js emulator)
      drafting.py       A3 / A4 sheet furniture (frames, grid, copyright, title blocks) + drafting primitives
      symbols.py        ST031 symbol & component library (catalogue, draw(id), SLD / DL / GA glyphs)
      golden_common.py  sheet metadata context, index body, feeder / CT / rating helpers, drawing-standard loader
      golden_ga.py      GA series — index + 2 front-view / PFP sheets with internal component layout
      golden_ga_detail.py  compartment layouts (ACB full/compact/narrow, MCCB, control transformer)
      golden_dl.py      DL series — index, 2 legend sheets, 4 door-layout sheets (D21–D29, D1/D2)
      golden_np.py      NP / NPL series — nameplate details (N007) and nameplate list (N117)
      golden_sld.py     SLD series — index, legend sheet, 5 feeder sheets with summary tables
      sheetbook.py      unified sheet book (19 sheets for Item 110, computed for other boards): meta(), groups(), door_sheet(), render_svg(), pdf_bytes()
      knowledge.py      studio memory: iteration lessons, learned house answers (carry-forward), review feedback
      documents.py      spec, compliance/BOM/nameplate/parameter/question CSVs, review sheet HTML, DRAFT/ISSUED banner
      dxf_export.py     R2010 DXF export — golden GA/SLD sheets at A3 1:1 for data-set projects, generic layout otherwise
    seed_data/          pcc2.json (curated demo), compliance_base.json (parsed 99-row matrix),
                        drawing_standard.json (ST031 set, sheet areas, door schedule, pages, legend wording),
                        knowledge.json (seeded lessons from iterations)
    tests/test_studio.py  30 pytest tests
docs/                   DRAWING_STANDARD.md (19-sheet drawing standard), SYMBOL_LIBRARY.md (symbol catalogue),
                        KNOWLEDGE.md (lessons, learned answers, review feedback)
  data/projects/        local dev project JSON + baseline (gitignored)
requirements-dev.txt    -r backend/requirements.txt + pytest + httpx (local only)
run.sh                  local launcher (web + API, or --mcp for stdio)
tools/build_seed.py     regenerates seed_data/pcc2.json from the source documents
web/                    React 18 + TypeScript + Vite 5 + three.js + hand-written CSS
extracted/              plain-text extraction of the attached PDFs/XLSX for provenance (gitignored)
```

Design decisions worth knowing:

- **Versioned JSON model.** Each project is one JSON document: `meta` (revision, status, sign-off, issue), `documents`, `parameters`, `conflicts`, `questions`, `answers`, `designBasis`, `model` (panels, modules, busbars, aux supply, shipping sections, levers), `compliance`, `audit`, `revisions`. Every mutation bumps the revision via a lock-protected store and appends an audit entry.
- **Pluggable persistence (`store.py`).** IO goes through `_read_raw` / `_write_raw` / `_exists` / `_names`. If a KV store is configured (`KV_REST_API_*` / `UPSTASH_REDIS_REST_*` / `SDS_KV_*`), values are stored in Redis-compatible REST KV under keys `sds:<name>` with an index set `sds:names` (stdlib `urllib`, no extra dependency). Otherwise JSON files are used in `SDS_DATA_DIR` / `backend/data/projects` (or `/tmp/sds-data/projects` when `VERCEL` is set, because the serverless bundle is read-only). The active backend is resolved at call time so tests can monkeypatch `store.DATA`.
- **Rules live in `store.apply_model_action`.** `swap_rating`, `add_spare`, `remove_spare`, `move_feeder`, `reset_project`, `set_lever`. Refusals raise `RuleError` → HTTP 409 `{kind: "refused", detail}`. Gated actions (client-issue export without sign-off/release) raise `PermissionError` → HTTP 403 `{kind: "gated"}`.
- **Sign-off gating.** Requires confirmed design basis and zero blocking questions; failed checks require `acknowledge=true` and are recorded with the sign-off. `issue` requires a signed revision. Export `mode=issue` requires signed **and** released; draft exports always carry a DRAFT banner (seed/issue check is per revision).
- **Drafts vs issue.** The banner reads `ISSUED` only when the project is released for client issue *and* signed; otherwise `DRAFT`. The preview endpoints (`documents/spec`, `documents/review` with `?issued=true`) fall back to the DRAFT banner if the revision isn't signed and released, while `/export/{kind}?mode=issue` is refused with HTTP 403 `{kind:"gated"}`.
- **Emulator truths.** The 3D scene is generated from `door_layouts` (the same mm data that draws the door SVGs): cabinets, door devices, breaker strips, floor grid, panel labels, raycast hover tooltip, selection outline. It cannot certify a design — the certificate-status card always says **NOT CERTIFIED** (PCC#2 is 4000 A; spec §3.3.6 requires boards ≥ 2500 A to be fully type tested), and the gate note repeats this.
- **Claim labels everywhere.** Calculated value · Derating check · Design estimate only · Safety estimate · Coordination study · Certificate status. Arc-flash figures are box-model screening only, not an IEEE 1584 study; derating factors are indicative, not a manufacturer table.
- **Internal names stay out of user-facing output.** UI strings, spec/review text, SVGs, CSVs, JSON export and DXF exports do not mention internal tools, libraries, protocols or AI providers. The Vite build also strips third-party library branding strings from the shipped JS chunk. (Browser-delivered JavaScript and the hosted server code cannot be truly hidden from a determined user; only secrets are protected, in environment variables.)

### API (all JSON unless noted)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | liveness |
| GET / POST | `/api/projects` | list / create (multipart `name`, `requirement`, `files`) |
| GET | `/api/projects/{pid}` | `{project, view, drawings, drawingGroups}` — full computed payload (19 sheet descriptors) |
| POST | `/api/projects/{pid}/reset` | restore R0 baseline |
| GET | `/api/projects/{pid}/scene` | 3D emulator scene data |
| POST | `…/questions/{qid}/answer` · `…/clear` | record / clear engineer answer |
| POST | `…/basis/confirm` · `…/basis/reopen` | confirm / reopen the one-page design basis |
| POST | `…/signoff` · `…/signoff/withdraw` | engineer sign-off / withdraw |
| POST | `…/issue` · `…/withdraw-issue` | release / withdraw client issue |
| POST | `…/levers/{key}` · `…/levers` | set one or many simulator levers |
| POST | `…/model/action` | `swap_rating` · `add_spare` · `remove_spare` · `move_feeder` · `reset_project` |
| GET | `…/drawings/{series}/{n}` | SVG sheet: `series` = `ga` (index + front pages) · `dl` (1–7) · `np` (1) · `nplist` (1) · `sld` (index + legend + feeder pages) — 19 sheets for the Item 110 data set, computed for any other board |
| GET | `…/drawings/sld/{n}` · `…/drawings/ga` · `…/drawings/door/{panel_id}` | aliases: SLD sheet, GA front view (SH 2), door-layout sheet for the panel's door type |
| GET | `…/drawings` | sheet list + grouped metadata (19 sheets: GA 3, DL 7, NP 2, SLD 7) |
| GET | `…/documents/spec?issued=` · `…/documents/review?issued=` | text specification, HTML review sheet |
| GET | `…/export/{kind}?mode=draft\|issue` | kinds: `spec`, `compliance`, `bom`, `nameplates`, `parameters`, `questions`, `review`, `json`, `drawings-pdf` (19-sheet A3/A4 PDF), `ga-dxf`, `sld-dxf` |
| POST | `…/feedback` | record an engineer review comment `{scope, target, note, engineer, severity}` in the project and studio memory |
| GET | `/api/memory` · POST `/api/memory/feedback/{id}` · POST `/api/memory/answers/{id}/forget` | studio knowledge: lessons, learned house answers, feedback; triage feedback; forget a learned answer |
| POST | `…/assistant` | optional Claude helper (reports not configured without a key) |
| POST | `/api/mcp` | remote JSON-RPC 2.0 tool endpoint (see below) |

Errors: 409 `{kind:"refused"}` rule refusal, 403 `{kind:"gated"}` release gate, 404 unknown project/question/export, 400 validation.

### MCP server (local stdio + hosted HTTP)

`backend/app/mcp_server.py` is a dependency-free JSON-RPC 2.0 server implementing MCP protocol `2024-11-05`. Tools: `list_projects`, `project_summary`, `calc_fault_level`, `derating_check`, `shipping_analysis`, `arc_flash_screening`, `compliance_summary`, `get_drawing`, `export_document` (`mode:"issue"` is refused unless signed and released), `record_feedback` and `studio_memory`.

**Learning across iterations.** The studio keeps a memory (`docs/KNOWLEDGE.md`): lessons learned from earlier reviews (`seed_data/knowledge.json`), engineer answers remembered from earlier projects and carried forward to matching questions of new projects (editable, with provenance, never confirming the design basis), and review comments recorded from the Design page / API / tools that are counted when they recur and triaged `open → applied / declined`. Any newly uploaded requirement is drawn with the same ST031 standard set, with pages, widths, clusters and schedules computed from its own model and `TBC` wherever the model has no value.

- **Local stdio:** `./run.sh --mcp`. Client config:

  ```json
  { "mcpServers": { "switchboard-design-studio": { "command": "/absolute/path/to/Testing/run.sh", "args": ["--mcp"] } } }
  ```

- **Hosted HTTP:** `POST https://<your-deployment>/api/mcp` with the same JSON-RPC bodies (`initialize`, `ping`, `notifications/initialized` → HTTP 202, `tools/list`, `tools/call`). Batch arrays and JSON-RPC parse errors are handled. The endpoint is not linked from the UI and serves no GET/SSE stream. Set `MCP_ACCESS_KEY` on Vercel and send `Authorization: Bearer <key>` (or `x-mcp-key: <key>`); without the variable the endpoint is open. Example:

  ```bash
  curl -s https://<your-deployment>/api/mcp \
    -H 'Content-Type: application/json' -H "Authorization: Bearer $MCP_ACCESS_KEY" \
    -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"calc_fault_level","arguments":{"transformer_kva":2500,"z_pct":6.25,"limit_ka":50}}}'
  ```

  An MCP client that supports Streamable HTTP can point at the same URL with that header; responses are plain `application/json`.

---

## Deploying to Vercel

The repository is pre-wired for [Vercel Services](https://vercel.com/docs/services) (public beta on all plans) through `vercel.json`:

- `web` service — root `web/`, framework `vite` (builds with `npm run build` to `web/dist`).
- `api` service — root `backend/`, framework `fastapi`, entrypoint `app.main:app`, Python 3.12 from `backend/.python-version`, dependencies installed from `backend/requirements.txt` (runtime only).
- Top-level rewrites: `/api/*` → `api` service (original path preserved — the FastAPI routes already start with `/api`), everything else → `web` service. The SPA uses hash routes, so no deep-link fallback is needed.

**What you (the account owner) must connect — one time:**

1. **Push the code to GitHub** (already prepared on branch `main`): `https://github.com/Jatin-personal/Switchboard_Design_Studio.git`. If your machine is not already authenticated with GitHub, run `gh auth login` or use a Personal Access Token when `git push` asks for a password.
2. **Import the repo in Vercel:** Vercel Dashboard → **Add New… → Project → Import Git Repository** → pick `Switchboard_Design_Studio`. Keep the root directory as the repository root; do **not** override Framework/Build/Output settings (they are declared per service in `vercel.json`). Deploy.
3. **Add persistent storage (required for durable, shared projects):** in the Vercel project → **Storage / Marketplace → Upstash for Redis** (free tier is enough) → connect it to the project for Production (and Preview if wanted). This injects `KV_REST_API_URL` and `KV_REST_API_TOKEN` automatically; no code change is needed. Without it the API still runs, but project state lives only in `/tmp` of an individual function instance (lost on cold starts and not shared between instances), so the demo may reset and newly created projects can disappear.
4. **Environment variables** (Vercel project → Settings → Environment Variables; apply to Production, and Preview if wanted):
   - `MCP_ACCESS_KEY` — **recommended**, any long random string; protects `POST /api/mcp`.
   - `ANTHROPIC_API_KEY` (and optionally `ANTHROPIC_MODEL`) — optional Claude helper; leave unset to keep the app fully self-contained.
   - KV variables come from step 3; set them manually only if you use another Redis-compatible REST store.
5. **Redeploy** after changing env vars (Deployments → … → Redeploy, or push a commit). Verify with:
   - `https://<your-deployment>/api/health` → `{"ok":true,...}`
   - `https://<your-deployment>/` → the studio loads and the PCC#2 demo appears
   - `POST https://<your-deployment>/api/mcp` with an `initialize` request → JSON-RPC result.

**Things to know about this hosting setup:**

- Vercel Services is in **beta**; the Python runtime and runtime entrypoint resolution are generally available. If a deployment ever rejects the `services` block, the fallback is two Vercel projects (the `web/` folder as a Vite project and the `backend/` folder as a FastAPI project with path `/api`), or a single project using a root `api/index.py` function — nothing in the application code depends on Services.
- The API function is stateless; with KV connected, state is shared across instances. There is no cross-instance lock, so simultaneous conflicting edits from two users are last-write-wins (acceptable for a prototype; the audit log records every accepted change).
- Put the Upstash Redis and the Vercel Function in nearby regions to keep per-request latency low. A project load performs several small KV REST calls (seed check, read, index).
- The serverless bundle includes `backend/app/seed_data` and the engine; `extracted/`, `web/node_modules`, `web/src`, `.venv` and tests are outside the `backend/` service root and are not shipped to the function.
- **Secrets:** only environment variables are secret. Never commit `.env` files (gitignored). The hosted Python code is not readable through the website, but it is not encrypted on Vercel's infrastructure; the repository must be made private on GitHub if the implementation is confidential.

---

## Honest limitations of this prototype

- **Not a certifier.** Nothing here is a type-test certificate, a coordination study or a substitute for an engineer's review. PCC#2 (4000 A) falls under spec §3.3.6 full type-testing (≥ 2500 A); the emulator only allows combinations inside the verified catalogue/arrangement in the model.
- **Deterministic extraction only by default.** 18 regex rules over PDF text layers and typed text; scanned/image-only PDFs are not OCR'd (they leave parameters TBC, which is surfaced as questions). XLSX parsing is heuristic. No drawing recognition. The optional Claude path only proposes values marked `ai` (shown as UNVERIFIED PROPOSAL).
- **Calculations are screening-grade.** Fault level ignores upstream impedance and uses `c = 1.05`; derating/altitude/arc-flash/temperature-rise are indicative factors or box-model estimates, each labelled as such. CT/control-transformer sizing uses standard rules of thumb recorded as assumptions.
- **Shipping analysis is exhaustive over panel boundaries** of the current panel widths and shows honestly that no valid 3-section split exists for 2400–3000 mm (the last section is 1990 mm, flagged as a failed check CHK-06 until the engineer resolves it — via acknowledged deviation or by changing the arrangement).
- **Exports** are TXT/CSV/HTML/JSON/DXF (ezdxf R2010, editable, internal exporter tags renamed to `SDS`). PDF/DWG conversion of the DXF and full CadQuery STEP geometry are not included; the 3D emulator uses three.js primitives generated from the same mm layout data. Door layout position (y) is clamped and flagged if a taller device would exceed the operating height.
- **The provisional starter model for new projects** is a coarse layout heuristic (incomer, breaker groups of 2–3 per panel, 22M padded with EMPTY, greedy shipping split ≤ 3000 mm) and is labelled PROVISIONAL until checked; its BOM is a single line pending the real BOM.
- **AI proposals**, when an Anthropic key is provided, are never auto-accepted. Without a key the assistant endpoint just reports `configured: false`.
- **Persistence and access.** Local mode uses JSON files with an in-process lock. Hosted mode uses the configured KV store. There is no user authentication/roles (the engineer name in the UI is self-declared and recorded in the audit log) and `/api/mcp` is protected only by the optional shared `MCP_ACCESS_KEY`; anyone with the site URL can use the UI. Do not treat the hosted demo as a multi-tenant production system.

---

## Tests

`.venv/bin/pytest backend/app/tests -q` → 18 tests covering: FLC/fault level, shipping analysis, derating/arc screening, seed baseline view, every panel's 22-module budget, the full questions → basis → sign-off → issue → invalidation flow (new revision after post-sign-off changes), model actions and refusals (rating swaps, spare add/remove, incomer/ACB locks, MCCB move, revision bumps), levers & reset, drawings from the model (door clamping after Q-06 = 1800 mm), all document/export formats and unknown export kind, that generated outputs name no internal tooling, extraction from requirement + XLSX, the generic new-project lifecycle end-to-end (including 10 exports), FastAPI endpoints via `TestClient` (file upload → generic project), the MCP tool handlers, the remote `/api/mcp` endpoint (initialize, notifications, tools/list, tools/call, gated issue export, batch, parse errors, `MCP_ACCESS_KEY` auth), and the KV storage adapter (seeding, mutations, new project, baseline reset — with an in-memory KV double).

The end-to-end browser pass (headless Chrome via puppeteer-core, not part of the repo) exercised: all 7 sections of the demo, answering Q-01…Q-05 in the UI, basis confirm, three.js rendering + hover tooltip, a refused 630 A spare in 7F (409, needs 8M but only 7M free), an accepted 250 A spare (becomes 7F4), SLD/GA/door tabs, documents tabs, sign-off with acknowledgement, client-issue release, and creating a new project from a typed requirement + uploaded text file.

---

## Data provenance

Source documents were extracted to `extracted/*.txt`; `backend/app/seed_data/compliance_base.json` is the parsed 99-row compliance matrix (31 PARTIAL, 23 MET, 14 NOT MET, 12 N/A, 11 EVIDENCE, 8 CONFLICT). `tools/build_seed.py` builds `backend/app/seed_data/pcc2.json` from those extractions, encoding sources (file, page, clause, quote) on each parameter and conflict. Demo timestamps sit in a fixed seed window; all later actions use real UTC time.
