# Drawing standard — ST031 19-sheet set

Every sheet of the studio's drawing output is produced by the drawing model in
`backend/app/engine/` and follows the issued reference set
`UTILITY-PCT02-PCC02-EXIT ECR_GA_DL_NP_SLD_IT-110.pdf` (Item 110, 19 sheets,
issue 0 for approval).

The machine-readable standard lives in `backend/app/seed_data/drawing_standard.json`
(set `ST031`, sheet areas, title-block texts, door schedule, panel pages, SLD
pages, legend wording). The renderers only read that file and the design model —
no sheet geometry is hard-coded per project beyond the measured golden positions.

## Sheet order and drawing numbers

| Series | Sheets | Pages in merged PDF | Paper | Drawing number | Title block "Details" |
| --- | --- | --- | --- | --- | --- |
| GA — general arrangement | SH 1 index · SH 2 front view + PFP panels 1F–5F · SH 3 front view + PFP panels 6F–9F | 1–3 | A3 landscape | `(3)-ST031-F14` | FRONT VIEW+PFP |
| DL — door layout | SH 1 index · SH 2–3 legend · SH 4 D21–D23 · SH 5 D24–D26 · SH 6 D27–D29 · SH 7 D1/D2 | 4–10 | A3 landscape | `(3)-ST031-L05` | DOOR LAYOUT |
| NP — nameplate details | SH 1 details + board register | 11 | A4 portrait | `(4)-ST031-N007` | NAMEPLATE DETAILS |
| NPL — nameplate list | SH 1 schedule (16 feeders) | 12 | A4 portrait | `(4)-ST031-N117` | NAMEPLATE LIST |
| SLD — single line diagram | SH 1 index · SH 2 legend · SH 3 incomer 1F1 + 2F1/2F2 · SH 4 3F1/3F2/4F1/5F1 · SH 5 6F1/6F2/7F2/7F3 · SH 6 8F2/8F3/9F2/9F3 · SH 7 9F4 | 13–19 | A3 landscape | `(3)-ST031-S14` | SINGLE LINE DIAGRAM |

Drawing coordinates: A3 sheets are 1680 × 1188 units (420 × 297 mm at 0.25 mm/unit),
A4 sheets are 1190 × 1684 units (210 × 297 mm). The merged PDF
(`/export/drawings-pdf`) places every sheet at its true paper size.

## Sheet furniture (`drafting.py`)

* Outer frame, inner frame, 10 × 5 reference grid (1–10 across, A–E down), vertical
  copyright notice on the left, title block across the bottom.
* A3 title block: revision/issue strip, date/prep/checked, client / project /
  consultant, P.O. / release date / S.O. / item / qty, description / work / details,
  segmented drawing number `(n)-ST031-<area>-<rev>` and SH box.
* A4 portrait title block: client / project / consultant / P.O. / item / qty /
  work / details / Drg. No. / Sh.no.
* DRAFT — FOR APPROVAL is printed until the engineer signs off **and** the revision
  is released for client issue; then the strip reads ISSUED FOR CLIENT.
* Pure black line work: no fills other than white/black, no `<pattern>`, no `<style>`
  blocks, no external fonts or images (vector-safe for PDF conversion and DXF import).

## Series rules

### GA — front view + panel fixing plan (`golden_ga.py`, `golden_ga_detail.py`)

* Front elevation to scale 0.1910 units/mm, floor line at y = 636.0 units; height
  2375 mm from base 0 to bus chamber top; zone limits 75 mm (base), 295 mm (device
  low), 2055 mm (bus chamber / device high).
* Every compartment is filled with the internal component layout
  (`golden_ga_detail.draw_compartment`): breaker device (3WT ACB full/compact/narrow,
  3VJ MCCB large/small, 3RV MPCB), ammeter/voltmeter/multifunction meter,
  selectors S11/S12/S13/S14, emergency stop S0, trip-circuit push button S5,
  indication lamp matrix, relays K55 P3U30 / K21 VAJH13 / K56 CDG11, annunciator
  K29, hooter H21, CT circles T1–T3 / T4–T6, control transformer 1T30/T30 with
  MPCB Q13 and MCB1/MCB2.
* Module scale: one tick every 80 mm (1M) down the left edge of the 7F/8F/9F
  dropper strips; notes read `ALL DIMENSIONS IN (mm). 1M = 80mm` and
  `***REFER NAME PLATE LIST`.
* Right column: feeder table (feeder type, rating, module, qty, remarks), notes,
  bottom cable entry table (B1–B2 / B3–B4, cable sizes) and the depth/panel legend.
* PFP under the elevation: panel fixing plan with top and bottom dimension chains,
  width row and depth groups; plan hatch, VTR louvres, board name plate and
  transport separation marks.

### DL — door layout (`golden_dl.py`)

* SH 1 index A–Z, SH 2–3 legends (power devices, meters, control devices, lamps,
  relays, hooter), SH 4–7 door schematics at 0.191 units/mm with header
  `FEEDER TYPE :` text and the door code in an oval.
* Door schedule (which door type carries which devices) is the `doors` block of
  `drawing_standard.json`; each panel's `doorType` maps to the door-layout sheet that
  carries it (D24 → sheet 5, D27/D29 → sheet 6, D1 → sheet 7).
* Doors show Q10 breaker (3WT nested frames for ACB, 3VJ handle for MCCB doors,
  Q13/Q12 MPCB for D2), tower lamps, lamp matrix, meters, selectors, relays and
  the schematic note bottom right.

### NP / NPL — nameplates (`golden_np.py`)

