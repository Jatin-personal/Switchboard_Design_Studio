# Symbol & component library

One reusable vocabulary of switchboard symbols, shared by the single line diagram
(SLD), the door layouts (DL) and the general arrangement internal layout (GA).
Every glyph is a pure-SVG function drawn from the issued ST031 drawing set; no
sheet re-draws a lamp, meter or breaker by hand.

* Source: `backend/app/engine/symbols.py` (registry `SYMBOL_SPECS`, `catalog()`,
  `draw(id, ...)`).
* Primitives and text helpers: `drafting.py` (`L`, `R`, `C`, `E`, `POLY`, `T`).
* `golden_sld.py` builds its legend and feeder drops from `SY.*`;
  `golden_dl.py` uses `golden_symbols.py` (sheet-level glyphs) which shares the same
  tag numbering; `golden_ga_detail.py` composes the GA pictograms from the
  `ga_*` entries and the same device geometry.

## Catalogue

| id | Family | Title | Reference tags | Used in |
| --- | --- | --- | --- | --- |
| `lamp` | Indication | Indicating lamp (capsule) | H1 H0 H4 H5–H15 3H7–3H9 4H7–4H9 | SLD DL |
| `tower_lamp` | Indication | Tower lamp | 1H7–1H9 2H7–2H9 | SLD DL |
| `selector` | Control | Selector switch, square escutcheon | S11 S12 S15 | SLD DL GA |
| `selector_2way` | Control | 2-way (local/remote) selector switch | S13 | SLD DL GA |
| `tnc` | Control | TNC switch (trip-neutral-close) | S14 | SLD DL GA |
| `emergency_stop` | Control | Emergency-stop mushroom push button | S0 | SLD DL GA |
| `push_button` | Control | Push button (trip circuit healthy) | S5 | SLD DL GA |
| `meter` | Metering | Panel meter (ammeter / voltmeter / MFM / hooter) | P1 P4 P21 H21 | SLD DL GA |
| `relay` | Protection | Protection / auxiliary relay | K55 K21 K56 | SLD DL GA |
| `annunciator` | Protection | 8-window annunciator | K29 | SLD DL GA |
| `hooter` | Protection | Electronic hooter | H21 | SLD DL GA |
| `ct` | Metering | Current transformer (3-core secondary) | T1–T3 T4–T6 | SLD |
| `bus_pt` | Metering | Bus potential transformer (single core) | T21–T23 | SLD GA |
| `transformer` | Power | Two-winding control transformer | 1T30 T30 | SLD GA |
| `acb` | Switching | Air circuit breaker, draw-out | Q10 3WT | SLD GA |
| `mccb` | Switching | Moulded-case circuit breaker | Q10 3VJ | SLD GA |
| `mpcb` | Switching | Motor protection circuit breaker | Q13 3RV | SLD GA |
| `mcb` | Switching | Miniature circuit breaker | MCB1 MCB2 | SLD |
| `fuse` | Switching | Fuse | F1 F2 | SLD schematics |
| `contactor` | Switching | Power contactor | K1 K2 Q20 | SLD schematics |
| `overload` | Protection | Thermal overload relay | F1 OL | SLD schematics |
| `vfd` | Power | Variable-frequency drive | VFD | SLD schematics |
| `soft_starter` | Power | Soft starter | SST | SLD schematics |
| `motor` | Power | Motor | M | SLD schematics |
| `terminal` | Connection | Terminal point | X | SLD schematics |
| `cable_arrow` | Connection | Feeder / cable end arrow | — | SLD |
| `ga_acb` | GA layout | GA internal pictogram — draw-out ACB | ACB | GA |
| `ga_mccb` | GA layout | GA internal pictogram — MCCB | MCCB | GA |
| `ga_mpcb` | GA layout | GA internal pictogram — MPCB | MPCB | GA |
| `ga_ctrl_trafo` | GA layout | GA internal pictogram — control transformer | 1T30 T30 | GA |

## API

```python
from app.engine import symbols as SY

for spec in SY.catalog():          # metadata only (id, family, title, tags, series)
    print(spec["id"], spec["title"])

svg = SY.draw("acb", x, y_top, label="Q10", rating="4000A", tag="3WT")   # SLD breaker
svg = SY.draw("relay", x, y, code="K55", model="P3U30")                   # relay box
svg = SY.draw("ga_acb", x, y, k=1.0, rating_mm=0)                         # GA pictogram
```

`draw(id)` without positional arguments renders the symbol at `(100, 100)` — handy
for legend sheets and catalogue previews. Unknown ids raise `KeyError`.

### Conventions

* Coordinates are the sheet units of the drawing model (1680 × 1188 A3 sheet,
  0.25 mm per unit). `x` is the left edge of the glyph, `y` the top edge, unless a
  function documents a centre point (e.g. `ct_circle`, `emergency_stop`,
  `selector_2way`).
* Sizes follow the sample: indicating lamp capsule 29.8 × 15.8, meter 40 × 24,
  selector square 15.8–16.3, 2-way selector 34–35, TNC 24, push button 24.5 × 15.8,
  emergency stop radius 7.9, relay 39.8 × 24, annunciator 32.2 × 29.8, hooter
  44.2 × 28.3, bus PT radius 14.4, control transformer radius 15.
* Line weights: 1.0–1.1 symbol outline, 0.8–0.9 internals, 0.6–0.7 centre marks;
  all strokes black on white (no colour fills except solid black dots / arrowheads).
* Each label is part of the glyph and can be switched off with `label=None` /
  `code=""` for legend use.

## Adding a symbol

1. Write a function `def glyph(x, y, ...) -> str` in `symbols.py` that returns SVG
   markup built from `drafting.py` primitives (`L`, `R`, `C`, `E`, `T`, …).
2. Register it with `_spec(id, family, title, tags, fn, series)` in `SYMBOL_SPECS`.
3. Use it from the drawing module instead of inline shapes (`golden_sld.py`,
   `golden_dl.py`, `golden_ga_detail.py`).
4. Add the id to the catalogue test in `backend/app/tests/test_studio.py`
   (`test_symbol_library_catalog_and_draw` verifies metadata and that every entry
   draws without error) and to the table above.

## Tests

* `test_symbol_library_catalog_and_draw` — catalogue ids, metadata, every symbol draws.
* `test_golden_sheet_content_ga_dl_np_sld` — GA compartments carry the device tags
  (K55 P3U30, VAJH13, K29, CDG11, HOOTER, T1–T3, Q13, 1T30/T30, MCB1/MCB2) and the
  SLD legend sheet carries the full symbol vocabulary.
* `test_generated_outputs_have_no_internal_tool_names` — no sheet, document or export names internal tools.