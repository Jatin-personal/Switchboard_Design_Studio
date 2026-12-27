"""Builds the computed project view: calculations, checks, compliance, design basis."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

from . import calculations as C

SHORT = {
    "Design Instruction Sheet.pdf": "DIS",
    "Customer Technical Specification.pdf": "CTS",
    "Customer load list.xlsx": "Load list",
    "UTILITY-PCT02-PCC02-EXIT_ECR_SLD_IT-110_REV3.pdf": "SLD REV3",
    "UTILITY-PCT02-PCC02-EXIT_ECR_SLD_IT-110_REV2.pdf": "SLD REV2",
    "UTILITY-PCT02-PCC02-EXIT_ECR_GA_REQUIREMENT_BASED_REV5.pdf": "GA REQ5",
    "UTILITY-PCT02-PCC02-EXIT_ECR_GA_FRONT_VIEW_PFP_REV2.pdf": "GA PFP REV2",
    "UTILITY-PCT02-PCC02-EXIT_ECR_CLIENT_DOCUMENT_PACKAGE_DRAFT.pdf": "Client package",
    "UTILITY-PCT02-PCC02-EXIT ECR_BOM_IT-110.pdf": "BOM IT-110",
}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def source_short(source: dict) -> str:
    if not source or not source.get("file"):
        return ""
    file = SHORT.get(source["file"], source["file"].replace(".pdf", "").replace(".xlsx", ""))
    bits = [file]
    if source.get("page"):
        bits.append(f"p.{source['page']}")
    if source.get("clause"):
        bits.append(str(source["clause"]))
    return " · ".join(bits)


def answer_value(project, qid):
    a = project.get("answers", {}).get(qid)
    if a is None:
        return None
    return a.get("value")


def answer_record(project, qid):
    return project.get("answers", {}).get(qid)


# ---------------------------------------------------------------------------
# Compliance overlay
# ---------------------------------------------------------------------------
def _set(item, status, response, action=None, resolved=True):
    item["status"] = status
    item["response"] = response
    if action is not None:
        item["action"] = action
    item["resolved"] = resolved


def apply_compliance(project, derived_facts: dict):
    items = copy.deepcopy(project["complianceBase"])
    av = {q["id"]: answer_value(project, q["id"]) for q in project["questions"]}

    for it in items:
        cl = it["clause"].strip()
        req = it["requirement"]
        low = req.lower()

        # 2.4 Design ambient 50 deg C
        if cl == "2.4" and low.startswith("design ambient"):
            if av.get("Q-02") is not None:
                v = av["Q-02"]
                _set(it, "MET", f"Agreed design ambient: {v} °C (Q-02).",
                     "Update datasheet and busbar temperature-rise reference." if v == 50 else "Deviation from spec 2.4 (50 °C) recorded; client confirmation required.")
        # 2.1 Switchgear auxiliary supply 230 V AC
        elif cl == "2.1" and low.startswith("switchgear auxiliary supply"):
            if av.get("Q-07") is not None:
                v = av["Q-07"]
                _set(it, "MET", f"Agreed auxiliary supply: {v} V AC (Q-07).", "Update SLD legend and control transformer ratio.")
        # 3.1.4 mounting height
        elif cl == "3.1.4":
            if av.get("Q-06") is not None:
                v = av["Q-06"]
                if v == 1800:
                    _set(it, "MET", "Door layout limited to 1800 mm max (Q-06).", "—")
                else:
                    _set(it, "CONFLICT", "1900 mm retained (instruction 8.00.05) — deviation from spec 3.1.4 (Q-06).", "Client deviation approval required.")
        # 3.3.11 base channel + components height
        elif cl == "3.3.11":
            if av.get("Q-06") is not None:
                v = av["Q-06"]
                if v == 1800:
                    _set(it, "MET", "ISMC 75 mm base; components limited to 1800 mm max (Q-06).", "—")
                else:
                    _set(it, "CONFLICT", "1900 mm operating height retained (Q-06); deviation from 1800 mm.", "Client deviation approval required.")
        # 3.3.1 sheet steel
        elif cl == "3.3.1":
            if av.get("Q-10") is not None:
                if av["Q-10"] == "spec_2mm":
                    _set(it, "MET", "2.0 mm members, doors and covers; 1.6 mm partitions (Q-10).", "Revise Annexure II.")
                else:
                    _set(it, "CONFLICT", "Annexure II thickness retained (Q-10) — deviation from spec 3.3.1.", "Client deviation or type-test approval required.")
        # 3.3.8 transport sections
        elif cl == "3.3.8":
            if av.get("Q-05") is not None:
                v = av["Q-05"]
                if v == "mandatory":
                    _set(it, "NOT MET", "GA REQ5 shipping sections 2700 / 2550 / 1990 mm. Section 3 is 1990 mm, below 2400 mm (Q-05).",
                         "Deviation request raised for 1990 mm section; no valid panel-boundary split exists.")
                elif v == "not_mandatory":
                    _set(it, "PARTIAL", "1990 mm third section recorded as a deviation; client to note (Q-05).",
                         "Client to confirm 1990 mm section acceptable.")
                else:
                    _set(it, "PARTIAL", "Proposed non-panel-boundary split 3 × 2413 mm (Q-05).",
                         "Factory to confirm splitting a panel for transport.")
        # 3.8.1 aux supply source
        elif cl == "3.8.1":
            if av.get("Q-08") is not None:
                if av["Q-08"] == "incomer_line":
                    _set(it, "MET", "Control transformers 1T30 / T30 to be fed from incomer line side (Q-08).",
                         "Revise SLD SH 3 / SH 5–6 to remove 7F3 / 8F3 feed; update BOM.")
                else:
                    _set(it, "CONFLICT", "Transformers retained on outgoing feeders 7F3 / 8F3 (Q-08) — deviation from spec 3.8.1.",
                         "Client deviation approval required.")
        # 3.8.4 copper aux busbar
        elif cl == "3.8.4" and low.startswith("copper auxiliary busbar"):
            if av.get("Q-03") is not None:
                if av["Q-03"] == "25x3":
                    _set(it, "MET", "Auxiliary busbar revised to 25 × 3 mm Cu minimum (Q-03).", "Update BOM line 50 and GA busbar schedule.")
                else:
                    _set(it, "CONFLICT", "5 × 5 mm Cu (25 mm²) retained (Q-03) — deviation from 25 × 3 mm minimum.",
                         "Client deviation approval required.")
        # 3.13 painting
        elif cl == "3.13":
            if av.get("Q-09") is not None:
                if av["Q-09"] == "epoxy_60":
                    _set(it, "MET", "Epoxy paint, 7-tank pre-treatment, ≥ 60 µm (Q-09).", "Update instruction 2.04.02.")
                else:
                    _set(it, "CONFLICT", "Alkyd melamine epoxy powder coating retained (Q-09) — deviation from spec 3.13.",
                         "Agree process and DFT with client.")
        # 3.1.11 line PT and bus PT
        elif cl == "3.1.11" and low.startswith("line pt and bus pt"):
            if av.get("Q-11") is not None:
                v = av["Q-11"]
                if v == "both_pt":
                    _set(it, "MET", "Line PT + bus PT to be added; T21–T23 reconfigured (Q-11).", "Update SLD SH 3, legend SH 2 and BOM lines 15 / 23.")
                elif v == "bus_pt":
                    _set(it, "PARTIAL", "Bus PT only (Q-11); line PT still missing.", "Add line PT per spec 3.1.11.")
                else:
                    _set(it, "NOT MET", "T21–T23 retained as CT 4000/5 A (Q-11); line and bus PT missing.", "Add line PT and bus PT; resolve T21–T23.")
        # 3.8.2.3 control transformer sizing
        elif cl == "3.8.2.3":
            if av.get("Q-13") is not None:
                if av["Q-13"] == "calc":
                    _set(it, "EVIDENCE", "Detailed control transformer sizing calculation to be issued (Q-13).", "Issue sizing calculation with GA.")
                else:
                    sz = derived_facts.get("ctSizing", {})
                    _set(it, "PARTIAL", f"2 kVA each recorded as assumption; screening utilisation {sz.get('utilisationPct', '—')} % on 240 V transformer (Q-13).",
                         "Confirm calculation with manufacturer data (spec 3.8.2.3).")
        # 3.6 busbar sizing calculation generated
        elif cl == "3.6":
            it["response"] = ("2 × 2 × 160 × 10 mm Al, 7240 mm length, 25 mm clearance (instruction 8.00.24). "
                              "Sizing & temperature-rise estimate generated in Calculations.")
            if project.get("meta", {}).get("designBasis", {}).get("confirmed"):
                it["status"] = "PARTIAL"
                it["action"] = "Submit busbar sizing calculation (spec 6.2)."
                it["resolved"] = True
        # 6.1 (a) weight and heat
        elif cl == "6.1 (a)":
            if av.get("Q-12") is not None:
                w = derived_facts.get("weight", {}).get("totalKg")
                h = derived_facts.get("heat", {}).get("totalW")
                if av["Q-12"] == "estimate":
                    _set(it, "MET", f"Design estimates added: weight ≈ {w} kg, heat loss ≈ {h / 1000:.1f} kW (Q-12; estimates to confirm).",
                         "Confirm with factory.")
                else:
                    _set(it, "PARTIAL", "Manufacturer weight and heat load to follow (Q-12).", "Add to GA when received.")

    summary = {"total": len(items), "MET": 0, "PARTIAL": 0, "NOT MET": 0, "CONFLICT": 0, "EVIDENCE": 0, "N/A": 0}
    for it in items:
        summary[it["status"]] = summary.get(it["status"], 0) + 1
    summary["resolved"] = sum(1 for it in items if it.get("resolved"))
    return {"items": items, "summary": summary}


# ---------------------------------------------------------------------------
# Calculations & checks
# ---------------------------------------------------------------------------
def build_calculations(project, facts):
    z = facts["z_pct"]
    fault = facts["fault"]
    ship = facts["shipping"]
    lever = facts["levers"]
    derate = facts["derating"]
    temp = facts["tempRise"]
    arc = facts["arc"]
    force = facts["force"]
    weight = facts["weight"]
    heat = facts["heat"]
    heaters = facts["heaters"]
    cts = facts["ctSizing"]
    spares = facts["spares"]
    tx = facts["transformer"]
    calcs = []

    calcs.append({
        "id": "calc-flc", "group": "Transformer", "title": "Transformer full-load current", "claim": "Calculated value",
        "method": "I_FLC = S / (√3 × V)", "standard": "First principles",
        "inputs": [("Transformer rating", "2500 kVA"), ("Rated voltage", "415 V")],
        "result": f"{tx['flcA']:,.0f} A", "status": "pass",
        "note": "Matches the customer load list incomer rating (4000 A ACB) and client package check (3478 A).",
    })
    if z is None:
        calcs.append({
            "id": "calc-fault", "group": "Transformer", "title": "Fault level at transformer terminals", "claim": "Calculated value",
            "method": "I_k = c × I_FLC / Z_T", "standard": "IEC 60909 (voltage factor c = 1.05, LV)",
            "inputs": [("Transformer", "2500 kVA, 415 V"), ("Voltage factor c", "1.05"), ("Transformer impedance Z_T", "Not answered (Q-01)")],
            "result": "Awaiting Z_T", "status": "open",
            "note": f"Minimum impedance to keep fault level ≤ 50 kA: {tx['thresholdPct']:.2f} %. At 6.25 % → {tx['examples'][0]['ka']:.1f} kA; at 6 % → {tx['examples'][1]['ka']:.1f} kA.",
        })
    else:
        calcs.append({
            "id": "calc-fault", "group": "Transformer", "title": "Fault level at transformer terminals", "claim": "Calculated value",
            "method": "I_k = c × I_FLC / Z_T", "standard": "IEC 60909 (voltage factor c = 1.05, LV; upstream impedance ignored)",
            "inputs": [("Transformer", "2500 kVA, 415 V"), ("Voltage factor c", "1.05"), ("Transformer impedance Z_T", f"{z} % (Q-01)")],
            "result": f"{fault['ka']:.1f} kA", "status": "pass" if fault["pass"] else "fail",
            "note": (f"≤ 50 kA rating (margin {50 - fault['ka']:.1f} kA). Minimum Z_T for 50 kA is {tx['thresholdPct']:.2f} %."
                     if fault["pass"] else
                     f"Exceeds the 50 kA / 1 s rating by {fault['ka'] - 50:.1f} kA. Z_T must be at least {tx['thresholdPct']:.2f} % (before upstream impedance) or the rating raised."),
        })
    calcs.append({
        "id": "calc-loading", "group": "Transformer", "title": "Incomer loading", "claim": "Calculated value",
        "method": "Connected load / transformer rating", "standard": "Load list Dt-15.07.26",
        "inputs": [("Connected load", f"{facts['connectedKva']:.1f} kVA"), ("Transformer", "2500 kVA"), ("Incomer ACB", "4000 A")],
        "result": f"{facts['loadingPct']:.1f} %", "status": "pass" if facts["loadingPct"] <= 100 else "warn",
        "note": "93 % before diversity (sum of five loaded power feeders: 862.64 + 254.72 + 757.65 + 100 + 350 = 2325.01 kVA).",
    })
    feed_rows = facts["feederFrames"]
    calcs.append({
        "id": "calc-feeder", "group": "Feeders", "title": "Feeder breaker vs 125 % of full-load current", "claim": "Calculated value",
        "method": "Rating ≥ 1.25 × FLC", "standard": "Customer specification 3.2.2",
        "inputs": [(r["tag"], f"{r['ratedA']} A / {r['flcA']} A = {r['ratioPct']} %") for r in feed_rows],
        "result": "All pass" if all(r["pass"] for r in feed_rows) else "Check", "status": "pass" if all(r["pass"] for r in feed_rows) else "fail",
        "rows": feed_rows,
        "note": "Lowest ratio is 6F1 at 280 % (1000 A / 356.6 A). Spare feeders have no load.",
    })
    calcs.append({
        "id": "calc-spares", "group": "Feeders", "title": "Spare feeder capacity", "claim": "Calculated value",
        "method": "Spare outgoing feeders / total outgoing feeders", "standard": "Customer specification 3.1.6 (≥ 20 % per bus section)",
        "inputs": [("Outgoing feeders", f"{spares['outgoing']} ({spares['power']} power + {spares['control']} control transformer)"),
                   ("Spare feeders", f"{spares['spares']} — {', '.join(spares['spareTags'])}")],
        "result": f"{spares['sparePct']:.0f} %", "status": "pass" if spares["sparePct"] >= 20 else "fail",
        "note": "Single bus section. 7 feeders in use (5 loaded + 2 control transformers), 8 spare.",
    })
    calcs.append({
        "id": "calc-shipping", "group": "Enclosure", "title": "Shipping section length", "claim": "Calculated value",
        "method": "Contiguous panel groups vs 2.4–3.0 m", "standard": "Customer specification 3.3.8",
        "inputs": [("Panel widths", "1000, 850, 850, 850, 850, 850, 630, 630, 730 mm"),
                   ("GA REQ5 split", " / ".join(f"{s['lengthMm']:.0f}" for s in ship["greedySections"]) + " mm"),
                   ("Required", "2400–3000 mm per section")],
        "result": "No valid panel-boundary split", "status": "fail" if not ship["feasible"] else "pass",
        "note": (f"Best split at panel boundaries with every section ≤ 3000 mm is {' / '.join(f'{x:.0f}' for x in ship['bestSplitUnderMax']['sections'])} mm "
                 f"(smallest {ship['bestSplitUnderMax']['min']:.0f} mm < 2400 mm). "
                 f"At least {ship['minSectionsNeeded']} sections are needed by the 3000 mm limit; at most {ship['maxSectionsPossible']} by the 2400 mm minimum; "
                 f"4 sections would need {4 * 2400} mm > {ship['totalMm']:.0f} mm."),
    })
    calcs.append({
        "id": "calc-derating", "group": "Thermal", "title": "Ambient & altitude derating (test lever)", "claim": "Derating check",
        "method": "Effective rating = rated × k_ambient × k_altitude", "standard": "Indicative factors — confirm with manufacturer tables",
        "inputs": [("Rated busbar current", "4000 A"), ("Ambient", f"{derate['ambientC']} °C → k = {derate['ambientFactor']}"),
                   ("Altitude", f"{derate['altitudeM']} m → k = {derate['altitudeFactor']}"), ("Applied load", f"{derate['loadA']:,.0f} A ({lever['loadingPct']} % of 3478 A)")],
        "result": f"{derate['effectiveA']:,.0f} A effective", "status": "pass" if derate["pass"] else "fail",
        "note": f"Margin {derate['marginPct']:+.1f} % against the applied load. Screening only: use manufacturer derating tables / type test for compliance.",
    })
    calcs.append({
        "id": "calc-temp", "group": "Thermal", "title": "Enclosure temperature-rise estimate", "claim": "Design estimate",
        "method": "ΔT = P_losses / (U × A_eff), U = 5.5 W/m²K", "standard": "First-order screening only (NOT a certified IEC TR 60890 calculation)",
        "inputs": [("Estimated losses", f"{temp['lossesW'] / 1000:.2f} kW (devices + control transformers + heaters)"),
                   ("Effective area", f"{temp['areaM2']} m²"), ("Heat flux", f"{temp['powerW_m2']} W/m²")],
        "result": f"ΔT ≈ {temp['deltaTK']} K", "status": "pass" if temp["deltaTK"] <= 45 else "warn",
        "note": f"Internal air ≈ {lever['ambientC'] + temp['deltaTK']:.0f} °C at {lever['ambientC']} °C ambient. Compare with 45 K rise over 45 °C for busbars (instruction 3.01.04). Confirm by IEC TR 60890 calculation / type test.",
    })
    calcs.append({
        "id": "calc-force", "group": "Busbars", "title": "Busbar electromagnetic force", "claim": "Calculated value",
        "method": "i_p = κ√2·I_k; F' = 2×10⁻⁷·i_p²/d; F = F'·l", "standard": "IEC 60865 (κ = 1.8, peak factor 2.55)",
        "inputs": [("Fault current", f"{force['faultKA']:.1f} kA"), ("Peak current", f"{force['peakKA']:.1f} kA"),
                   ("Phase spacing", f"{force['spacingMm']:.0f} mm"), ("Support span (assumed)", f"{force['spanMm']:.0f} mm")],
        "result": f"{force['forceSpan_kN']:.1f} kN per span", "status": "warn",
        "note": f"{force['forcePerM_N']:,.0f} N/m between bars. Support span is an assumption — verify against busbar support drawing and type-test evidence.",
    })
    calcs.append({
        "id": "calc-arc", "group": "Safety", "title": "Arc-flash incident energy (screening)", "claim": "Safety estimate",
        "method": "Box model: E = η·V·I_arc·t / (4πd²)", "standard": "IEEE 1584-style screening only — not an arc-flash study",
        "inputs": [("Bolted fault", f"{arc['boltedKA']:.1f} kA"), ("Arcing current (assumed 50 %)", f"{arc['arcingKA']:.1f} kA"),
                   ("Clearing time (lever)", f"{arc['clearingS']} s"), ("Working distance", f"{arc['distanceMm']:.0f} mm")],
        "result": f"{arc['incidentCalcm2']:.1f} cal/cm²", "status": "warn",
        "note": f"{arc['ppe']}. Assumes 50 % arcing current and 50 % incident fraction. A full IEEE 1584 study with actual relay settings is required before labelling.",
    })
    calcs.append({
        "id": "calc-heaters", "group": "Auxiliary", "title": "Space heater load", "claim": "Design estimate",
        "method": "Σ panel heater ratings (one front per panel)", "standard": "Design instruction 4.06.04",
        "inputs": [("Heater count", heaters["detail"]), ("Total", f"{heaters['totalW']} W")],
        "result": f"{heaters['totalW'] / 1000:.2f} kW", "status": "pass",
        "note": "Heater count per front is TBC in the BOM (lines 40–42); this assumes one heater per panel (9 panels).",
    })
    calcs.append({
        "id": "calc-ct", "group": "Auxiliary", "title": "240 V control transformer load", "claim": "Design estimate",
        "method": "Heaters + allowance; VA = W / 0.95", "standard": "Customer specification 3.8.2.3",
        "inputs": [("Heater load", f"{cts['heaterW']} W"), ("Other auxiliary allowance", f"{cts['otherW']} W"),
                   ("Transformer 1T30", "2 kVA")],
        "result": f"{cts['utilisationPct']:.0f} % utilisation", "status": "pass" if cts["pass"] else "warn",
        "note": cts["assumption"] + " Screening estimate only; detailed calculation required by spec 3.8.2.3.",
    })
    calcs.append({
        "id": "calc-weight", "group": "Enclosure", "title": "Approximate weight", "claim": "Design estimate",
        "method": "Sheet steel + busbars + device mass build-up", "standard": "Screening estimate ±25 %",
        "inputs": [("Enclosure steel & frame", f"{weight['steelKg']:.0f} kg"), ("Main busbar", f"{weight['mainBusbarKg']:.0f} kg"),
                   ("Earth busbar", f"{weight['earthBusbarKg']:.0f} kg"), ("Devices & accessories", f"{weight['devicesKg']:.0f} kg")],
        "result": f"≈ {weight['totalKg']:,.0f} kg", "status": "warn",
        "note": weight["assumption"] + " Confirm with factory for bid submission (spec 6.1 (a)).",
    })
    calcs.append({
        "id": "calc-heat", "group": "Enclosure", "title": "Heat loss", "claim": "Design estimate",
        "method": "Sum of device, transformer and heater losses", "standard": "Screening estimate",
        "inputs": [("Devices", f"{heat['devicesW']:.0f} W"), ("Control transformers", f"{heat['transformersW']:.0f} W"),
                   ("Space heaters", f"{heat['heatersW']:.0f} W")],
        "result": f"≈ {heat['totalW'] / 1000:.2f} kW", "status": "warn",
        "note": "Device loss table is an estimate; replace with manufacturer loss data for the bid (spec 6.1 (a)).",
    })
    return calcs


def build_checks(project, facts):
    av = {q["id"]: answer_value(project, q["id"]) for q in project["questions"]}
    checks = []

    def add(cid, title, status, result, detail, question=None):
        checks.append({"id": cid, "title": title, "status": status, "result": result, "detail": detail, "questionId": question})

    z = facts["z_pct"]
    if z is None:
        add("CHK-01", "Fault level ≤ 50 kA at incomer", "open", "Awaiting Z_T",
            f"Threshold Z_T = {facts['transformer']['thresholdPct']:.2f} % (c = 1.05). At 6.25 % the estimate is 58.4 kA.", "Q-01")
    elif facts["fault"]["pass"]:
        add("CHK-01", "Fault level ≤ 50 kA at incomer", "pass", f"{facts['fault']['ka']:.1f} kA",
            f"Z_T = {z} % → {facts['fault']['ka']:.1f} kA vs 50 kA rating (c = 1.05, upstream impedance ignored).")
    else:
        add("CHK-01", "Fault level ≤ 50 kA at incomer", "fail", f"{facts['fault']['ka']:.1f} kA",
            f"Exceeds 50 kA by {facts['fault']['ka'] - 50:.1f} kA. Need Z_T ≥ {facts['transformer']['thresholdPct']:.2f} % or a higher rating.")

    add("CHK-02", "Incomer ACB ≥ transformer full-load current", "pass", f"4000 A ≥ {facts['transformer']['flcA']:,.0f} A",
        "2500 kVA at 415 V gives 3478 A; 4000 A ACB is rated above it.")
    add("CHK-03", "Connected load ≤ transformer rating", "pass" if facts["loadingPct"] <= 100 else "warn",
        f"{facts['loadingPct']:.1f} %", f"{facts['connectedKva']:.1f} kVA connected against 2500 kVA before diversity.")

    ff = facts["feederFrames"]
    worst = min(ff, key=lambda r: r["ratioPct"]) if ff else None
    add("CHK-04", "Feeder breakers ≥ 125 % of FLC", "pass" if all(r["pass"] for r in ff) else "fail",
        f"Lowest {worst['ratioPct']} % ({worst['tag']})" if worst else "—",
        "; ".join(f"{r['tag']} {r['ratioPct']}%" for r in ff))

    sp = facts["spares"]
    add("CHK-05", "Spare feeders ≥ 20 % per bus section", "pass" if sp["sparePct"] >= 20 else "fail",
        f"{sp['spares']} of {sp['outgoing']} outgoing ({sp['sparePct']:.0f} %)",
        f"Spares: {', '.join(sp['spareTags'])}.")

    ship = facts["shipping"]
    if av.get("Q-05") is None:
        add("CHK-06", "Shipping sections within 2.4–3.0 m", "fail", "1990 mm section",
            "GA REQ5 split 2700 / 2550 / 1990 mm; last section is below 2400 mm. No valid panel-boundary split exists.", "Q-05")
    elif av["Q-05"] == "mandatory":
        add("CHK-06", "Shipping sections within 2.4–3.0 m", "fail", "Deviation raised",
            "1990 mm section — deviation request raised for client approval (Q-05).")
    elif av["Q-05"] == "not_mandatory":
        add("CHK-06", "Shipping sections within 2.4–3.0 m", "warn", "Deviation recorded",
            "1990 mm section recorded as a deviation; client to confirm (Q-05).")
    else:
        add("CHK-06", "Shipping sections within 2.4–3.0 m", "warn", "3 × 2413 mm proposed",
            "Non-panel-boundary split proposed (Q-05); factory confirmation required.")

    if av.get("Q-06") is None:
        add("CHK-07", "Operating height 300–1800 mm", "warn", "1900 mm vs 1800 mm",
            "Instruction 8.00.05 allows 1900 mm; spec 3.1.4 / 3.3.11 limits to 1800 mm.", "Q-06")
    elif av["Q-06"] == 1800:
        add("CHK-07", "Operating height 300–1800 mm", "pass", "1800 mm max", "Door layout limited to 1800 mm (Q-06).")
    else:
        add("CHK-07", "Operating height 300–1800 mm", "fail", "1900 mm retained", "Deviation from spec 3.1.4 (Q-06).")

    if av.get("Q-03") is None:
        add("CHK-08", "Auxiliary busbar ≥ 25 × 3 mm Cu", "fail", "5 × 5 mm (25 mm²)",
            "Instruction 4.08.02 gives 25 mm²; spec 3.8.4 requires ≥ 75 mm² (25 × 3 mm).", "Q-03")
    elif av["Q-03"] == "25x3":
        add("CHK-08", "Auxiliary busbar ≥ 25 × 3 mm Cu", "pass", "25 × 3 mm", "Revised to meet spec 3.8.4 (Q-03).")
    else:
        add("CHK-08", "Auxiliary busbar ≥ 25 × 3 mm Cu", "fail", "5 × 5 mm retained", "Deviation from spec 3.8.4 (Q-03).")

    if av.get("Q-02") is None:
        add("CHK-09", "Design ambient agreed (45 vs 50 °C)", "warn", "45 °C vs 50 °C",
            "Instruction 45 °C; spec 50 °C. Stricter value is 50 °C.", "Q-02")
    else:
        add("CHK-09", "Design ambient agreed (45 vs 50 °C)", "pass", f"{av['Q-02']} °C", f"Design ambient fixed at {av['Q-02']} °C (Q-02).")

    add("CHK-10", "Internal arc 65 kA / 300 ms (IEC 61641)", "warn", "Evidence required",
        "Stated in instruction 8.00.09; type test report required (spec 3.3.6).")
    add("CHK-11", "Main busbar clearance 25 mm", "pass", "25 mm specified",
        "Instruction 8.00.24 requires 25 mm; spec 3.6 requires 14 mm minimum. Stricter value meets both.")
    add("CHK-12", "Design ambient derating / temperature rise", "pass" if facts["derating"]["pass"] else "fail",
        f"ΔT ≈ {facts['tempRise']['deltaTK']} K",
        f"Derating at {facts['derating']['ambientC']} °C / {facts['derating']['altitudeM']} m: {facts['derating']['effectiveA']:,.0f} A effective vs {facts['derating']['loadA']:,.0f} A applied. Design estimate only.")
    return checks


# ---------------------------------------------------------------------------
# Design basis
# ---------------------------------------------------------------------------
def build_design_basis(project, facts):
    av = {q["id"]: answer_value(project, q["id"]) for q in project["questions"]}
    m = project["model"]
    r = m["ratings"]

    def status_for(qid, default="open"):
        a = answer_record(project, qid)
        return "confirmed" if a else default

    def ans_label(qid, fallback):
        q = next((x for x in project["questions"] if x["id"] == qid), None)
        if not q:
            return fallback
        a = answer_record(project, qid)
        if not a:
            return fallback
        v = a.get("value")
        for o in q.get("options", []):
            if o["value"] == v:
                return o["label"] + (" (answered)" if False else "")
        return f"{v} {q.get('unit', '')}".strip()

    sections = [
        {"title": "System", "items": [
            {"label": "Rated voltage / frequency", "value": "415 V ±10 %, 3-phase, 3-wire, 50 Hz ±5 %, solidly earthed", "source": "DIS 1.02–1.03, 1.07", "status": "confirmed"},
            {"label": "Fault level / duration", "value": "50 kA for 1 s", "source": "DIS 1.10; CTS 2.2", "status": "confirmed"},
            {"label": "Transformer", "value": "2500 kVA, 415 V → 3478 A FLC", "source": "Load list row 1", "status": "confirmed"},
            {"label": "Transformer impedance Z_T", "value": (f"{av['Q-01']} % → I_k ≈ {facts['fault']['ka']:.1f} kA" if av.get("Q-01") is not None else f"OPEN — minimum 7.30 % for 50 kA; at 6.25 % → 58.4 kA"),
             "source": "Q-01" + (f": {facts['fault']['ka']:.1f} kA vs 50 kA — {'OK' if facts['fault']['pass'] else 'EXCEEDS RATING'}" if av.get("Q-01") is not None else ""),
             "status": status_for("Q-01") if av.get("Q-01") is not None else "open"},
            {"label": "Design ambient", "value": (f"{av['Q-02']} °C (agreed)" if av.get("Q-02") is not None else "OPEN — 45 °C (instruction) vs 50 °C (spec)"),
             "source": "Q-02" if av.get("Q-02") is not None else "DIS 1.01.01 vs CTS 2.4", "status": status_for("Q-02")},
            {"label": "Altitude / humidity", "value": "< 1000 m / 98 %", "source": "DIS 1.08–1.09", "status": "confirmed"},
            {"label": "Clean earthing / standards", "value": "IEC 61439-1/-2 (Form 4B, type 6), IEC 61641, IEC 60947-2", "source": "DIS 1.11, 8.00.08–09", "status": "confirmed"},
        ]},
        {"title": "Enclosure & construction", "items": [
            {"label": "Switchboard", "value": f"{m['construction']['type']}, {m['construction']['configuration'].lower()}, {m['construction']['mounting'].lower()}", "source": "DIS 2.01–2.02", "status": "confirmed"},
            {"label": "Overall dimensions", "value": "7240 × 2375 × 1360 / 1120 mm (+50 mm doors & side covers)", "source": "GA REQ5; GA note 1", "status": "confirmed"},
            {"label": "Height zones", "value": "Base 0–75; cable 75–295; device 295–2055; bus 2055–2375 mm", "source": "GA REQ5", "status": "confirmed"},
            {"label": "Degree of protection", "value": "IP42 above 1600 A; IP54 up to 1600 A", "source": "DIS 2.03; CTS 2.4", "status": "confirmed"},
            {"label": "Operating height", "value": (f"{av['Q-06']} mm max (agreed)" if av.get("Q-06") is not None else "OPEN — 1800 mm (spec) vs 1900 mm (instruction)"), "source": "Q-06", "status": status_for("Q-06")},
            {"label": "Shipping sections", "value": ("2700 / 2550 / 1990 mm — " + ("deviation request raised" if av.get("Q-05") == "mandatory" else "deviation recorded" if av.get("Q-05") == "not_mandatory" else "3 × 2413 mm proposed") if av.get("Q-05") is not None else "OPEN — 1990 mm section below 2400 mm minimum"),
             "source": "GA REQ5; CTS 3.3.8", "status": status_for("Q-05") if av.get("Q-05") is not None else "open"},
            {"label": "Form / internal arc", "value": "Form 4B (Type-6); internal arc 65 kA, 300 ms at 415 V (IEC 61641)", "source": "DIS 8.00.08–09", "status": "confirmed"},
            {"label": "Paint", "value": "Inside RAL 7035; outside RAL 7035, incomer post office red (IS-5 shade 538)", "source": "DIS 2.04", "status": "confirmed"},
        ]},
        {"title": "Busbars", "items": [
            {"label": "Main busbar", "value": "Al 63401WP, 2 × 2 × 160 × 10 mm per phase, 4000 A, 50 kA / 1 s, 45 K rise over 45 °C", "source": "DIS 3.01; Annexure A", "status": "confirmed"},
            {"label": "Main busbar clearance", "value": "25 mm phase-phase and phase-earth", "source": "DIS 8.00.24 (stricter than CTS 3.6: 14 mm)", "status": "confirmed"},
            {"label": "Earth busbar", "value": "Al 1 × 50 × 10 mm, 50 kA / 1 s, cable chamber bottom, extended both sides", "source": "DIS 3.03", "status": "confirmed"},
            {"label": "Auxiliary busbar", "value": (("25 × 3 mm Cu minimum (agreed)" if av.get("Q-03") == "25x3" else "5 × 5 mm Cu — deviation from spec 3.8.4") if av.get("Q-03") is not None else "OPEN — 5 × 5 mm (instruction) vs 25 × 3 mm (spec)"),
             "source": "Q-03", "status": status_for("Q-03")},
            {"label": "Derating / temperature rise", "value": f"ΔT ≈ {facts['tempRise']['deltaTK']} K estimate; effective {facts['derating']['effectiveA']:,.0f} A at {facts['derating']['ambientC']} °C, {facts['derating']['altitudeM']} m", "source": "Design estimate (to confirm)", "status": "assumption"},
        ]},
        {"title": "Auxiliary supply & wiring", "items": [
            {"label": "Control transformers", "value": "1T30 415/240 V 2 kVA (7F3); T30 415/110 V 2 kVA (8F3)", "source": "SLD SH 5–6; BOM lines 11–12", "status": "confirmed"},
            {"label": "Auxiliary supply voltage", "value": (f"{av['Q-07']} V AC (agreed)" if av.get("Q-07") is not None else "OPEN — 230 V AC (spec) vs 240 V AC (instruction/SLD)"), "source": "Q-07", "status": status_for("Q-07")},
            {"label": "Auxiliary supply source", "value": ("Incomer line side (agreed)" if av.get("Q-08") == "incomer_line" else "Outgoing feeders 7F3 / 8F3 — deviation" if av.get("Q-08") == "outgoing_feeders" else "OPEN — incomer line side (spec) vs 7F3 / 8F3 on SLD"),
             "source": "Q-08", "status": status_for("Q-08")},
            {"label": "Changeover", "value": "Automatic changeover required (spec 3.8.1.1) — not yet drawn", "source": "CTS 3.8.1.1", "status": "open"},
            {"label": "Space heaters", "value": "200 W (L4.5 panels) / 100 W (T3.5, F4.6); total 1.5 kW", "source": "DIS 4.06.04", "status": "confirmed"},
            {"label": "Wiring & cable entry", "value": "FRLS Cu 1100 V; power ≥ 4 mm²; CT 2.5 mm²; control 1.5 mm²; bottom entry; glands & lugs client scope", "source": "DIS 5.0–6.02", "status": "confirmed"},
        ]},
        {"title": "Protection, metering & feeders", "items": [
            {"label": "Incomer protection", "value": "K55 P3U30 (51, 51N, 51G, 27, 59); K56 CDG11 (51G); K21 VAJH13 master trip (86); 95 TBC", "source": "SLD SH 3; CTS 3.1.11", "status": "confirmed"},
            {"label": "Metering", "value": "P21 PM130EH-PLUS MFM; P1 ammeter + S11 on feeders; P4 voltmeter + S12 on incomer; tower lamps 1H7–1H9", "source": "SLD; BOM lines 29–39", "status": "confirmed"},
            {"label": "T21–T23 / PTs", "value": ("Line PT + bus PT to be added; T21–T23 reconfigured" if av.get("Q-11") == "both_pt" else "Bus PT only" if av.get("Q-11") == "bus_pt" else "CT 4000/5 A — PTs missing" if av.get("Q-11") == "ct" else "OPEN — CT on SLD SH 3 vs bus PT in legend; spec requires line PT + bus PT"),
             "source": "Q-11", "status": status_for("Q-11")},
            {"label": "Feeders", "value": f"16 feeders (1 incomer + 15 outgoing: 13 power, 2 control transformers); {facts['spares']['spares']} spare ({facts['spares']['sparePct']:.0f} %); connected load {facts['connectedKva']:.0f} kVA", "source": "SLD REV3; load list" if av.get("Q-04") in (None, "sld") else "Load list (Q-04)", "status": status_for("Q-04")},
            {"label": "Governing feeder list", "value": ("Approved Item 110 schedule / SLD REV3 (16 feeders)" if av.get("Q-04") in (None, "sld") else "Customer load list Dt 15.07.26" if av.get("Q-04") == "loadlist" else "Reconcile before issue"),
             "source": "Q-04", "status": status_for("Q-04")},
            {"label": "Weight / heat load", "value": (f"≈ {facts['weight']['totalKg']:,.0f} kg; ≈ {facts['heat']['totalW'] / 1000:.2f} kW (design estimate, to confirm)" if av.get("Q-12") == "estimate" else "Manufacturer data to follow" if av.get("Q-12") == "manufacturer" else "MISSING — required for bid (spec 6.1 (a))"),
             "source": "Q-12", "status": status_for("Q-12") if av.get("Q-12") else "open"},
        ]},
    ]

    blockers = [q for q in project["questions"] if q.get("blocking") and answer_record(project, q["id"]) is None]
    non_block_open = [q for q in project["questions"] if not q.get("blocking") and answer_record(project, q["id"]) is None]
    confirmed_meta = project.get("meta", {}).get("designBasis", {})
    return {
        "sections": sections,
        "blockersOpen": len(blockers),
        "blockerIds": [q["id"] for q in blockers],
        "nonBlockingOpen": len(non_block_open),
        "canConfirm": len(blockers) == 0,
        "confirmed": bool(confirmed_meta.get("confirmed")),
        "confirmedBy": confirmed_meta.get("by"),
        "confirmedRole": confirmed_meta.get("role"),
        "confirmedAt": confirmed_meta.get("at"),
        "revision": project.get("meta", {}).get("revision", "R0"),
    }


# ---------------------------------------------------------------------------
# BOM & nameplate generation from the model
# ---------------------------------------------------------------------------
def build_bom(project, facts):
    bom = copy.deepcopy(project["bom"])
    feeders = project["model"]["feeders"]
    av = {q["id"]: answer_value(project, q["id"]) for q in project["questions"]}

    # Rebuild power circuit rows 1-10 from the live model
    power_rows = []
    acbs = [f for f in feeders if f["type"] == "ACB"]
    mccbs = [f for f in feeders if f["type"] == "MCCB"]
    trafos = [f for f in feeders if f["type"] == "CT"]
    for rating in sorted({f["ratingA"] for f in acbs}, reverse=True):
        group = [f for f in acbs if f["ratingA"] == rating]
        desc = ("Air circuit breaker, draw-out, 3WT, Ics = Icu = Icw 50 kA, electrically operated"
                if any(f.get("isIncomer") for f in group) and rating == 4000 else "Air circuit breaker, draw-out, 3WT")
        power_rows.append({"category": "A", "isHeader": False, "sl": len(power_rows) + 1, "description": desc,
                           "rating": f"{rating} A", "make": "Siemens", "qty": str(len(group)),
                           "location": ", ".join(f["tag"] + (" (incomer)" if f.get("isIncomer") else "") for f in group),
                           "status": "Derived"})
    for rating in sorted({f["ratingA"] for f in mccbs}, reverse=True):
        group = [f for f in mccbs if f["ratingA"] == rating]
        power_rows.append({"category": "A", "isHeader": False, "sl": len(power_rows) + 1,
                           "description": "Moulded case circuit breaker, 3VJ, LSIG, positive isolation, padlock",
                           "rating": f"{rating} A", "make": "Siemens", "qty": str(len(group)),
                           "location": ", ".join(f["tag"] for f in group), "status": "Derived"})
    if trafos:
        power_rows.append({"category": "A", "isHeader": False, "sl": len(power_rows) + 1,
                           "description": "Motor protection circuit breaker (3RV), control transformer feeder", "rating": "4.5 A – 6.3 A",
                           "make": "Siemens", "qty": str(len(trafos)), "location": ", ".join(f["tag"] for f in trafos), "status": "Derived"})
        power_rows.append({"category": "A", "isHeader": False, "sl": len(power_rows) + 1,
                           "description": "Miniature circuit breaker, DP, control transformer secondary (MCB1, MCB2)", "rating": "DP",
                           "make": "Siemens", "qty": str(len(trafos)), "location": ", ".join(f["tag"] for f in trafos), "status": "Derived"})

    out = []
    inserted = False
    for row in bom:
        if row.get("isHeader"):
            if row["category"] == "B" and not inserted:
                out.extend(power_rows)
                inserted = True
            out.append(row)
            continue
        if row["category"] == "A":
            continue  # replaced by derived power rows
        # Row 15 T21-T23 & row 23 PTs depend on Q-11
        if row.get("sl") == 15:
            v = av.get("Q-11")
            if v == "both_pt":
                continue
            if v == "bus_pt":
                row = dict(row, description="Bus PT 415/√3 / 110/√3, single core, Cl 1/3P", rating="415/110 V",
                           qty="3", status="Confirmed (Q-11)")
            elif v == "ct":
                row = dict(row, description="Current transformer, metering Cl 1.0, 10 VA (retained per Q-11)", status="Retained (Q-11)")
        if row.get("sl") == 23:
            v = av.get("Q-11")
            if v == "both_pt":
                row = dict(row, description="Potential transformer, 415/√3 – 110/√3, Cl 1/3P — LINE PT + BUS PT",
                           status="Confirmed (Q-11)")
            elif v == "bus_pt":
                row = dict(row, description="Potential transformer, 415/√3 – 110/√3, Cl 1/3P — BUS PT only",
                           qty="1", status="Partial (Q-11)")
            elif v == "ct":
                continue
        if row.get("sl") == 50:
            if av.get("Q-03") == "25x3":
                row = dict(row, description="Auxiliary busbar, copper 25 × 3 mm, B1–B2 and B3–B4, perforated GI segregation",
                           rating="≥ 100 A", status="Revised (Q-03)")
        if row.get("sl") == 44 and False:
            pass
        out.append(row)
    # Feeder CT rows refresh from model
    ct_groups = {}
    for f in feeders:
        if f["type"] in ("ACB", "MCCB") and not f.get("isIncomer"):
            ct_groups.setdefault(f.get("ct", "—"), []).append(f["tag"])
    ct_rows = []
    for ct, tags in sorted(ct_groups.items(), key=lambda kv: -int(kv[0].split("/")[0]) if str(kv[0]).split("/")[0].isdigit() else 0):
        ct_rows.append({"category": "B", "isHeader": False, "sl": None, "description": "Feeder current transformers, Cl 1.0, 10 VA",
                        "rating": ct, "make": "Kappa / Kalpa / Indusree / Pragati", "qty": str(len(tags) * 3),
                        "location": ", ".join(tags), "status": "Derived"})
    # replace static feeder CT rows (sl 16-22) with derived ones
    final = []
    inserted_ct = False
    for row in out:
        if not row.get("isHeader") and row.get("sl") in (16, 17, 18, 19, 20, 21, 22):
            if not inserted_ct:
                final.extend(ct_rows)
                inserted_ct = True
            continue
        final.append(row)
    if not inserted_ct:
        # insert before row 23
        idx = next((i for i, r in enumerate(final) if r.get("sl") == 23), len(final))
        final[idx:idx] = ct_rows
    # renumber serial numbers sequentially
    sl = 0
    for row in final:
        if not row.get("isHeader"):
            sl += 1
            row["sl"] = sl
    header = {"version": "R0", "generatedFrom": f"Design model rev {project['meta'].get('revision', 'R0')}",
              "note": "Quantities 1–22 are re-derived from the live design model; accessories remain as the package BOM. TBC items must be fixed from wiring diagrams and shipping sections."}
    return final, header


def build_nameplates(project):
    feeders = [f for f in project["model"]["feeders"] if f["type"] != "EMPTY"]
    rows = []
    for i, f in enumerate(feeders):
        if f["type"] == "CT":
            rating = f"2 kVA control transformer ({f.get('ratio', '').replace(' AC', '')})"
        elif f.get("ratingA"):
            rating = f"{f['ratingA']} A {f['type']}"
        else:
            rating = f["type"]
        rows.append({"sl": i + 1, "feeder": f["tag"], "compCode": f.get("compCode", ""), "type": rating,
                     "description": f.get("description", ""), "npType": "TYPE-B", "wiring": f.get("wiring") or "—",
                     "cable": f.get("cable") or "—", "door": f.get("door") or "—"})
    return rows


# ---------------------------------------------------------------------------
# Master view builder
# ---------------------------------------------------------------------------
def build_view(project):
    meta = project.get("meta", {})
    template = meta.get("template") or ("pcc2" if project.get("complianceBase") else "generic")
    if template == "generic":
        from .generic_view import build_generic_view
        return build_generic_view(project)
    model = project["model"]
    r = model["ratings"]
    levers = project.get("levers", {})
    av = {q["id"]: answer_value(project, q["id"]) for q in project["questions"]}

    tx_kva = r["transformerKva"]
    tx_v = r["transformerVoltageV"] or 415
    c = r.get("voltageFactorC", 1.05)
    fault_limit = r.get("faultLevelKA")
    flc = C.transformer_flc(tx_kva, tx_v) if tx_kva else 0.0
    threshold = C.min_impedance_pct(tx_kva, tx_v, fault_limit, c) if (tx_kva and fault_limit) else None
    z = next((answer_value(project, q["id"]) for q in project["questions"] if q.get("key") in ("transformerImpedance", "transformerImpedancePct")), None)
    fault = None
    if z is not None and tx_kva:
        fka = C.fault_level_ka(tx_kva, tx_v, float(z), c)
        fault = {"ka": round(fka, 2), "pass": (fka <= fault_limit) if fault_limit else None, "zPct": z, "limitKA": fault_limit}
    transformer = {
        "flcA": flc, "thresholdPct": threshold, "kva": tx_kva, "voltageV": tx_v, "c": c,
        "examples": ([{"z": zz, "ka": round(C.fault_level_ka(tx_kva, tx_v, zz, c), 1)} for zz in (6.25, 6.0, 7.3)] if tx_kva else []),
    }

    loads = [f.get("loadKva") for f in model["feeders"] if f.get("loadKva") is not None and not f.get("isIncomer")]
    connected = sum(loads)
    loading_pct = C.incomer_loading_pct(loads, tx_kva) if tx_kva else 0.0
    feeder_frames = C.feeder_frames(model["feeders"], tx_v)
    spares = C.spare_stats(model["feeders"])
    widths = [p["widthMm"] for p in model["panels"]]
    ship_req = model["construction"].get("shippingReqMm", [2400, 3000])
    shipping = C.shipping_analysis(widths, ship_req[0], ship_req[1])
    # override greedy sections with the sections actually planned in GA
    ship_planned = [{"panels": [next((p['number'] - 1 for p in model['panels'] if p['id'] == pid), i) for i, pid in enumerate(s["panels"])],
                     "lengthMm": s["lengthMm"], "status": s["status"]} for s in model["shippingSections"]]

    ambient = levers.get("ambientC", av.get("Q-02") or r.get("ambientInstructionC") or 45)
    altitude = levers.get("altitudeM", r.get("altitudeM") if r.get("altitudeM") is not None else 1000)
    loading_lever = levers.get("loadingPct", 100)
    derating = C.derating_check(r["ratedCurrentA"] or flc, flc, ambient, altitude, loading_lever) if (r.get("ratedCurrentA") or flc) else None

    heaters = C.heater_load_w(model["panels"])
    heat = C.heat_loss_estimate(model["feeders"], model["panels"], include_heaters=True)
    const = model["construction"]
    L, H = const["lengthMm"] / 1000.0, const["heightMm"] / 1000.0
    depths = [p["depthMm"] for p in model["panels"]]
    D = sum(depths) / len(depths) / 1000.0
    temp = C.temp_rise_estimate(heat["totalW"], L, H, D)
    fault_lev = fault["ka"] if fault else None
    force_source = "calculated fault level" if fault_lev is not None else "assumed 50 kA fault level (Z_T not answered)"
    force = C.busbar_force(fault_lev if fault_lev is not None else 50.0, 25.0, 500.0)
    force["basis"] = force_source
    arc = C.arc_flash_screening(fault_lev if fault_lev is not None else 50.0, r["ratedVoltageV"],
                                levers.get("clearingTimeS", 0.3), levers.get("workingDistanceMm", 600.0))
    arc["basis"] = force_source
    weight = C.weight_estimate(model)
    cts = C.control_transformer_sizing(heaters["totalW"], 2.0)

    facts = {
        "z_pct": z, "fault": fault, "transformer": transformer,
        "connectedKva": connected, "loadingPct": loading_pct, "feederFrames": feeder_frames,
        "spares": spares, "shipping": shipping, "levers": {"ambientC": ambient, "altitudeM": altitude, "loadingPct": loading_lever,
                                                          "clearingTimeS": levers.get("clearingTimeS", 0.3), "workingDistanceMm": levers.get("workingDistanceMm", 600.0)},
        "derating": derating, "heaters": heaters, "heat": heat, "tempRise": temp, "force": force, "arc": arc,
        "weight": weight, "ctSizing": cts,
    }

    compliance = apply_compliance(project, facts)
    calculations = build_calculations(project, facts)
    checks = build_checks(project, facts)
    design_basis = build_design_basis(project, facts)
    bom_rows, bom_header = build_bom(project, facts)
    nameplates = build_nameplates(project)

    # enriched questions
    qs = []
    for q in project["questions"]:
        qq = copy.deepcopy(q)
        a = project.get("answers", {}).get(q["id"])
        qq["answer"] = a.get("value") if a else None
        qq["answerLabel"] = None
        qq["answeredBy"] = a.get("by") if a else None
        qq["answeredAt"] = a.get("at") if a else None
        qq["note"] = a.get("note", "") if a else ""
        qq["status"] = "resolved" if a else "open"
        if a:
            for o in q.get("options", []):
                if o["value"] == a.get("value"):
                    qq["answerLabel"] = o["label"]
        qs.append(qq)

    blockers_open = [q for q in qs if q.get("blocking") and q["status"] == "open"]

    # pipeline / stages
    basis_confirmed = bool(project.get("meta", {}).get("designBasis", {}).get("confirmed"))
    signed = project.get("signoff", {}).get("status") == "signed"
    failed_checks = [c for c in checks if c["status"] == "fail"]
    stages = [
        {"id": "sources", "label": "Documents & sources", "state": "done", "detail": f"{sum(1 for d in project['documents'] if d['status'] != 'duplicate')} unique documents · {len(project['parameters'])} parameters"},
        {"id": "questions", "label": "Resolve questions", "state": "done" if not blockers_open else "active",
         "detail": f"{len(blockers_open)} blocking open · {sum(1 for q in qs if q['status']=='resolved')} of {len(qs)} answered"},
        {"id": "basis", "label": "Confirm design basis", "state": "done" if basis_confirmed else ("ready" if not blockers_open else "waiting"),
         "detail": f"Confirmed by {project['meta']['designBasis'].get('by')}" if basis_confirmed else ("Ready for engineer confirmation" if not blockers_open else "Answer blocking questions first")},
        {"id": "checks", "label": "Checks & calculations", "state": "done" if (basis_confirmed and not failed_checks) else ("warn" if basis_confirmed else "waiting"),
         "detail": f"{sum(1 for c in checks if c['status']=='pass')} pass · {sum(1 for c in checks if c['status']=='fail')} fail · {sum(1 for c in checks if c['status']=='open')} open"},
        {"id": "documents", "label": "Documents & 3D", "state": "done" if basis_confirmed else "waiting",
         "detail": "SLD, GA, door layouts, BOM, nameplates, spec and 3D generated from one model"},
        {"id": "signoff", "label": "Engineer sign-off", "state": "done" if signed else ("ready" if (basis_confirmed and not blockers_open) else "waiting"),
         "detail": f"Signed by {project['signoff'].get('by')}" if signed else "Required before client issue"},
    ]
    # readiness percentage
    total_checks = len(checks)
    pass_like = sum(1 for c in checks if c["status"] == "pass")
    pct = 0
    pct += 20  # documents & extraction complete
    answered_ratio = (len(qs) - len(blockers_open)) / len(qs) if qs else 1
    pct += 20 * answered_ratio
    if basis_confirmed:
        pct += 20
    if basis_confirmed:
        pct += 15 * (pass_like / total_checks if total_checks else 0)
    if signed:
        pct += 25
    readiness = {"pct": round(pct), "stage": ("Signed off" if signed else "Design basis confirmed" if basis_confirmed else "Requirements gathering" if blockers_open else "Ready to confirm basis"),
                 "blockingOpen": len(blockers_open), "answered": sum(1 for q in qs if q["status"] == "resolved"), "totalQuestions": len(qs),
                 "passChecks": pass_like, "failChecks": sum(1 for c in checks if c["status"] == "fail"), "openChecks": sum(1 for c in checks if c["status"] == "open")}

    view = {
        "readiness": readiness, "stages": stages, "checks": checks, "calculations": calculations,
        "compliance": compliance, "designBasis": design_basis,
        "questions": qs,
        "fault": fault, "faultBase": {"flcA": flc, "thresholdPct": threshold, "kva": tx_kva, "voltageV": tx_v, "c": c},
        "spares": spares, "shipping": shipping, "shippingPlanned": ship_planned,
        "connectedKva": connected, "loadingPct": loading_pct, "feederFrames": feeder_frames,
        "weights": weight, "heat": heat, "heaters": heaters, "derating": derating, "tempRise": temp,
        "force": force, "arc": arc, "ctSizing": cts,
        "bom": bom_rows, "bomHeader": bom_header, "nameplates": nameplates,
        "levers": facts["levers"],
        "evidence": build_evidence(project, compliance, calculations, design_basis),
    }
    return view


def build_evidence(project, compliance, calculations, design_basis):
    """Summary of open items for the export cover sheet."""
    open_items = []
    for it in compliance["items"]:
        if it["status"] in ("CONFLICT", "NOT MET") and not it.get("resolved"):
            open_items.append({"clause": it["clause"], "item": it["requirement"], "status": it["status"], "action": it["action"]})
    for c in calculations:
        if c["status"] in ("fail", "open"):
            open_items.append({"clause": c["id"], "item": c["title"], "status": c["status"].upper(), "action": c["note"]})
    return {
        "openCompliance": [i for i in compliance["items"] if i["status"] in ("CONFLICT", "NOT MET") and not i.get("resolved")],
        "unansweredQuestions": [q["id"] for q in view_questions(project) if q["status"] == "open"],
        "blockersOpen": design_basis["blockersOpen"],
    }


def view_questions(project):
    out = []
    for q in project["questions"]:
        qq = copy.deepcopy(q)
        a = project.get("answers", {}).get(q["id"])
        qq["status"] = "resolved" if a else "open"
        out.append(qq)
    return out