* N007 — eight plate details: TYPE-A 225 × 55, TYPE-B 105 × 37 (feeder no. /
  description / type / rating), TYPE-C 74 × 18, TYPE-D 52 × 18, TYPE-E 37 × 18,
  TYPE-F 105 × 37, selector plates G1–G4 (3SA) and G5–G7 (3SB1). Hole sizes,
  dimensions, letter heights, material `AL. ANODISED`, the board nameplate register
  (`REFER THE ATTACHED LIST`) and notes 1–3.
* N117 — nameplate list: one row per non-EMPTY feeder (16 rows), columns
  SL NO · FEEDER LOC · FEEDER TYPE · FEEDER RATING · DESCRIPTION · NP TYPE ·
  WIRING SCHEME · CABLE SIZE IN SQ.MM; `TYPE-A(BOARD NP)` header row,
  `TYPE-B (FDR NP)` per feeder, control transformers show `2KVA` and a blank cable.

### SLD — single line diagram (`golden_sld.py`)

* SH 1 index = GA index; SH 2 legend sheet with four columns: power devices / CT /
  bus PT / control transformers / numerical relay; meters, control devices and
  relays; indicating lamps; tower lamps and breaker-position lamps.
* SH 3–7: busbar line `415V AC ,4000A, 3PH,3W,50HZ,50KA FOR 1 SEC,AL`,
  `FROM SHEET-n` / `TO SHEET-n` continuation arrows, one drop per feeder at the
  measured x position, breaker symbol from the symbol library, CT circles and
  ratio/VA/class text, metering/protection cluster (full on 1F1, compact on the
  other feeders), control-transformer drops with `FROM INCOMER`, Q13, 1T30/T30,
  MCB1/MCB2 and `TO CONTROL BUS (B1–B2 / B3–B4)`.
* Summary table under the drops: FEEDER NO. / FEEDER TYPE / FEEDER RATING /
  WIRING DIAGRAM / CABLE SIZE(SQ.MM) / DESCRIPTION.

## Sheet book API (`sheetbook.py`)

| Function | Purpose |
| --- | --- |
| `meta(project)` | flat list of 19 sheets: `id` (`ga-1` …), `series`, `n`, `label`, `title`, `area`, `drawingNo`, `paper`, `pdfPage` |
| `groups(project)` | the same list grouped by series (toolbar / tabs) |
| `door_sheet(project, panel_id)` | door-layout sheet number for a panel's door type |
| `render_svg(project, kind, key)` | SVG for series `ga | dl | np | nplist | sld` (aliases `ga/front`, `door/{panel_id}`) |
| `pdf_bytes(project)` | merged 19-page PDF at A3 / A4 paper sizes |

HTTP: `GET /api/projects/{pid}/drawings/{series}/{n}` (plus aliases
`/drawings/ga`, `/drawings/sld/{n}`, `/drawings/door/{panel_id}`),
`GET /api/projects/{pid}/drawings` (list), `GET /api/projects/{pid}/export/drawings-pdf`
(`?mode=draft|issue`), DXF exports `ga-dxf` (GA sheets 2–3 at A3 1:1) and
`sld-dxf` (SLD sheets 3–7 at A3 1:1).

## Applying the standard to any new project

The standard is not tied to the sample data set. Every project model produced
from a newly uploaded requirement is drawn with the same engine:

* **Pages are computed from the model** — GA front-view sheets are split at
  ~4700 mm of panels (the Item 110 data set keeps its sample split: 1F–5F, 6F–9F);
  SLD feeder sheets carry up to 3 feeders on the first sheet (the incomer takes the
  wide metering cluster) and up to 4 on the following sheets; the nameplate list
  row pitch adapts to the number of feeders. The sheet count is
  `1 + GA pages + 7 DL + 2 NP + 2 + SLD feeder pages` (19 for the sample).
* **Sample-only positions stay with the sample** — measured drop x positions,
  busbar heights and table columns are used sheet by sheet only when the project is
  the Item 110 data set; other projects use the generic positions / even table
  columns for their own feeder count.
* **Unknowns stay TBC** — ratings, component codes, busbar, cable, item and work
  show `TBC` / `—`; the sample's numbers, item number (`110`) and work name are
  never borrowed for another project (`G.sheet_meta_vals`).
* **Internal component layout applies to every door type** — the compartment
  layout comes from the panel's door type in `drawing_standard.json`; a feeder
  door code overrides it only when it is a known door type (new projects carry
  `TBC` until the door schedule is confirmed).
* **Module scale on every panel** for non-sample projects (the sample prints it
  on the narrow 7F/8F/9F columns, as drawn in the golden set).
* **DXF and PDF** work for every project: `export/drawings-pdf` merges the
  project's own sheets, `ga-dxf` and `sld-dxf` carry the project's own sheets at
  A3 1:1.

Iteration lessons and learned answers / feedback that feed the next generation
are described in `docs/KNOWLEDGE.md`. The generic three-sheet renderer
(`drawings.py`, `door.py`) remains only for projects without a panel model.

## Verification

* `backend/app/tests/test_studio.py` — sheet-book structure (19 sheets, series
  order, paper sizes, drawing numbers), SVG well-formedness, PDF page count and
  sizes, sheet content (GA module scale and component tags, DL doors and legends,
  NP plate types, NPL 16 rows, SLD legend vocabulary and feeder tables), scrubbing
  of internal tool names from every sheet, API and MCP routing.
* Visual comparison against the rendered golden pages: write each sheet to
  `/tmp/golden/out/<series>_<nn>.svg/.png` and compare with the sample sheets.
* New-project test (`test_generic_project_gets_standard_drawing_set`): a project
  created from a typed requirement renders the ST031 set (14 sheets for a 2-panel
  starter board), shows `TBC` for unknown values and never shows the sample's
  item or work name.