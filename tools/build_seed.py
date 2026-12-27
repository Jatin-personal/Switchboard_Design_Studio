"""Builds backend/app/seed_data/pcc2.json from the extracted source documents.

The values are transcribed from the attached PCC#2 (Utility + PCT02, Exit ECR)
documents. Every extracted parameter carries a file / page / clause source so the
application can show provenance and engineers can audit it.
Run:  .venv/bin/python tools/build_seed.py
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "backend" / "app" / "seed_data" / "pcc2.json"

DIS = "Design Instruction Sheet.pdf"
CTS = "Customer Technical Specification.pdf"
LL = "Customer load list.xlsx"
SLD3 = "UTILITY-PCT02-PCC02-EXIT_ECR_SLD_IT-110_REV3.pdf"
GA5 = "UTILITY-PCT02-PCC02-EXIT_ECR_GA_REQUIREMENT_BASED_REV5.pdf"
GA2 = "UTILITY-PCT02-PCC02-EXIT_ECR_GA_FRONT_VIEW_PFP_REV2.pdf"
PKG = "UTILITY-PCT02-PCC02-EXIT_ECR_CLIENT_DOCUMENT_PACKAGE_DRAFT.pdf"
BOMF = "UTILITY-PCT02-PCC02-EXIT ECR_BOM_IT-110.pdf"
PLAN = "Switchboard Design Studio project plan.pdf"


def src(file, page=None, clause="", quote=""):
    return {"file": file, "page": page, "clause": clause, "quote": quote}


# ----------------------------------------------------------------------------
# Documents
# ----------------------------------------------------------------------------
documents = [
    {"id": "D01", "name": PLAN, "kind": "Brief", "pages": 6, "rev": "Draft",
     "date": "28.12.2026", "role": "brief", "status": "parsed",
     "note": "Project brief and trial context. Not a design input."},
    {"id": "D02", "name": DIS, "kind": "Design instruction", "pages": 13, "rev": "A",
     "date": "22.12.2026", "role": "instruction", "status": "parsed",
     "note": "Manufacturer technical details (4)-ST031-D002-A. P.O. 2300080969/118, item 10-120."},
    {"id": "D03", "name": CTS, "kind": "Specification", "pages": 24, "rev": "—",
     "date": "—", "role": "specification", "status": "parsed",
     "note": "Customer general specification for PCC and MCC (sections 1.0 to 6.2)."},
    {"id": "D04", "name": LL, "kind": "Load list", "pages": 1, "rev": "Dt-15.07.26",
     "date": "15.07.2026", "role": "loadlist", "status": "parsed",
     "note": "Utility+PCT02-PCC#2 feeder list - Exit ECR. 13 power feeders (8 spare)."},
    {"id": "D05", "name": SLD3, "kind": "SLD", "pages": 7, "rev": "REV3",
     "date": "10.11.2026", "role": "sld", "status": "current",
     "note": "Single line diagram, item 110, ST03 1 S1 4. Supersedes REV2."},
    {"id": "D06", "name": "UTILITY-PCT02-PCC02-EXIT_ECR_SLD_IT-110_REV2.pdf", "kind": "SLD",
     "pages": 7, "rev": "REV2", "date": "10.11.2026", "role": "sld", "status": "superseded",
     "note": "Superseded by REV3. Title-block amendments differ; feeder data unchanged."},
    {"id": "D07", "name": GA5, "kind": "GA", "pages": 2, "rev": "REV5",
     "date": "10.11.2026", "role": "ga", "status": "current",
     "note": "Requirement-based front view: height zones and shipping sections 2700 / 2550 / 1990 mm."},
    {"id": "D08", "name": "UTILITY-PCT02-PCC02-EXIT_ECR_GA_LAYOUT_STYLE_REV4.pdf", "kind": "GA",
     "pages": 1, "rev": "REV4", "date": "10.11.2026", "role": "ga", "status": "superseded",
     "note": "Layout style study. Superseded by REQ5."},
    {"id": "D09", "name": GA2, "kind": "GA", "pages": 2, "rev": "REV2",
     "date": "10.11.2026", "role": "ga", "status": "current",
     "note": "Front view, panel fixing plan, feeder and busbar schedule, door types."},
    {"id": "D10", "name": BOMF, "kind": "BOM", "pages": 12, "rev": "—",
     "date": "10.11.2026", "role": "bom", "status": "current",
     "note": "Bill of material, ST031-M113, per feeder."},
    {"id": "D11", "name": "UTILITY-PCT02-PCC02-EXIT ECR_GA_DL_NP_SLD_IT-110.pdf", "kind": "GA / door layout / nameplate / SLD",
     "pages": 19, "rev": "—", "date": "—", "role": "reference", "status": "current",
     "note": "Combined reference set (GA, door layouts D24/D27/D29/D1/D2, nameplate list, SLD)."},
    {"id": "D12", "name": PKG, "kind": "Client document package", "pages": 28, "rev": "R0 draft",
     "date": "28.12.2026", "role": "package", "status": "draft",
     "note": "Internal review draft: technical particulars, 99-item compliance matrix, test plan, BOM."},
    {"id": "D13", "name": "UTILITY-PCT02-PCC02-EXIT_ECR_CLIENT_DOCUMENT_PACKAGE_DRAFT (1).pdf",
     "kind": "Client document package", "pages": 28, "rev": "R0 draft", "date": "28.12.2026",
     "role": "duplicate", "status": "duplicate", "note": "Duplicate copy - not counted as a separate source."},
]

# ----------------------------------------------------------------------------
# Parameters (extracted, with provenance)
# ----------------------------------------------------------------------------
parameters = []


def P(key, category, label, value, unit="", source=None, status="found", required=False,
      conflict_id=None, alternatives=None, note=None):
    parameters.append({
        "id": f"P{len(parameters) + 1:02d}", "key": key, "category": category, "label": label,
        "value": value, "unit": unit, "source": source or {}, "status": status,
        "required": required, "conflictId": conflict_id,
        "alternatives": alternatives or [], "note": note or "",
    })


# --- System
P("system", "System", "System configuration", "3-phase, 3-wire AC, 50 ± 5% Hz", "",
  src(DIS, 2, "1.02.00", "Main System : 3-Phase, 3-Wire AC,50 ± 5% Hz"), required=True)
P("ratedVoltage", "System", "Rated operational voltage", "415 ± 10%", "V AC",
  src(DIS, 2, "1.03.00", "Rated operational voltage : 415 ± 10% V AC"), required=True)
P("insulationVoltage", "System", "Rated insulation voltage", "1000", "V",
  src(DIS, 2, "1.05.00", "Rated Insulation voltage : 1000 V"), required=True)
P("powerFreqWithstand", "System", "Power-frequency withstand voltage", "2.5", "kV",
  src(DIS, 2, "1.04.00", "Dry Frequency withstand voltage : 2.5 kV"), required=True)
P("impulseWithstand", "System", "Rated impulse withstand voltage", "8", "kV",
  src(DIS, 2, "1.06.00", "Rated Impulse voltage : 8 kV"), required=True)
P("neutral", "System", "Neutral system", "Solidly earthed", "",
  src(DIS, 2, "1.07.00", "Neutral system : Solidly Earthed"), required=True)
P("altitude", "System", "Altitude", "< 1000", "m",
  src(DIS, 2, "1.08.00", "Altitude : Less than 1000 meters."), required=True)
P("humidity", "System", "Relative humidity", "98", "%",
  src(DIS, 2, "1.09.00", "Humidity : 98%"), required=True)
P("faultLevel", "System", "System fault level", "50 kA for 1 s", "",
  src(DIS, 2, "1.10.00", "System fault level : 50 kA for 1 sec"), required=True)
P("referenceStandard", "System", "Reference standard", "IEC 61439 & IEC 61641", "",
  src(DIS, 2, "1.11.00", "Reference Standard : IEC 61439 & IEC 61641"), required=True)
P("ambient", "System", "Maximum ambient air temperature", "45", "°C",
  src(DIS, 2, "1.01.01", "Maximum ambient air temperature : 45° C"), status="conflict",
  required=True, conflict_id="CF-01",
  alternatives=[{"value": "50 °C", "source": src(CTS, 5, "2.4", "Design Ambient Temperatures - 50 Deg. C")}],
  note="Design instruction 1.01.01 = 45 °C; customer specification 2.4 = 50 °C.")
P("designAmbient", "System", "Reference ambient temperature for design", "45", "°C",
  src(DIS, 2, "1.01.02", "Reference ambient temperature for design : 45° C"), required=True)
P("transformerKva", "System", "Incoming transformer rating", "2500", "kVA",
  src(LL, 1, "Row 1", "Incomer | 2500 KVA | 4000A | ACB"), required=True)
P("transformerImpedance", "System", "Transformer impedance (Z_T)", "", "%",
  src(CTS, 5, "2.4 / 3.1.5", "Transformer impedance is not stated in the specification or load list"),
  status="missing", required=True, conflict_id="CF-08",
  note="Needed to verify the 50 kA fault level. Threshold is 7.30 % (c = 1.05).")
P("mainBusbarRating", "System", "Main busbar rated current", "4000", "A",
  src(DIS, 13, "Annexure A, row 11", "Utility+PCT02-PCC#2 | 4000 A | 2X2X160X10 | 1X50X10"), required=True)

# --- Construction
P("boardType", "Construction", "Switchboard type", "SIEPAN 8PU-L4.5/T3.5/F4.6, single front, rear cable alley", "",
  src(DIS, 2, "2.01.00", "Type of switchboard : SIEPAN 8PU-L4.5/T3.5/F4.6 Single front with Rear Cable Alley"), required=True)
P("mounting", "Construction", "Location / mounting", "Indoor, floor mounted, free standing", "",
  src(DIS, 2, "2.02.01-2.02.02", "Location : Indoor | Mounting : Floor (Free standing)"), required=True)
P("baseChannel", "Construction", "Base channel", "ISMC 75 mm", "",
  src(DIS, 2, "2.02.04", "Additional base channel for embedment in foundation : ISMC 75 mm"), required=True)
P("rearAccess", "Construction", "Rear access", "Bolted cover for 8PU-L4.5 (ACB) panels; hinged door for T3.5/F4.6", "",
  src(DIS, 3, "2.02.06", "Rear access : Bolted cover for 8PU-L4.5 (ACB) panels. Hinged door for T3.5/F4.6 (Non-Draw out) Single front panels."))
P("futureExtension", "Construction", "Future extension", "Both sides", "",
  src(DIS, 3, "2.02.07", "Future extension : Both Sides"))
P("clearance", "Construction", "Recommended clearance", "1500 front / 1000 rear", "mm",
  src(DIS, 3, "2.02.09", "1500 mm for front side of the board & 1000 mm for rear side of the board"), required=True)
P("ipRating", "Construction", "Degree of protection", "IP42 > 1600 A; IP54 up to 1600 A", "",
  src(DIS, 3, "2.03.00", "IP42 for above 1600 A and IP54 for up to 1600 A"), required=True)
P("paintInside", "Construction", "Paint shade (inside)", "RAL 7035 light grey", "",
  src(DIS, 3, "2.04.03", "Shade inside : Light Grey (No. RAL 7035)"))
P("paintOutside", "Construction", "Paint shade (outside)", "Incomer / bus coupler / adapter post office red (IS-5 shade 538); others RAL 7035", "",
  src(DIS, 3, "2.04.04", "For incomer, bus coupler & adapter panel shall be Post office red painted (IS-5 shade 538)..."))
P("paintProcess", "Construction", "Painting process", "Alkyd melamine epoxy base powder coating", "",
  src(DIS, 3, "2.04.02", "Material : Alkyd melamine epoxy base Powder Coating"), status="conflict",
  conflict_id="CF-06",
  alternatives=[{"value": "Epoxy paint, 7-tank pre-treatment, ≥ 60 µm (spec 3.13)",
                 "source": src(CTS, 17, "3.13", "two coats of high corrosion primer; epoxy paint RAL 7035... at least 60 micron")}])
P("nameplate", "Construction", "Nameplate", "Aluminium anodised, white letters on black", "",
  src(DIS, 3, "2.05.01-2.05.03", "Aluminum anodized / White letters on black background"))
P("sheetSteel", "Construction", "Sheet steel thickness", "Structure 3.0/2.5, top/bottom 2.0, covers 1.6, partitions 1.0, doors 1.6", "mm",
  src(DIS, 12, "Annexure II", "Structural 3.0/2.5 mm, top/bottom 2.0 mm, covers 1.6 mm, partitions 1.0 mm, doors 1.6 mm"),
  status="conflict", conflict_id="CF-07",
  alternatives=[{"value": "Min. 2.0 mm members/doors/covers; partitions 1.6 mm (spec 3.3.1)",
                 "source": src(CTS, 12, "3.3.1", "min. 2 mm thickness for all members including top sheet, bottom sheet, all doors and covers except partition walls which may be of 1.6 mm")}])
P("formOfSeparation", "Construction", "Form of separation", "Form 4B (Type-6), IEC 61439", "",
  src(DIS, 9, "8.00.08", "Panel shall comply to form-4B (Type-6)"), required=True)
P("internalArc", "Construction", "Internal arc containment", "65 kA for 300 ms at 415 V, IEC 61641", "",
  src(DIS, 9, "8.00.09", "internal arc containment as per IEC-61641(65kA for 300msec 415V)"), required=True)
P("seismic", "Construction", "Seismic suitability", "Seismic zone-3", "",
  src(DIS, 9, "8.00.03", "Switchboard shall be suitable for seismic zone-3"))
P("operatingHeight", "Construction", "Operating height (front drive)", "300 to 1900", "mm",
  src(DIS, 9, "8.00.05", "Min. and Max. operating height shall be 300mm and 1900mm respectively"), status="conflict",
  conflict_id="CF-03",
  alternatives=[{"value": "300 to 1800 mm (spec 3.1.4 / 3.3.11)",
                 "source": src(CTS, 6, "3.1.4", "Mounting height of various devices ... shall not exceed 1800 mm and shall not be lower than 300 mm")}],
  required=True)
P("dimensions", "Construction", "Overall dimensions (L × H × D)", "7240 × 2375 × 1360 / 1120 (+50 doors)", "mm",
  src(GA5, 1, "GA REV5", "Overall: 7240 x 2375 x 1360 mm (depth 1120 for panels 4 to 9); add 50 mm to length and depth for doors"), required=True)
P("heightZones", "Construction", "Height zones from floor", "Base 0–75; cable 75–295; device 295–2055; bus 2055–2375", "mm",
  src(GA5, 1, "GA REV5", "Height zones: base 0-75, cable chamber 75-295 (250 mm reserve), device zone 295-2055, bus chamber 2055-2375"))
P("shippingSections", "Construction", "Shipping sections", "2700 / 2550 / 1990", "mm",
  src(GA5, 1, "GA REV5", "SHIPPING SECTION 1: 2700 mm; SHIPPING SECTION 2: 2550 mm; SHIPPING SECTION 3: 1990 mm (BELOW 2400: DEVIATION)"),
  status="conflict", conflict_id="CF-09",
  alternatives=[{"value": "2.4 to 3.0 m per transport section (spec 3.3.8)",
                 "source": src(CTS, 13, "3.3.8", "Transport sections 2.4 to 3.0 m with gaskets and lifting hooks")}],
  required=True)
P("weight", "Construction", "Approximate weight", "", "kg",
  src(CTS, 19, "6.1 (a)", "GA sketch with overall dimensions, approximate weight and heat load"),
  status="missing", note="Not in current package. Needed for bid (spec 6.1 (a)).")
P("heatLoad", "Construction", "Heat load", "", "kW",
  src(CTS, 19, "6.1 (a)", "GA sketch with overall dimensions, approximate weight and heat load"),
  status="missing", note="Not in current package. Needed for bid (spec 6.1 (a)).")

# --- Busbars
P("mainBusbarSystem", "Busbars", "Main busbar system", "3 phase, 3 wire L1 / L2 / L3", "",
  src(DIS, 3, "3.01.01", "System : 3 Ph. 3 W L1, L2, L3"), required=True)
P("mainBusbar", "Busbars", "Main busbar material / size", "Aluminium 63401WP (IS 5082), 2 × 2 × 160 × 10 per phase", "mm",
  src(DIS, 4, "3.01.06-3.01.07", "Aluminium grade 63401WP as per IS:5082; cross-section refer Annexure A (2X2X160X10)"), required=True)
P("mainBusbarShortTime", "Busbars", "Main busbar short-time withstand", "50 kA for 1 s", "",
  src(DIS, 4, "3.01.02-3.01.03", "Rated short time withstand current : 50 kA; Duration : 1 sec"), required=True)
P("busbarTempRise", "Busbars", "Busbar temperature-rise limit", "45 K over 45 °C ambient", "",
  src(DIS, 4, "3.01.04", "Temperature rise limit : 45º C over an ambient of 45° C"), required=True)
P("busbarClearance", "Busbars", "Main busbar clearance", "25 phase-phase / 25 phase-earth", "mm",
  src(DIS, 10, "8.00.24", "Phase to phase - 25 mm, Phase to earth - 25 mm"), required=True,
  note="Customer specification 3.6 requires 14 mm minimum. 25 mm is the stricter value and meets both.")
P("earthBusbar", "Busbars", "Earth busbar", "Aluminium 1 × 50 × 10, 50 kA / 1 s, extended both sides", "mm",
  src(DIS, 4, "3.03.01-3.03.06", "Aluminum / 1x50x10 mm; 50 kA; 1 sec; cable chamber at bottom; extension both sides"), required=True)
P("auxBusbar", "Busbars", "Auxiliary busbar", "Copper 5 × 5 mm, 100 A (B1–B2 240 V AC, B3–B4 110 V AC)", "mm",
  src(DIS, 6, "4.08.01-4.08.03", "B1-B2 240 V AC; B3-B4 110 V AC; Copper / 5 mm x 5 mm; Rating 100 A"),
  status="conflict", conflict_id="CF-02", required=True,
  alternatives=[{"value": "Copper 25 × 3 mm minimum (spec 3.8.4)",
                 "source": src(CTS, 17, "3.8.4", "Copper auxiliary busbar at least 25 x 3 mm, separated from main busbar")}])
P("verticalBusbar", "Busbars", "Vertical busbar (non-ACB panel)", "Aluminium, size by works to suit rating & rise", "",
  src(DIS, 4, "3.04.00", "Rated current: as per actual; 50 kA for 1 sec; AL / to be decided by works based on rating & temperature rise"))

# --- Auxiliary supply
P("auxSpringCharging", "Auxiliary supply", "ACB spring charging motor supply", "240 V AC, aux bus B1–B2", "",
  src(DIS, 5, "4.01.00", "Voltage: 240 V AC; tapped from line side of incomer through control transformer; aux busbars B1, B2"))
P("auxControl", "Auxiliary supply", "ACB closing / tripping / indication supply", "110 V AC, aux bus B3–B4", "",
  src(DIS, 5, "4.02.00", "Voltage: 110 V AC; tapped from line side of incomer through control transformer; aux busbar B3, B4"))
P("auxVoltage", "Auxiliary supply", "Auxiliary supply voltage (general)", "240 V AC", "",
  src(DIS, 5, "4.01.01", "ACB Spring Charging Motor Voltage: 240 V AC"), status="conflict", conflict_id="CF-04",
  alternatives=[{"value": "230 V AC general (spec 2.1)",
                 "source": src(CTS, 5, "2.1", "415V Switchgear aux. power supply ... In general, 230VAC to be considered")}])
P("auxSource", "Auxiliary supply", "Auxiliary supply source", "Tapped from line side of incomer through control transformer", "",
  src(DIS, 5, "4.01.02", "Tapped From Line Side of Incomer through control Transformer."), status="conflict",
  conflict_id="CF-05",
  alternatives=[{"value": "Connected to incoming side of each incomer breaker; SLD REV3 shows transformers on feeders 7F3 / 8F3",
                 "source": src(CTS, 17, "3.8.1", "connected to incoming side of each incomer breaker")}],
  note="Instruction says tapped from incomer line side, but SLD REV3 draws 1T30 and T30 on outgoing feeders 7F3 and 8F3.")
P("controlTransformers", "Auxiliary supply", "Control transformers", "1T30: 415/240 V, 2 kVA (7F3); T30: 415/110 V, 2 kVA (8F3)", "",
  src(PKG, 26, "BOM lines 11-12", "Control transformer, 415/240 V AC 2 kVA 1T30 (7F3); 415/110 V AC 2 kVA T30 (8F3)"), required=True)
P("changeover", "Auxiliary supply", "Auxiliary supply changeover", "Automatic changeover required; not drawn", "",
  src(CTS, 17, "3.8.1.1", "Automatic changeover of auxiliary and control supplies with contactors and auto or manual switch"),
  status="missing", note="Not drawn on SLD REV3; no changeover scheme in package.")
P("spaceHeater", "Auxiliary supply", "Panel space heaters", "200 W L4.5 panels; 100 W T3.5 / F4.6 panels; 240 V AC", "W",
  src(DIS, 5, "4.06.04", "100 W for each front for T3.5/F4.6 panels & 200 W for L4.5 panels"))
P("handLamp", "Auxiliary supply", "Hand lamp socket", "240 V AC, 6/16 A, one per shipping section", "",
  src(DIS, 6, "4.07.00", "Voltage: 240 V AC; Rating: 6/16 A; Location: cable alley & one for each shipping section"))
P("illumination", "Auxiliary supply", "Panel illuminating lamp", "240 V AC, LED 5 W, one per shipping section", "",
  src(DIS, 6, "4.08.00", "LED/5 W; Location: cable alley & one for each shipping section"))

# --- Wiring & terminations
P("powerWiring", "Wiring & termination", "Power wiring", "FRLS Cu flexible, 1100 V, min. 4 mm²", "",
  src(DIS, 7, "5.01.00", "FRLS PVC insulated copper stranded flexible ... Insulation grade 1100 V; minimum 4 sq.mm"))
P("controlWiring", "Wiring & termination", "Control wiring", "FRLS Cu flexible, 1100 V; CT 2.5 mm²; PT/control/aux 1.5 mm²", "",
  src(DIS, 7, "5.02.00-5.03.00", "CT circuit 2.5 sq.mm; PT/control 1.5 sq.mm; Auxiliary circuit 1.5 sq.mm"))
P("interPanelWiring", "Wiring & termination", "Inter-panel wiring", "Within section at works; between sections by client at site", "",
  src(DIS, 7, "5.04.00", "Within shipping section: To be done at Works; Between shipping sections: By Client at site"))
P("cableEntry", "Wiring & termination", "Cable entry", "Bottom (power and control); glands & lugs client scope", "",
  src(DIS, 8, "6.02.00", "Power cable entry from: Bottom; Control cable entry from: Bottom; Glands / lugs: Client's scope"), required=True)
P("powerTerminals", "Wiring & termination", "Power terminals", "Fixed stud ≤ 100 A; busbar above 100 A", "",
  src(DIS, 8, "6.03.00", "Fixed Stud type for up to 100 A power feeder and busbar for above 100 A"))
P("controlTerminals", "Wiring & termination", "Control terminals", "Elmex KUT4 box clamp; CT disconnecting 2 × 6 mm²; 20 % spare", "",
  src(DIS, 8, "6.04.00", "Normal box clamp polyamide type (Elmex KUT 4 or equivalent); disconnecting CT terminal; 2x6 sq. mm"))
P("earthing", "Wiring & termination", "Earthing", "Earth bus hole each end; all doors earthed 2.5 mm² yellow-green; 5 × M8 per cable alley", "",
  src(DIS, 8, "6.05.00", "One hole with bolt & nut on earth busbar at each end; doors earthed with 2.5 sq. mm PVC yellow-green"))
P("spareTerminals", "Wiring & termination", "Spare terminals", "20", "%",
  src(DIS, 9, "8.00.02", "20% spare terminals shall be provided"))

# --- Feeders / load
P("governingFeeders", "Feeders", "Governing feeder list", "Approved Item 110 schedule / SLD REV3: 16 feeders (1 incomer + 15 outgoing)", "",
  src(SLD3, 3, "SLD SH 3–7", "1F1 incomer; 2F1 to 9F4 outgoing (15); 8 spare"),
  status="conflict", conflict_id="CF-11", required=True,
  alternatives=[{"value": "Customer load list Dt 15.07.26: 13 power feeders incl. incomer; 2 control transformers absent",
                 "source": src(LL, 1, "Sheet1", "Feeder list with 11 rows; 1250 A spare noted 'Changed from 1000A to 1250A'")}],
  note="Load list is dated 15.07.26; SLD REV3 (10.11.26) adds 7F3 and 8F3 control transformer feeders and splits feeders across 16 tags.")
P("feederCount", "Feeders", "Outgoing feeders", "15 (13 power + 2 control transformer)", "",
  src(SLD3, 3, "SLD SH 3–7", "13 power feeders + 2 control transformer feeders"), status="derived", required=True)
P("spareFeeders", "Feeders", "Spare feeders", "8 of 15 outgoing (53 %)", "",
  src(SLD3, 3, "SLD SH 3–7", "Spares: 2F2, 3F1, 3F2, 5F1, 7F2, 8F2, 9F3, 9F4"), status="derived", required=True)
P("connectedLoad", "Feeders", "Connected load", "2325", "kVA",
  src(LL, 1, "Sheet1", "Water 862.64 + DM 254.72 + Chiller 757.65 + Boiler 100 + Packaging 350 = 2325.01 kVA"), status="derived", required=True)
P("transformerFLC", "Feeders", "Transformer full-load current", "3478", "A",
  src(PKG, 11, "Calculation checks", "2500 kVA at 415 V: 2500000 / (sqrt3 x 415) = 3478 A"), status="derived", required=True)
P("t21t23", "Feeders", "T21–T23 device (incomer)", "CT 4000/5 A, 10 VA, Cl 1 (SLD SH 3)", "",
  src(SLD3, 3, "SLD SH 3", "T21-T23 3:4000/5A 10 VA Cl-1"), status="conflict", conflict_id="CF-10",
  alternatives=[{"value": "Bus PT 415/√3 / 110/√3, single core, Cl 1/3P (legend SH 2)",
                 "source": src(SLD3, 2, "Legend", "BUS PT 415V/SQRT3/110V/SQRT3, SINGLE CORE, CL 1/3P, T21-T23")},
                {"value": "Line PT and bus PT both required (spec 3.1.11)",
                 "source": src(CTS, 8, "3.1.11", "Line PT, Bus PT shall be provided")}])

# ----------------------------------------------------------------------------
# Conflicts
# ----------------------------------------------------------------------------
conflicts = [
    {"id": "CF-01", "parameterKey": "ambient", "questionId": "Q-02", "severity": "high",
     "title": "Design ambient temperature", "summary": "Design instruction 1.01.01 states 45 °C; customer specification 2.4 states 50 °C.",
     "sides": [{"label": "Design instruction 1.01.01", "value": "45 °C", "source": src(DIS, 2, "1.01.01", "Maximum ambient air temperature : 45° C")},
               {"label": "Customer specification 2.4", "value": "50 °C", "source": src(CTS, 5, "2.4", "Design Ambient Temperatures - 50 Deg. C")}],
     "impact": "Busbar temperature-rise limit (45 K over ambient), device derating and IP selection all depend on the design ambient."},
    {"id": "CF-02", "parameterKey": "auxBusbar", "questionId": "Q-03", "severity": "high",
     "title": "Auxiliary busbar cross-section", "summary": "Design instruction 4.08.02 specifies 5 × 5 mm Cu (25 mm²); customer specification 3.8.4 requires at least 25 × 3 mm Cu (75 mm²).",
     "sides": [{"label": "Design instruction 4.08.02", "value": "5 × 5 mm Cu, 100 A", "source": src(DIS, 6, "4.08.02", "Copper / 5 mm.x5 mm.")},
               {"label": "Customer specification 3.8.4", "value": "≥ 25 × 3 mm Cu", "source": src(CTS, 17, "3.8.4", "Copper auxiliary busbar at least 25 x 3 mm")}],
     "impact": "Compliance deviation at bid stage; affects auxiliary busbar rating and temperature rise."},
    {"id": "CF-03", "parameterKey": "operatingHeight", "questionId": "Q-06", "severity": "medium",
     "title": "Operating height limit", "summary": "Design instruction 8.00.05 allows 300–1900 mm; specification 3.1.4 and 3.3.11 cap breaker devices at 1800 mm.",
     "sides": [{"label": "Design instruction 8.00.05", "value": "300 to 1900 mm", "source": src(DIS, 9, "8.00.05", "Min. and Max. operating height shall be 300mm and 1900mm respectively")},
               {"label": "Customer specification 3.1.4 / 3.3.11", "value": "300 to 1800 mm", "source": src(CTS, 6, "3.1.4", "shall not exceed 1800 mm and shall not be lower than 300 mm")}],
     "impact": "Door device layout and compartment module sizing; 1800 mm is the stricter limit."},
    {"id": "CF-04", "parameterKey": "auxVoltage", "questionId": "Q-07", "severity": "medium",
     "title": "Auxiliary supply voltage", "summary": "Specification 2.1 gives 230 V AC in general; design instruction 4.x and SLD REV3 use 240 V AC (control transformers 415/240 V).",
     "sides": [{"label": "Customer specification 2.1", "value": "230 V AC", "source": src(CTS, 5, "2.1", "In general, 230VAC to be considered")},
               {"label": "Design instruction 4.01 / SLD", "value": "240 V AC", "source": src(DIS, 5, "4.01.01", "Voltage : 240 V AC")}],
     "impact": "Control transformer secondary voltage and all 240 V auxiliary components (heaters, lamps, sockets)."},
    {"id": "CF-05", "parameterKey": "auxSource", "questionId": "Q-08", "severity": "high",
     "title": "Auxiliary supply source / tapping point", "summary": "Specification 3.8.1 requires auxiliary and control transformers connected to the incomer line side. SLD REV3 draws 1T30 and T30 on outgoing feeders 7F3 and 8F3.",
     "sides": [{"label": "Customer specification 3.8.1", "value": "Incomer line side", "source": src(CTS, 17, "3.8.1", "connected to incoming side of each incomer breaker")},
               {"label": "SLD IT-110 REV3 SH 5–6", "value": "Outgoing feeders 7F3 / 8F3 (MPCB 3RV)", "source": src(SLD3, 5, "SLD SH 5–6", "7F3: Q13 7F3 3RV 4.5A-6.3A; 1T30 415/240V 2kVA")}],
     "impact": "Auxiliary supply is lost when the incomer is open if fed from outgoing feeders; conflicts with the single-line arrangement."},
    {"id": "CF-06", "parameterKey": "paintProcess", "questionId": "Q-09", "severity": "low",
     "title": "Painting process and thickness", "summary": "Specification 3.13 requires a seven-tank pre-treatment and epoxy paint ≥ 60 µm; instruction 2.04.02 specifies alkyd melamine epoxy powder coating.",
     "sides": [{"label": "Design instruction 2.04.02", "value": "Alkyd melamine epoxy powder coating", "source": src(DIS, 3, "2.04.02", "Material : Alkyd melamine epoxy base Powder Coating")},
               {"label": "Customer specification 3.13", "value": "Epoxy paint, ≥ 60 µm, 7-tank pre-treatment", "source": src(CTS, 17, "3.13", "at least 60 micron")}],
     "impact": "Paint process and DFT acceptance; client deviation if powder coating is retained."},
    {"id": "CF-07", "parameterKey": "sheetSteel", "questionId": "Q-10", "severity": "medium",
     "title": "Sheet steel thickness", "summary": "Specification 3.3.1 requires minimum 2.0 mm members, doors and covers with 1.6 mm partitions; Annexure II lists 1.6 mm covers/doors and 1.0 mm partitions.",
     "sides": [{"label": "Annexure II (instruction p.12)", "value": "Covers 1.6, partitions 1.0, doors 1.6 mm", "source": src(DIS, 12, "Annexure II", "Covers 1.6mm CRCA; Partition sheet & Barriers 1.0mm GI; Doors 1.6mm CRCA")},
               {"label": "Customer specification 3.3.1", "value": "Min. 2.0 mm; partitions 1.6 mm", "source": src(CTS, 12, "3.3.1", "min. 2 mm thickness ... except partition walls which may be of 1.6 mm")}],
     "impact": "Type-test validity or client deviation; affects enclosure cost and weight."},
    {"id": "CF-08", "parameterKey": "transformerImpedance", "questionId": "Q-01", "severity": "high",
     "title": "Fault level depends on transformer impedance", "summary": "The 50 kA / 1 s rating is stated everywhere, but the 2500 kVA transformer impedance is not given. Below 7.30 % the estimated fault level exceeds 50 kA.",
     "sides": [{"label": "Rated fault level (instruction 1.10)", "value": "50 kA for 1 s", "source": src(DIS, 2, "1.10.00", "System fault level : 50 kA for 1 sec")},
               {"label": "Transformer impedance", "value": "Not stated (6.25 % example → 58.4 kA)", "source": src(PKG, 11, "Calculation checks", "Z_T = 6.25 percent gives 58.4 kA ... Z_T needs at least 7.3 percent")}],
     "impact": "Below 7.30 % the estimated fault level exceeds the 50 kA rating; breaker Icu/Icw and busbar withstand would need review."},
    {"id": "CF-09", "parameterKey": "shippingSections", "questionId": "Q-05", "severity": "high",
     "title": "Shipping section length", "summary": "Specification 3.3.8 requires 2.4–3.0 m transport sections. The 7240 mm board is split 2700 / 2550 / 1990 mm at panel boundaries; the last section is 1990 mm, below 2400 mm.",
     "sides": [{"label": "GA REQ5 shipping sections", "value": "2700 / 2550 / 1990 mm", "source": src(GA5, 1, "GA REV5", "SHIPPING SECTION 3: 1990 mm (BELOW 2400: DEVIATION)")},
               {"label": "Customer specification 3.3.8", "value": "2.4 to 3.0 m per section", "source": src(CTS, 13, "3.3.8", "Transport sections 2.4 to 3.0 m")}],
     "impact": "Three contiguous sections at panel boundaries cannot all meet the range (see calculation); 4 sections are impossible (4 × 2400 > 7240)."},
    {"id": "CF-10", "parameterKey": "t21t23", "questionId": "Q-11", "severity": "medium",
     "title": "T21–T23: CT or bus PT?", "summary": "SLD SH 3 shows T21–T23 as a 4000/5 A CT; the legend SH 2 defines T21–T23 as a bus PT. Specification 3.1.11 requires line PT and bus PT.",
     "sides": [{"label": "SLD SH 3 (REV3)", "value": "CT 4000/5 A, 10 VA, Cl 1", "source": src(SLD3, 3, "SLD SH 3", "T21-T23 3:4000/5A 10 VA Cl-1")},
               {"label": "SLD SH 2 legend", "value": "Bus PT 415/√3 / 110/√3, Cl 1/3P", "source": src(SLD3, 2, "Legend", "BUS PT 415V/SQRT3/110V/SQRT3 ... T21-T23")}],
     "impact": "Metering voltage reference, relay voltage inputs and BOM quantity and type (line PT + bus PT missing)."},
    {"id": "CF-11", "parameterKey": "governingFeeders", "questionId": "Q-04", "severity": "high",
     "title": "Governing feeder list", "summary": "The customer load list (Dt 15.07.26) has 11 rows and 13 power feeders; SLD REV3 and the approved Item 110 schedule define 16 feeders, including two control-transformer feeders (7F3, 8F3) and 8 spares.",
     "sides": [{"label": "Customer load list Dt 15.07.26", "value": "13 power feeders (1 incomer + 5 loaded + 7 spare); no control transformers", "source": src(LL, 1, "Sheet1", "Final feeder qty Dt-15.07.26")},
               {"label": "SLD IT-110 REV3 / Item 110 schedule", "value": "16 feeders: 13 power + 2 control transformers + 1 incomer; 8 spare", "source": src(SLD3, 3, "SLD SH 3–7", "1F1; 2F1, 2F2; 3F1, 3F2; 4F1; 5F1; 6F1, 6F2; 7F2, 7F3; 8F2, 8F3; 9F2, 9F3, 9F4")}],
     "impact": "Feeder count, spares percentage, panel and compartment allocation, nameplate list and BOM quantities."},
]

# ----------------------------------------------------------------------------
# Questions
# ----------------------------------------------------------------------------
questions = [
    {"id": "Q-01", "key": "transformerImpedancePct", "title": "Transformer impedance", "type": "number", "unit": "%",
     "question": "What is the transformer impedance (Z_T)?",
     "why": "Below 7.30 % the estimated fault level exceeds the 50 kA rating. With c = 1.05 (IEC 60909), I_k = c × I_FLC / Z_T; I_FLC = 3478 A for 2500 kVA at 415 V. At 6.25 % → 58.4 kA; at 6 % → 60.9 kA; at 7.30 % → 50.0 kA.",
     "options": [{"value": 6.25, "label": "6.25 % (typical)"}, {"value": 7.3, "label": "7.30 % (threshold)"}, {"value": 8.0, "label": "8.0 % (design assumption)"}],
     "recommended": 8.0, "min": 0.5, "max": 20, "step": 0.05, "blocking": True, "conflictId": "CF-08",
     "sourceRefs": [src(PKG, 11, "Calculation checks", "Z_T needs at least 7.3 percent (1.05 x 3478 / 50 kA), before upstream impedance"),
                    src(CTS, 5, "2.4", "Transformer impedance is not stated")],
     "status": "open", "answer": None},
    {"id": "Q-02", "key": "ambientC", "title": "Design ambient temperature", "type": "choice", "unit": "°C",
     "question": "45 °C or 50 °C design ambient?",
     "why": "The instruction sheet and specification disagree. The busbar rise limit (45 K) is referenced to ambient, and device derating depends on it. The stricter client value is 50 °C.",
     "options": [{"value": 45, "label": "45 °C", "hint": "Design instruction 1.01.01"},
                 {"value": 50, "label": "50 °C", "hint": "Customer specification 2.4 — stricter"}],
     "recommended": 50, "blocking": True, "conflictId": "CF-01",
     "sourceRefs": [src(DIS, 2, "1.01.01", "Maximum ambient air temperature : 45° C"), src(CTS, 5, "2.4", "Design Ambient Temperatures- 50 Deg. C")],
     "status": "open", "answer": None},
    {"id": "Q-03", "key": "auxBusbar", "title": "Auxiliary busbar", "type": "choice", "unit": "",
     "question": "Auxiliary busbar: 5 × 5 mm or 25 × 3 mm minimum?",
     "why": "5 × 5 mm Cu is 25 mm²; the specification requires at least 25 × 3 mm (75 mm²). Retaining 5 × 5 mm is a client deviation; revising to 25 × 3 mm meets the specification.",
     "options": [{"value": "5x5", "label": "5 × 5 mm Cu", "hint": "Instruction 4.08.02 — 25 mm², deviation"},
                 {"value": "25x3", "label": "25 × 3 mm Cu minimum", "hint": "Spec 3.8.4 — 75 mm², compliant"}],
     "recommended": "25x3", "blocking": True, "conflictId": "CF-02",
     "sourceRefs": [src(DIS, 6, "4.08.02", "Copper / 5 mm.x5 mm."), src(CTS, 17, "3.8.4", "Copper auxiliary busbar at least 25 x 3 mm")],
     "status": "open", "answer": None},
    {"id": "Q-04", "key": "governingFeederList", "title": "Governing feeder list", "type": "choice", "unit": "",
     "question": "Which feeder list governs the design?",
     "why": "The customer load list (Dt 15.07.26) has 13 power feeders and no control transformers. SLD REV3 / the approved Item 110 schedule has 16 feeders including 7F3 and 8F3 (2 kVA control transformers) and 8 spares. Feeder count drives panels, nameplates, BOM and compliance (spares).",
     "options": [{"value": "sld", "label": "Approved Item 110 schedule / SLD REV3", "hint": "16 feeders incl. 2 control transformers; 8 spare — recommended"},
                 {"value": "loadlist", "label": "Customer load list Dt 15.07.26", "hint": "13 power feeders only; misses 7F3 / 8F3"},
                 {"value": "reconcile", "label": "Reconcile before issue", "hint": "Hold documents; raise query to client"}],
     "recommended": "sld", "blocking": True, "conflictId": "CF-11",
     "sourceRefs": [src(LL, 1, "Sheet1", "Final feeder qty Dt-15.07.26"), src(SLD3, 1, "SLD SH 1", "SH 3–7 feeder schedule (REV3)")],
     "status": "open", "answer": None},
    {"id": "Q-05", "key": "shippingSections", "title": "Shipping sections", "type": "choice", "unit": "",
     "question": "Are 2.4 to 3.0 m shipping sections mandatory for a PCC?",
     "why": "Three contiguous sections of the 7240 mm board at panel boundaries are 2700 / 2550 / 1990 mm. The last is below 2400 mm. No 3-section split at panel boundaries can satisfy all limits, and 4 sections are impossible (4 × 2400 = 9600 > 7240).",
     "options": [{"value": "mandatory", "label": "Mandatory — raise deviation for 1990 mm section", "hint": "Spec 3.3.8 applies; client approval needed"},
                 {"value": "not_mandatory", "label": "Not mandatory for a PCC — record deviation", "hint": "Accept 1990 mm section with note"},
                 {"value": "split", "label": "Allow non-panel-boundary split (3 × 2413 mm)", "hint": "Splits a panel; needs factory agreement"}],
     "recommended": "mandatory", "blocking": True, "conflictId": "CF-09",
     "sourceRefs": [src(GA5, 1, "GA REV5", "SHIPPING SECTION 3: 1990 mm (BELOW 2400: DEVIATION)"), src(CTS, 13, "3.3.8", "Transport sections 2.4 to 3.0 m")],
     "status": "open", "answer": None},
    {"id": "Q-06", "key": "operatingHeightMm", "title": "Operating height limit", "type": "choice", "unit": "mm",
     "question": "Maximum operating height: 1800 mm or 1900 mm?",
     "why": "Specification 3.1.4 / 3.3.11 limits breaker device height to 1800 mm from floor; the design instruction 8.00.05 allows up to 1900 mm. 1800 mm is the stricter value.",
     "options": [{"value": 1800, "label": "1800 mm max", "hint": "Spec 3.1.4 / 3.3.11 — stricter"},
                 {"value": 1900, "label": "1900 mm", "hint": "Instruction 8.00.05 — deviation"}],
     "recommended": 1800, "blocking": False, "conflictId": "CF-03",
     "sourceRefs": [src(DIS, 9, "8.00.05", "Min. and Max. operating height shall be 300mm and 1900mm respectively"), src(CTS, 6, "3.1.4", "shall not exceed 1800 mm")],
     "status": "open", "answer": None},
    {"id": "Q-07", "key": "auxVoltage", "title": "Auxiliary supply voltage", "type": "choice", "unit": "V",
     "question": "Auxiliary supply: 230 V AC or 240 V AC?",
     "why": "The specification gives 230 V AC in general; the design instruction and SLD use 240 V AC (control transformers 415/240 V, 2 kVA).",
     "options": [{"value": 230, "label": "230 V AC", "hint": "Spec 2.1 general"},
                 {"value": 240, "label": "240 V AC", "hint": "Instruction 4.x and SLD REV3"}],
     "recommended": 240, "blocking": False, "conflictId": "CF-04",
     "sourceRefs": [src(CTS, 5, "2.1", "230VAC to be considered"), src(DIS, 5, "4.01.01", "Voltage : 240 V AC")],
     "status": "open", "answer": None},
    {"id": "Q-08", "key": "auxSource", "title": "Auxiliary supply source", "type": "choice", "unit": "",
     "question": "Should the control transformers be fed from the incomer line side or from outgoing feeders 7F3 / 8F3?",
     "why": "Specification 3.8.1 requires connection to the incomer line side. SLD REV3 draws 1T30 and T30 downstream of outgoing MPCBs 7F3 and 8F3 — the auxiliary supply would be lost when the incomer is open.",
     "options": [{"value": "incomer_line", "label": "Incomer line side", "hint": "Spec 3.8.1 — recommended"},
                 {"value": "outgoing_feeders", "label": "Outgoing feeders 7F3 / 8F3", "hint": "As drawn on SLD REV3 — deviation"}],
     "recommended": "incomer_line", "blocking": False, "conflictId": "CF-05",
     "sourceRefs": [src(CTS, 17, "3.8.1", "connected to incoming side of each incomer breaker"), src(SLD3, 5, "SLD SH 5", "Q13 7F3 3RV ... 1T30")],
     "status": "open", "answer": None},
    {"id": "Q-09", "key": "paintProcess", "title": "Painting process", "type": "choice", "unit": "",
     "question": "Painting: epoxy paint ≥ 60 µm or alkyd melamine epoxy powder coating?",
     "why": "Specification 3.13 requires seven-tank pre-treatment and epoxy paint at least 60 µm; the instruction specifies powder coating with no DFT.",
     "options": [{"value": "epoxy_60", "label": "Epoxy paint, 60 µm min", "hint": "Spec 3.13 — compliant"},
                 {"value": "powder", "label": "Alkyd melamine epoxy powder", "hint": "Instruction 2.04.02 — deviation"}],
     "recommended": "epoxy_60", "blocking": False, "conflictId": "CF-06",
     "sourceRefs": [src(DIS, 3, "2.04.02", "Alkyd melamine epoxy base Powder Coating"), src(CTS, 17, "3.13", "at least 60 micron")],
     "status": "open", "answer": None},
    {"id": "Q-10", "key": "sheetSteel", "title": "Sheet steel thickness", "type": "choice", "unit": "",
     "question": "Sheet steel: 2.0 mm members / 1.6 mm partitions or Annexure II (1.6 mm covers, 1.0 mm partitions)?",
     "why": "Specification 3.3.1 requires 2.0 mm minimum for members, doors and covers, with 1.6 mm partitions. Annexure II is thinner. Retaining Annexure II needs a client deviation or type-test evidence.",
     "options": [{"value": "spec_2mm", "label": "2.0 mm members, 1.6 mm partitions", "hint": "Spec 3.3.1 — compliant"},
                 {"value": "annexure_ii", "label": "Annexure II (1.6 mm covers, 1.0 mm partitions)", "hint": "Instruction — deviation"}],
     "recommended": "spec_2mm", "blocking": False, "conflictId": "CF-07",
     "sourceRefs": [src(DIS, 12, "Annexure II", "Covers 1.6mm CRCA; Partition sheet 1.0mm GI"), src(CTS, 12, "3.3.1", "min. 2 mm thickness")],
     "status": "open", "answer": None},
    {"id": "Q-11", "key": "t21t23", "title": "T21–T23 device", "type": "choice", "unit": "",
     "question": "Is T21–T23 a CT, a bus PT, or should both line PT and bus PT be provided?",
     "why": "SLD SH 3 shows T21–T23 as a 4000/5 A CT; legend SH 2 calls it a bus PT. Specification 3.1.11 requires line PT and bus PT. Neither PT is drawn on the SLD.",
     "options": [{"value": "both_pt", "label": "Line PT + bus PT", "hint": "Spec 3.1.11 — recommended; add to SLD and BOM"},
                 {"value": "bus_pt", "label": "Bus PT only", "hint": "Legend SH 2"},
                 {"value": "ct", "label": "CT 4000/5 A", "hint": "SLD SH 3 — non-compliant with 3.1.11"}],
     "recommended": "both_pt", "blocking": False, "conflictId": "CF-10",
     "sourceRefs": [src(SLD3, 3, "SLD SH 3", "T21-T23 3:4000/5A 10VA Cl-1"), src(SLD3, 2, "Legend", "BUS PT ... T21-T23"), src(CTS, 8, "3.1.11", "Line PT, Bus PT shall be provided")],
     "status": "open", "answer": None},
    {"id": "Q-12", "key": "weightHeat", "title": "Weight and heat load", "type": "choice", "unit": "",
     "question": "Weight and heat load are missing from the bid package. Use a design estimate or wait for manufacturer data?",
     "why": "Specification 6.1 (a) requires approximate weight and heat load in the GA sketch. Neither is in the current package.",
     "options": [{"value": "estimate", "label": "Use design estimate", "hint": "Labelled estimate only — confirm with factory"},
                 {"value": "manufacturer", "label": "Manufacturer data to follow", "hint": "Keep item open"}],
     "recommended": "estimate", "blocking": False, "conflictId": None,
     "sourceRefs": [src(CTS, 19, "6.1 (a)", "GA sketch with overall dimensions, approximate weight and heat load"), src(PKG, 13, "Documents", "weight and heat load missing")],
     "status": "open", "answer": None},
    {"id": "Q-13", "key": "controlTransformerSizing", "title": "Control transformer sizing", "type": "choice", "unit": "",
     "question": "Control transformer sizing calculation is not produced. Use 2 kVA each as scheduled or provide a detailed calculation?",
     "why": "Specification 3.8.2.3 requires a control transformer sizing calculation with the switchboard drawing. The 240 V transformer also carries the space heaters (1.5 kW total).",
     "options": [{"value": "estimate", "label": "Use 2 kVA each as scheduled", "hint": "Record as assumption; verify heater load on 240 V transformer"},
                 {"value": "calc", "label": "Provide detailed sizing calculation", "hint": "Keep item open until calculation is issued"}],
     "recommended": "estimate", "blocking": False, "conflictId": None,
     "sourceRefs": [src(CTS, 17, "3.8.2.3", "Control transformer sizing calculation with switchboard drawing"), src(PKG, 11, "Calculation checks", "Control transformer sizing ... Not calculated")],
     "status": "open", "answer": None},
]

# ----------------------------------------------------------------------------
# Required-input checklist
# ----------------------------------------------------------------------------
checklist = [
    {"id": "K01", "label": "Rated voltage, frequency and system earthing", "parameterKey": "ratedVoltage", "questionId": None},
    {"id": "K02", "label": "System fault level and duration", "parameterKey": "faultLevel", "questionId": None},
    {"id": "K03", "label": "Incoming transformer rating", "parameterKey": "transformerKva", "questionId": None},
    {"id": "K04", "label": "Transformer impedance", "parameterKey": "transformerImpedance", "questionId": "Q-01"},
    {"id": "K05", "label": "Design ambient temperature", "parameterKey": "ambient", "questionId": "Q-02"},
    {"id": "K06", "label": "Altitude and humidity", "parameterKey": "altitude", "questionId": None},
    {"id": "K07", "label": "Ingress protection", "parameterKey": "ipRating", "questionId": None},
    {"id": "K08", "label": "Main busbar material, size and rating", "parameterKey": "mainBusbar", "questionId": None},
    {"id": "K09", "label": "Auxiliary busbar", "parameterKey": "auxBusbar", "questionId": "Q-03"},
    {"id": "K10", "label": "Governing feeder list", "parameterKey": "governingFeeders", "questionId": "Q-04"},
    {"id": "K11", "label": "Shipping section plan", "parameterKey": "shippingSections", "questionId": "Q-05"},
    {"id": "K12", "label": "Enclosure dimensions and layout", "parameterKey": "dimensions", "questionId": None},
    {"id": "K13", "label": "Form of separation and internal arc", "parameterKey": "formOfSeparation", "questionId": None},
    {"id": "K14", "label": "Operating height limit", "parameterKey": "operatingHeight", "questionId": "Q-06"},
    {"id": "K15", "label": "Weight and heat load", "parameterKey": "weight", "questionId": "Q-12"},
    {"id": "K16", "label": "Control transformer sizing", "parameterKey": "controlTransformers", "questionId": "Q-13"},
]

# ----------------------------------------------------------------------------
# Design model
# ----------------------------------------------------------------------------
MAKES = {
    "acb": "Siemens", "mccb": "Siemens", "mpcb": "Siemens", "make_ct": "Kappa / Kalpa / Indusree / Pragati",
    "make_pt": "Kappa / Kalpa / Indusree / Pragati", "make_ctrl_trafo": "Indusree / Adroit / Kalpa / Kappa / Anu",
    "make_mfm": "Satec", "make_relay": "Siemens / Schneider", "make_master_trip": "Siemens / Alstom / ABB",
    "make_sef": "Alstom", "make_meter": "AEI / IMP / MECO / Rishab", "make_pushbutton": "Siemens",
    "make_selector": "Siemens / Kaycee / Salzer / Alstom", "make_terminals": "Connectwell / Elmex / Phoenix / Wago",
    "make_lugs": "Dowells", "make_wire": "Polycab / KEI / Universal", "make_annunciator": "Aplab / L&T / Procon / Minilec / Control & Dynamic",
    "make_hooter": "Getco / Kheraj / Edision / Kakku", "make_socket": "Anchor / Reputed",
}

panels = [
    {"id": "1F", "number": 1, "name": "Incomer", "widthMm": 1000, "depthMm": 1360, "type": "L4.5 (8PU)", "shippingSection": 1,
     "doorType": "D24", "paint": "Post office red (IS-5 shade 538)", "paintHex": "#b3261e", "heatersW": 200, "louvres": "VL / VB"},
    {"id": "2F", "number": 2, "name": "Chiller / spare", "widthMm": 850, "depthMm": 1360, "type": "L4.5 (8PU)", "shippingSection": 1,
     "doorType": "D27", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 200, "louvres": "VL / VB"},
    {"id": "3F", "number": 3, "name": "Spare ACBs", "widthMm": 850, "depthMm": 1360, "type": "L4.5 (8PU)", "shippingSection": 1,
     "doorType": "D27", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 200, "louvres": "VL / VB"},
    {"id": "4F", "number": 4, "name": "Water system MCC", "widthMm": 850, "depthMm": 1120, "type": "L4.5 (8PU)", "shippingSection": 2,
     "doorType": "D29", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 200, "louvres": "VL / VB"},
    {"id": "5F", "number": 5, "name": "Spare ACB", "widthMm": 850, "depthMm": 1120, "type": "L4.5 (8PU)", "shippingSection": 2,
     "doorType": "D29", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 200, "louvres": "VL / VB"},
    {"id": "6F", "number": 6, "name": "DM plant / packaging", "widthMm": 850, "depthMm": 1120, "type": "T3.5", "shippingSection": 2,
     "doorType": "D27", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 100, "louvres": "VL / VB"},
    {"id": "7F", "number": 7, "name": "Spare MCCB / control trafo", "widthMm": 630, "depthMm": 1120, "type": "F4.6", "shippingSection": 3,
     "doorType": "D1 / D2", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 100, "louvres": "VL / VB"},
    {"id": "8F", "number": 8, "name": "Spare MCCB / control trafo", "widthMm": 630, "depthMm": 1120, "type": "F4.6", "shippingSection": 3,
     "doorType": "D1 / D2", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 100, "louvres": "VL / VB"},
    {"id": "9F", "number": 9, "name": "Boiler package / spares", "widthMm": 730, "depthMm": 1120, "type": "F4.6", "shippingSection": 3,
     "doorType": "D1", "paint": "RAL 7035", "paintHex": "#c9ced4", "heatersW": 100, "louvres": "VL / VB"},
]


def F(tag, panel_id, comp, ftype, frame, rating, desc, *, kva=None, amps=None, ct=None, cable=None,
      wiring=None, door=None, modules=22, spare=False, incomer=False, notes="", extra=None):
    f = {
        "id": tag, "tag": tag, "panelId": panel_id, "compCode": comp, "type": ftype, "frame": frame,
        "ratingA": rating, "poles": 3, "make": "Siemens" if ftype in ("ACB", "MCCB", "MPCB") else "—",
        "description": desc, "isIncomer": incomer, "spare": spare,
        "loadKva": kva, "loadA": amps, "ct": ct, "cable": cable, "wiring": wiring, "door": door,
        "modules": modules, "notes": notes,
    }
    if extra:
        f.update(extra)
    return f


feeders = [
    F("1F1", "1F", "1002", "ACB", "3WT", 4000, "INCOMER", kva=2500, amps=3478, ct="4000/5 A",
      cable="21R × 1C × 630 mm² Al (7R per phase)", wiring="W005", door="D24", modules=22, incomer=True,
      notes="Ics = Icu = Icw = 50 kA / 1 s. Metering CT T1–T3 Cl 1.0, protection CT T4–T6 5P10. T21–T23 CT/PT unresolved (Q-11). 27/59/95 not drawn.",
      extra={"ctClass": "Cl 1.0 metering + 5P10 protection, 10 VA", "protection": "51, 51N, 51G, 86 (K21 assumed), 95 TBC", "relay": "K55 P3U30 + K56 CDG11"}),
    F("2F1", "2F", "1020", "ACB", "3WT", 1600, "CHILLER PLANT PDB-HVAC SYSTEM", kva=757.647, amps=1060.7, ct="1600/5 A",
      cable="6R × 3C × 300 mm² Al", wiring="W013", door="D27", modules=12, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("2F2", "2F", "1018", "ACB", "3WT", 1250, "SPARE", ct="1250/5 A", cable="5R × 3C × 300 mm² Al",
      wiring="W013", door="D27", modules=10, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("3F1", "3F", "1020", "ACB", "3WT", 1600, "SPARE", ct="1600/5 A", cable="6R × 3C × 300 mm² Al",
      wiring="W013", door="D27", modules=12, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("3F2", "3F", "1018", "ACB", "3WT", 1250, "SPARE", ct="1250/5 A", cable="5R × 3C × 300 mm² Al",
      wiring="W013", door="D27", modules=10, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("4F1", "4F", "1021", "ACB", "3WT", 2000, "WATER SYSTEM + FIRE FIGHTING + COOLING TOWER - MCC", kva=862.6405, amps=1207.7,
      ct="2000/5 A", cable="7R × 3C × 300 mm² Al", wiring="W013", door="D29", modules=22, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("5F1", "5F", "1021", "ACB", "3WT", 2000, "SPARE", ct="2000/5 A", cable="7R × 3C × 300 mm² Al",
      wiring="W013", door="D29", modules=22, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("6F1", "6F", "1016", "ACB", "3WT", 1000, "DM PLANT + SSPF + CHEMICAL DOSING SYSTEM", kva=254.719, amps=356.6, ct="1000/5 A",
      cable="4R × 3C × 300 mm² Al", wiring="W013", door="D27", modules=12, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("6F2", "6F", "1014", "ACB", "3WT", 800, "PACKAGING LINE", kva=350, amps=490, ct="800/5 A",
      cable="3R × 3C × 300 mm² Al", wiring="W013", door="27", modules=10, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("7F1", "7F", "EMPTY-1", "EMPTY", "—", None, "EMPTY-1 (7M)", wiring=None, door="D1", modules=7,
      notes="Empty compartment, 7 modules. Not a feeder - not in nameplate list."),
    F("7F2", "7F", "6011", "MCCB", "3VJ", 630, "SPARE", ct="630/5 A", cable="3R × 3C × 300 mm² Al",
      wiring="W014", door="D1", modules=8, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("7F3", "7F", "6802", "CT", "Control trafo", None, "CONTROL TRANSFORMER (415/240 V)", wiring="W096", door="D2", modules=7,
      extra={"ratingKva": 2, "ratio": "415/240 V AC", "tag": "1T30", "upstream": "MPCB 3RV 4.5–6.3 A", "secondary": "DP MCB1",
             "bus": "B1–B2", "feeders": ["B1–B2"]}),
    F("8F1", "8F", "EMPTY-1", "EMPTY", "—", None, "EMPTY-1 (7M)", wiring=None, door="D1", modules=7,
      notes="Empty compartment, 7 modules. Not a feeder - not in nameplate list."),
    F("8F2", "8F", "6011", "MCCB", "3VJ", 630, "SPARE", ct="630/5 A", cable="3R × 3C × 300 mm² Al",
      wiring="W014", door="D1", modules=8, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("8F3", "8F", "6803", "CT", "Control trafo", None, "CONTROL TRANSFORMER-2 (415/110 V)", wiring="W097", door="D2", modules=7,
      extra={"ratingKva": 2, "ratio": "415/110 V AC", "tag": "T30", "upstream": "MPCB 3RV 4.5–6.3 A", "secondary": "DP MCB2",
             "bus": "B3–B4", "feeders": ["B3–B4"]}),
    F("9F1", "9F", "EMPTY-1", "EMPTY", "—", None, "EMPTY-1 (7M)", wiring=None, door="D1", modules=7,
      notes="Empty compartment, 7 modules. Not a feeder - not in nameplate list."),
    F("9F2", "9F", "6013", "MCCB", "3VJ", 250, "BOILER PACKAGE", kva=100, amps=98, ct="250/5 A",
      cable="1R × 3C × 300 mm² Al", wiring="W014", door="D1", modules=5, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("9F3", "9F", "6013", "MCCB", "3VJ", 250, "SPARE", ct="250/5 A", cable="1R × 3C × 300 mm² Al",
      wiring="W014", door="D1", modules=5, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
    F("9F4", "9F", "6013", "MCCB", "3VJ", 250, "SPARE", ct="250/5 A", cable="1R × 3C × 300 mm² Al",
      wiring="W014", door="D1", modules=5, spare=True, extra={"ctClass": "Cl 1.0, 10 VA"}),
]

model = {
    "schemaVersion": "1.0",
    "id": "pcc2",
    "ratings": {
        "ratedVoltageV": 415, "voltageTolerancePct": 10, "frequencyHz": 50, "frequencyTolerancePct": 5,
        "phases": 3, "wires": 3, "neutral": "Solidly earthed", "insulationVoltageV": 1000,
        "powerFreqWithstandKV": 2.5, "impulseWithstandKV": 8, "faultLevelKA": 50, "faultDurationS": 1,
        "ambientInstructionC": 45, "ambientSpecC": 50, "altitudeM": 1000, "humidityPct": 98,
        "ipAbove1600": "IP42", "ipUpTo1600": "IP54", "ratedCurrentA": 4000, "incomerRatedA": 4000,
        "transformerKva": 2500, "transformerVoltageV": 415, "voltageFactorC": 1.05,
        "internalArcKA": 65, "internalArcMs": 300,
    },
    "standards": ["IEC 61439-1/-2 (Form 4B, type 6)", "IEC 61641 (internal arc 65 kA / 300 ms)", "IEC 60947-2",
                  "IS 13947", "IS 5578", "IS 11353", "IS 5082"],
    "construction": {
        "type": "SIEPAN 8PU-L4.5/T3.5/F4.6", "configuration": "Single front with rear cable alley",
        "mounting": "Indoor, floor mounted, free standing", "form": "Form 4B (Type-6)",
        "internalArc": "65 kA for 300 ms at 415 V (IEC 61641)", "baseChannel": "ISMC 75 mm",
        "lengthMm": 7240, "heightMm": 2375, "doorAllowanceMm": 50,
        "zonesMm": {"base": [0, 75], "cable": [75, 295], "device": [295, 2055], "bus": [2055, 2375]},
        "moduleMm": 80, "deviceZoneModules": 22,
        "clearanceFrontMm": 1500, "clearanceRearMm": 1000, "earthBusHeightMm": 150,
        "paintInside": "RAL 7035 (light grey)", "paintOutside": "RAL 7035; incomer / bus coupler / adapter post office red (IS-5 shade 538)",
        "shippingReqMm": [2400, 3000],
    },
    "busbars": {
        "main": {"material": "Aluminium 63401WP (IS 5082)", "configuration": "2 × 2 × 160 × 10 mm per phase",
                 "ratingA": 4000, "shortTimeKA": 50, "durationS": 1, "tempRiseK": 45, "tempRiseRefAmbientC": 45,
                 "clearancePhasePhaseMm": 25, "clearancePhaseEarthMm": 25, "specMinClearanceMm": 14,
                 "lengthMm": 7240, "barsPerPhase": 2},
        "earth": {"material": "Aluminium", "configuration": "1 × 50 × 10 mm", "shortTimeKA": 50, "durationS": 1,
                  "location": "Cable chamber, bottom (150 mm from floor)", "extension": "Both sides"},
        "aux": {"material": "Copper", "configuration": "5 × 5 mm", "ratingA": 100,
                "circuits": "B1–B2 240 V AC; B3–B4 110 V AC", "specMinimum": "25 × 3 mm Cu (spec 3.8.4)"},
    },
    "auxSupply": {
        "voltage240": "240 V AC", "voltage110": "110 V AC",
        "source": "Tapped from line side of incomer through control transformers (per instruction); SLD draws on 7F3 / 8F3",
        "changeover": "Not drawn — spec 3.8.1.1 requires automatic changeover",
        "transformers": [
            {"tag": "1T30", "feeder": "7F3", "ratio": "415/240 V AC", "kva": 2, "protection": "MPCB 3RV 4.5–6.3 A + DP MCB1", "bus": "B1–B2"},
            {"tag": "T30", "feeder": "8F3", "ratio": "415/110 V AC", "kva": 2, "protection": "MPCB 3RV 4.5–6.3 A + DP MCB2", "bus": "B3–B4"},
        ],
        "heatersW": {"L4.5": 200, "T3.5/F4.6": 100},
    },
    "panels": panels,
    "feeders": feeders,
    "shippingSections": [
        {"id": 1, "label": "Shipping section 1", "panels": ["1F", "2F", "3F"], "lengthMm": 2700, "status": "met"},
        {"id": 2, "label": "Shipping section 2", "panels": ["4F", "5F", "6F"], "lengthMm": 2550, "status": "met"},
        {"id": 3, "label": "Shipping section 3", "panels": ["7F", "8F", "9F"], "lengthMm": 1990, "status": "deviation"},
    ],
    "makes": MAKES,
    "doorLayouts": {
        "D24": {"title": "Door D24 — Incomer 1002 (3WT 4000 A)", "feeders": ["1F1"], "devices": [
            "K55 P3U30 numerical relay", "K56 CDG11 standby earth fault relay", "K21 VAJH13 master trip relay",
            "K29 8-window annunciator", "H21 electronic hooter", "P21 PM130EH-PLUS multifunction meter",
            "P1 analog ammeter", "P4 analog voltmeter", "S11 ammeter selector", "S12 voltmeter selector",
            "S13 local / remote", "S14 TNC switch", "S0 emergency stop (shrouded)", "S5 trip circuit healthy",
            "H1 ON / H0 OFF / H4 trip / H5 TCH / H6 spring charged / H10 in service / H11 test",
            "H7–H9 L1/L2/L3 phase lamps (tower 1H7–1H9)", "H12 control supply / H13 feeder healthy / H14 51G / H15 51N"]},
        "D27": {"title": "Door D27 — 1014 / 1016 / 1018 / 1020 (3WT ACB)", "feeders": ["2F1", "2F2", "3F1", "3F2", "6F1", "6F2"], "devices": [
            "3WT ACB operating mechanism", "P1 analog ammeter", "S11 ammeter selector", "S14 TNC switch",
            "S0 emergency stop", "S5 trip circuit healthy", "H1 ON / H0 OFF / H4 trip / H5 TCH / H6 spring charged / H10 in service / H11 test"]},
        "D29": {"title": "Door D29 — 1021 (3WT 2000 A)", "feeders": ["4F1", "5F1"], "devices": [
            "3WT ACB operating mechanism", "P1 analog ammeter", "S11 ammeter selector", "S14 TNC switch",
            "S0 emergency stop", "S5 trip circuit healthy", "H1 ON / H0 OFF / H4 trip / H5 TCH / H6 spring charged / H10 in service / H11 test"]},
        "D1": {"title": "Door D1 — MCCB outgoing (3VJ)", "feeders": ["7F2", "8F2", "9F2", "9F3", "9F4"], "devices": [
            "3VJ MCCB operating handle", "P1 analog ammeter", "S11 ammeter selector", "S14 TNC switch",
            "S0 emergency stop", "S5 trip circuit healthy", "H1 ON / H0 OFF / H4 trip"]},
        "D2": {"title": "Door D2 — Control transformer 6802 / 6803", "feeders": ["7F3", "8F3"], "devices": [
            "Q13 MPCB 3RV 4.5–6.3 A (reference door labels Q12)", "Control transformer ON indication",
            "H0 OFF / H1 ON / H4 trip", "Secondary DP MCB (MCB1 / MCB2)"]},
    },
}

# ----------------------------------------------------------------------------
# BOM (from client package section 8, 59 lines)
# ----------------------------------------------------------------------------
BOM_ROWS = [
    ("A", "POWER CIRCUIT", None),
    ("A", 1, "Air circuit breaker, draw-out, 3WT, Ics = Icu = Icw 50 kA, electrically operated", "4000 A", "Siemens", "1", "1F1 (incomer)", "Confirmed"),
    ("A", 2, "Air circuit breaker, draw-out, 3WT", "2000 A", "Siemens", "2", "4F1, 5F1", "Confirmed"),
    ("A", 3, "Air circuit breaker, draw-out, 3WT", "1600 A", "Siemens", "2", "2F1, 3F1", "Confirmed"),
    ("A", 4, "Air circuit breaker, draw-out, 3WT", "1250 A", "Siemens", "2", "2F2, 3F2", "Confirmed"),
    ("A", 5, "Air circuit breaker, draw-out, 3WT", "1000 A", "Siemens", "1", "6F1", "Confirmed"),
    ("A", 6, "Air circuit breaker, draw-out, 3WT", "800 A", "Siemens", "1", "6F2", "Confirmed"),
    ("A", 7, "Moulded case circuit breaker, 3VJ, LSIG, positive isolation, padlock", "630 A", "Siemens", "2", "7F2, 8F2", "Confirmed"),
    ("A", 8, "Moulded case circuit breaker, 3VJ, LSIG, positive isolation, padlock", "250 A", "Siemens", "3", "9F2, 9F3, 9F4", "Confirmed"),
    ("A", 9, "Motor protection circuit breaker (3RV), control transformer feeder", "4.5 A – 6.3 A", "Siemens", "2", "7F3, 8F3", "Confirmed"),
    ("A", 10, "Miniature circuit breaker, DP, control transformer secondary (MCB1, MCB2)", "DP", "Siemens", "2", "7F3, 8F3", "Confirmed"),
    ("B", "CONTROL TRANSFORMERS AND INSTRUMENT TRANSFORMERS", None),
    ("B", 11, "Control transformer, 415/240 V AC", "2 kVA", "Indusree / Adroit / Kalpa / Kappa / Anu", "1", "1T30 (7F3)", "Confirmed"),
    ("B", 12, "Control transformer, 415/110 V AC", "2 kVA", "Indusree / Adroit / Kalpa / Kappa / Anu", "1", "T30 (8F3)", "Confirmed"),
    ("B", 13, "Current transformer, metering Cl 1.0, 10 VA", "4000/5 A", "Kappa / Kalpa / Indusree / Pragati", "3", "Incomer T1–T3", "Confirmed"),
    ("B", 14, "Current transformer, protection Cl 5P10, 10 VA", "4000/5 A", "Kappa / Kalpa / Indusree / Pragati", "3", "Incomer T4–T6", "Confirmed"),
    ("B", 15, "Current transformer or bus PT (legend shows bus PT; SH 3 shows CT)", "4000/5 A", "Kappa / Kalpa / Indusree / Pragati", "3", "Incomer T21–T23", "TBC – CT or PT"),
    ("B", 16, "Feeder current transformers, Cl 1.0, 10 VA", "1600/5 A", "Kappa / Kalpa / Indusree / Pragati", "6", "2F1, 3F1", "Confirmed"),
    ("B", 17, "Feeder current transformers, Cl 1.0, 10 VA", "1250/5 A", "Kappa / Kalpa / Indusree / Pragati", "6", "2F2, 3F2", "Confirmed"),
    ("B", 18, "Feeder current transformers, Cl 1.0, 10 VA", "2000/5 A", "Kappa / Kalpa / Indusree / Pragati", "6", "4F1, 5F1", "Confirmed"),
    ("B", 19, "Feeder current transformers, Cl 1.0, 10 VA", "1000/5 A", "Kappa / Kalpa / Indusree / Pragati", "3", "6F1", "Confirmed"),
    ("B", 20, "Feeder current transformers, Cl 1.0, 10 VA", "800/5 A", "Kappa / Kalpa / Indusree / Pragati", "3", "6F2", "Confirmed"),
    ("B", 21, "Feeder current transformers, Cl 1.0, 10 VA", "630/5 A", "Kappa / Kalpa / Indusree / Pragati", "6", "7F2, 8F2", "Confirmed"),
    ("B", 22, "Feeder current transformers, Cl 1.0, 10 VA", "250/5 A", "Kappa / Kalpa / Indusree / Pragati", "9", "9F2, 9F3, 9F4", "Confirmed"),
    ("B", 23, "Potential transformer, 415/√3 – 110/√3, single core, Cl 1/3P (line PT and bus PT)", "415/110 V", "Kappa / Kalpa / Indusree / Pragati", "2", "Line PT, bus PT (cl. 3.1.11)", "TBC – not yet on SLD"),
    ("C", "PROTECTION, METERING AND CONTROL DEVICES", None),
    ("C", 24, "Numerical protection relay (51, 51N, 51G, 27, 59, 86, 95 functions)", "P3U30", "Siemens / Schneider", "1", "K55, incomer", "Confirmed"),
    ("C", 25, "Master trip relay", "VAJH13", "Siemens / Alstom / ABB", "1", "K21, incomer", "TBC – make"),
    ("C", 26, "Stand-by earth fault relay", "CDG11", "Alstom", "1", "K56, incomer", "Confirmed"),
    ("C", 27, "8-window annunciator", "K29", "Aplab / L&T / Procon / Minilec / Control & Dynamic", "1", "Incomer", "Confirmed"),
    ("C", 28, "Electronic hooter", "H21", "Getco / Kheraj / Edision / Kakku", "1", "Incomer", "Confirmed"),
    ("C", 29, "Multifunction meter (P21)", "PM130EH-PLUS", "Satec", "1", "Incomer", "Confirmed"),
    ("C", 30, "Analog ammeter 72 × 72 mm with CT and ASS (P1)", "A", "AEI / IMP / MECO / Rishab", "14", "Incomer and 13 feeders", "TBC – MCCB feeders"),
    ("C", 31, "Analog voltmeter with VSS (P4)", "V", "AEI / IMP / MECO / Rishab", "1", "Incomer", "Confirmed"),
    ("C", 32, "Ammeter selector switch", "S11", "Siemens / Kaycee / Salzer / Alstom", "14", "Incomer and 13 feeders", "Confirmed"),
    ("C", 33, "Voltmeter selector switch", "S12", "Siemens / Kaycee / Salzer / Alstom", "1", "Incomer", "Confirmed"),
    ("C", 34, "2-way (local / remote) selector switch", "S13", "Siemens / Kaycee / Salzer / Alstom", "1", "Incomer", "Confirmed"),
    ("C", 35, "TNC (trip-neutral-close) switch", "S14", "Siemens / Kaycee / Salzer / Alstom", "14", "Incomer and 13 feeders", "Confirmed"),
    ("C", 36, "Emergency stop push button, shrouded", "S0", "Siemens", "14", "Incomer and 13 feeders", "Confirmed"),
    ("C", 37, "Trip circuit healthy push button", "S5", "Siemens", "13", "13 feeders", "Confirmed"),
    ("C", 38, "Indicating lamp (ON/OFF/trip/healthy/phase/test/service/supply/feeder/51G/51N)", "H-series", "Siemens", "111", "Incomer 14, feeders 91, control feeders 6", "Confirmed"),
    ("C", 39, "Tower lamp (phase indication on incomer)", "1H7–1H9", "Siemens", "3", "Incomer", "Confirmed"),
    ("D", "PANEL ACCESSORIES", None),
    ("D", 40, "Panel space heater with thermostat, 200 W, L4.5 panels", "200 W", "Reputed", "6", "Sections 1 to 6 (ACB panels)", "TBC – per front"),
    ("D", 41, "Panel space heater with thermostat, 100 W, T3.5 / F4.6 panels", "100 W", "Reputed", "3", "Sections 7 to 9", "TBC – per front"),
    ("D", 42, "DP MCB for each space heater, with toggle switch", "DP", "Siemens", "9", "One per heater", "TBC"),
    ("D", 43, "Panel illuminating lamp, LED 5 W, with DP MCB and toggle switch 240 V AC", "5 W", "Reputed", "TBC", "One per shipping section", "TBC"),
    ("D", 44, "Hand lamp socket 6/16 A, with DP MCB 240 V AC", "6/16 A", "Anchor / Reputed", "TBC", "One per shipping section", "TBC"),
    ("D", 45, "Danger name plate, English, Hindi and Marathi, front and rear", "—", "—", "2 per end", "Front and rear of board", "TBC"),
    ("D", 46, "Board name plate, type A, aluminium anodised", "—", "—", "1", "Front, back and side of first and last vertical", "Confirmed"),
    ("D", 47, "Feeder name plates, type B", "—", "—", "16", "Per nameplate list", "Confirmed"),
    ("E", "BUSBARS, CONNECTIONS AND WIRING", None),
    ("E", 48, "Main busbar, aluminium 2 × 2 × 160 × 10 mm, 3 phase (length to GA)", "4000 A", "—", "Lot", "7.24 m — full length, sections 1 to 9", "Confirmed"),
    ("E", 49, "Earth busbar, aluminium 1 × 50 × 10 mm, with extension both sides", "50 kA / 1 s", "—", "Lot", "7.24 m + ext. — cable chamber, bottom", "TBC – length"),
    ("E", 50, "Auxiliary busbar, copper 5 × 5 mm, B1–B2 and B3–B4, perforated GI segregation", "100 A", "—", "Lot", "2 sets — sections 1 to 9", "Deviation – see section 2"),
    ("E", 51, "Vertical busbar and connections, aluminium, sleeved red / yellow / blue", "As rating", "—", "Lot", "TBC — per feeder", "TBC"),
    ("E", 52, "Power wire, FRLS copper stranded flexible, 1100 V, grey, min. 4 mm²", "As feeder", "Polycab / KEI / Universal", "Lot", "Per feeder", "TBC"),
    ("E", 53, "Control wire, FRLS copper stranded flexible, 1100 V, grey (CT 2.5 mm²; PT/control/aux 1.5 mm²)", "—", "Polycab / KEI / Universal", "Lot", "Per feeder", "TBC"),
    ("E", 54, "Terminal block, polyamide box clamp (Elmex KUT4); disconnecting CT terminal; 20 % spare", "—", "Connectwell / Elmex / Phoenix / Wago", "Lot", "Per feeder", "TBC"),
    ("E", 55, "Power cable lug, copper crimp type", "—", "Dowells", "Lot", "Per feeder", "TBC"),
    ("E", 56, "Ferrules (white tubular), heat shrink sleeves, FRP shrouds, PVC sleeves", "—", "Reputed", "Lot", "Per feeder and busbar", "TBC"),
    ("E", 57, "Neoprene gasket for doors, removable covers and panel joints", "—", "Reputed", "Lot", "Per door and joint", "TBC"),
    ("E", 58, "Circuit breaker handling truck, universal, adjustable platform", "—", "Reputed", "1", "Per load-centre substation (cl. 3.12)", "TBC"),
    ("F", "OUT OF SUPPLY (CLIENT SCOPE)", None),
    ("F", 59, "Cable glands, cable lugs for external cables, gland plate drilling on site", "—", "Client", "—", "Bottom cable entry", "Client scope"),
]

bom = []
for row in BOM_ROWS:
    if row[2] is None:
        bom.append({"category": row[0], "isHeader": True, "title": row[1]})
    else:
        cat, sl, desc, rating, make, qty, loc, status = row
        bom.append({"category": cat, "isHeader": False, "sl": sl, "description": desc, "rating": rating,
                    "make": make, "qty": qty, "location": loc, "status": status})

# ----------------------------------------------------------------------------
# Compliance base (99 rows parsed from client package section 1)
# ----------------------------------------------------------------------------
raw_comp = json.loads((ROOT / "backend" / "app" / "seed_data" / "compliance_base.json").read_text())
compliance = []
for i, r in enumerate(raw_comp):
    compliance.append({
        "id": f"C{i + 1:03d}", "clause": r["clause"], "requirement": r["requirement"],
        "response": r["response"], "status": r["status"], "action": r["action"], "page": r["page"],
    })

audit = [
    {"id": "A001", "at": "2026-10-08T09:00:00Z", "actor": "Siemens PO", "kind": "source",
     "action": "Purchase order 2300080969/118 released", "detail": "Utility + PCT02 (PCC#2), Exit ECR — Item 110, P.O. release date 08.10.2026."},
    {"id": "A002", "at": "2026-07-15T09:00:00Z", "actor": "Customer", "kind": "source",
     "action": "Customer load list received (Dt-15.07.26)", "detail": "13 power feeders, 8 spare; note on 1250 A spare: changed from 1000 A to 1250 A."},
    {"id": "A003", "at": "2026-11-10T09:00:00Z", "actor": "Engineering", "kind": "source",
     "action": "SLD IT-110 REV3 and GA drafts issued for approval", "detail": "SLD SH 1–7 (ST03 1 S1 4); GA REQ5, REV4, PFP REV2; BOM ST031-M113."},
    {"id": "A004", "at": "2026-12-22T09:00:00Z", "actor": "Engineering", "kind": "source",
     "action": "Design Instruction Sheet Rev A received", "detail": "Technical details (4)-ST031-D002-A, 13 pages, item 10-120."},
    {"id": "A005", "at": "2026-12-28T02:15:00Z", "actor": "Switchboard Design Studio", "kind": "system",
     "action": "Documents ingested and parameters extracted", "detail": "12 unique documents parsed (1 duplicate ignored): 48 parameters, 11 conflicts and 13 questions raised; 99 compliance clauses loaded."},
    {"id": "A006", "at": "2026-12-28T02:15:00Z", "actor": "Switchboard Design Studio", "kind": "system",
     "action": "Project created", "detail": "Structured design model v1.0 generated from SLD REV3, GA REQ5 and load list."},
]

seed = {
    "meta": {
        "id": "pcc2", "name": "PCC#2 — Utility + PCT02, Exit ECR", "shortName": "PCC#2",
        "client": "Siemens", "project": "Utility + PCT02 (PCC#2), Exit ECR", "consultant": "—",
        "po": "2300080969/118", "releaseDate": "08.10.2026", "item": "110", "instructionItem": "10-120",
        "qty": "1 No.", "status": "draft", "revision": "R0",
        "createdAt": "2026-12-28T02:15:00Z", "updatedAt": "2026-12-28T02:15:00Z",
        "requirement": ("Provide a 415 V, 4000 A Power Control Centre (PCC#2) for Utility + PCT02, Exit ECR "
                        "as per Siemens P.O. 2300080969/118, Item 110 (instruction item 10-120). Type SIEPAN 8PU-L4.5/T3.5/F4.6, "
                        "single front with rear cable alley, 50 kA for 1 s, IEC 61439 / IEC 61641, Form 4B (Type-6). "
                        "Feeders per approved Item 110 schedule: 4000 A incomer, 13 power feeders and 2 × 2 kVA control transformers, "
                        "8 outgoing spares. Load list: 2500 kVA incomer, 2325 kVA connected load."),
        "engineer": None,
    },
    "documents": documents,
    "parameters": parameters,
    "conflicts": conflicts,
    "questions": questions,
    "answers": {},
    "checklist": checklist,
    "levers": {"ambientC": 45, "loadingPct": 100, "altitudeM": 1000, "clearingTimeS": 0.3, "workingDistanceMm": 600},
    "model": model,
    "bom": bom,
    "complianceBase": compliance,
    "audit": audit,
    "revisions": [
        {"rev": "R0", "at": "2026-12-28T02:15:00Z", "actor": "Switchboard Design Studio",
         "note": "Initial extraction from SLD REV3, GA REQ5 and load list — draft for engineering review."}
    ],
    "signoff": {"status": "pending", "by": None, "role": None, "at": None, "note": ""},
}

OUT.write_text(json.dumps(seed, indent=1, ensure_ascii=False))
print(f"wrote {OUT} ({OUT.stat().st_size/1024:.1f} KB): {len(parameters)} params, {len(conflicts)} conflicts, {len(questions)} questions, {len(feeders)} feeder rows, {len(compliance)} compliance rows, {len(bom)} BOM rows")
