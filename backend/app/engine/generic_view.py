"""Computed view for newly created projects (no curated compliance matrix).

Uses the same deterministic calculation engine as the demo project, but builds
calculations, checks and the one-page design basis from the project's own
questions/parameters instead of the PCC#2 curated overlay.
"""
from __future__ import annotations

import copy

from . import calculations as C
from .view import answer_record, answer_value


def build_generic_view(project):
    model = project["model"]
    r = model["ratings"]
    levers = project.get("levers", {})
    qs_raw = project["questions"]
    ans = project.get("answers", {})

    def av(key):
        q = next((x for x in qs_raw if x.get("key") == key), None)
        return answer_value(project, q["id"]) if q else None

    tx_kva = r.get("transformerKva")
    tx_v = r.get("transformerVoltageV") or 415
    c = r.get("voltageFactorC", 1.05)
    fault_limit = r.get("faultLevelKA")
    flc = C.transformer_flc(tx_kva, tx_v) if tx_kva else 0.0
    threshold = C.min_impedance_pct(tx_kva, tx_v, fault_limit, c) if (tx_kva and fault_limit) else None
    z = av("transformerImpedance")
    fault = None
    if z is not None and tx_kva:
        fka = C.fault_level_ka(tx_kva, tx_v, float(z), c)
        fault = {"ka": round(fka, 2), "pass": (fka <= fault_limit) if fault_limit else None, "zPct": z, "limitKA": fault_limit}
    transformer = {"flcA": flc, "thresholdPct": threshold, "kva": tx_kva, "voltageV": tx_v, "c": c,
                   "examples": ([{"z": zz, "ka": round(C.fault_level_ka(tx_kva, tx_v, zz, c), 1)} for zz in (6.25, 6.0, 7.3)] if tx_kva else [])}

    loads = [f.get("loadKva") for f in model["feeders"] if f.get("loadKva") is not None and not f.get("isIncomer")]
    connected = sum(loads)
    loading_pct = C.incomer_loading_pct(loads, tx_kva) if tx_kva else 0.0
    feeder_frames = C.feeder_frames(model["feeders"], tx_v)
    spares = C.spare_stats(model["feeders"])
    widths = [p["widthMm"] for p in model["panels"]]
    ship_req = model["construction"].get("shippingReqMm", [2400, 3000])
    shipping = C.shipping_analysis(widths, ship_req[0], ship_req[1])
    ship_planned = [{"panels": [next((p["number"] - 1 for p in model["panels"] if p["id"] == pid), i) for i, pid in enumerate(s["panels"])],
                     "lengthMm": s["lengthMm"], "status": s["status"]} for s in model["shippingSections"]]

    ambient = levers.get("ambientC", av("ambient") or r.get("ambientInstructionC") or 45)
    altitude = levers.get("altitudeM", r.get("altitudeM") if r.get("altitudeM") is not None else 1000)
    loading_lever = levers.get("loadingPct", 100)
    base_rating = r.get("ratedCurrentA") or flc
    derating = C.derating_check(base_rating, flc, ambient, altitude, loading_lever) if (base_rating and flc) else None

    heaters = C.heater_load_w(model["panels"])
    heat = C.heat_loss_estimate(model["feeders"], model["panels"], include_heaters=True)
    const = model["construction"]
    L, H = const["lengthMm"] / 1000.0, const["heightMm"] / 1000.0
    depths = [p["depthMm"] for p in model["panels"]] or [1000]
    D = sum(depths) / len(depths) / 1000.0
    temp = C.temp_rise_estimate(heat["totalW"], L, H, D)
    fault_lev = fault["ka"] if fault else None
    basis_note = "calculated fault level" if fault_lev is not None else "assumed 50 kA fault level (Z_T not answered)"
    force = C.busbar_force(fault_lev if fault_lev is not None else 50.0, 25.0, 500.0)
    force["basis"] = basis_note
    arc = C.arc_flash_screening(fault_lev if fault_lev is not None else 50.0, r["ratedVoltageV"] or tx_v,
                                levers.get("clearingTimeS", 0.3), levers.get("workingDistanceMm", 600.0))
    arc["basis"] = basis_note
    weight = C.weight_estimate(model)
    cts = C.control_transformer_sizing(heaters["totalW"], 2.0)
    ship = shipping
    facts = {"z_pct": z, "fault": fault, "transformer": transformer, "connectedKva": connected, "loadingPct": loading_pct,
             "feederFrames": feeder_frames, "spares": spares, "shipping": shipping,
             "levers": {"ambientC": ambient, "altitudeM": altitude, "loadingPct": loading_lever,
                        "clearingTimeS": levers.get("clearingTimeS", 0.3), "workingDistanceMm": levers.get("workingDistanceMm", 600.0)},
             "derating": derating, "heaters": heaters, "heat": heat, "tempRise": temp, "force": force, "arc": arc,
             "weight": weight, "ctSizing": cts}

    # ---- calculations -------------------------------------------------------
    calcs = []
    lim_txt = f"{fault_limit:g} kA" if fault_limit else "TBC"
    if z is None or not tx_kva:
        calcs.append({"id": "calc-fault", "group": "Transformer", "title": "Fault level at transformer terminals", "claim": "Calculated value",
                      "method": "I_k = c × I_FLC / Z_T", "standard": "IEC 60909 (voltage factor c = 1.05, LV)",
                      "inputs": [("Transformer", f"{tx_kva or 'TBC'} kVA, {tx_v} V"), ("Transformer impedance Z_T", "Not answered")],
                      "result": "Awaiting Z_T", "status": "open",
                      "note": (f"Minimum impedance to keep fault level ≤ {lim_txt}: {threshold:.2f} %." if threshold else "Answer the transformer impedance question.")})
    else:
        calcs.append({"id": "calc-fault", "group": "Transformer", "title": "Fault level at transformer terminals", "claim": "Calculated value",
                      "method": "I_k = c × I_FLC / Z_T", "standard": "IEC 60909 (voltage factor c = 1.05, LV; upstream impedance ignored)",
                      "inputs": [("Transformer", f"{tx_kva} kVA, {tx_v} V"), ("Voltage factor c", "1.05"), ("Transformer impedance Z_T", f"{z} %")],
                      "result": f"{fault['ka']:.1f} kA", "status": "pass" if fault["pass"] else "fail",
                      "note": (f"≤ {lim_txt} limit (margin {fault_limit - fault['ka']:.1f} kA); minimum Z_T is {threshold:.2f} %."
                               if fault["pass"] else f"Exceeds the {lim_txt} limit by {fault['ka'] - fault_limit:.1f} kA.")})
    calcs.append({"id": "calc-flc", "group": "Transformer", "title": "Transformer full-load current", "claim": "Calculated value",
                  "method": "I_FLC = S / (√3 × V)", "standard": "First principles",
                  "inputs": [("Transformer rating", f"{tx_kva or 'TBC'} kVA"), ("Rated voltage", f"{tx_v} V")],
                  "result": f"{flc:,.0f} A", "status": "pass" if flc else "open", "note": "Basis for the incomer rating and derating check."})
    calcs.append({"id": "calc-loading", "group": "Transformer", "title": "Incomer loading", "claim": "Calculated value",
                  "method": "Connected load / transformer rating", "standard": "Uploaded load list",
                  "inputs": [("Connected load", f"{connected:.1f} kVA"), ("Transformer", f"{tx_kva or 'TBC'} kVA")],
                  "result": f"{loading_pct:.1f} %", "status": "pass" if loading_pct <= 100 else "warn",
                  "note": "Sum of outgoing feeder loads before diversity."})
    if feeder_frames:
        worst = min(feeder_frames, key=lambda x: x["ratioPct"])
        calcs.append({"id": "calc-feeder", "group": "Feeders", "title": "Feeder breaker vs 125 % of full-load current", "claim": "Calculated value",
                      "method": "Rating ≥ 1.25 × FLC", "standard": "Customer specification 3.2.2", "rows": feeder_frames,
                      "inputs": [(x["tag"], f"{x['ratedA']} A / {x['flcA']} A = {x['ratioPct']} %") for x in feeder_frames],
                      "result": f"Lowest {worst['ratioPct']} % ({worst['tag']})" if all(x["pass"] for x in feeder_frames) else "Check",
                      "status": "pass" if all(x["pass"] for x in feeder_frames) else "fail", "note": "Spare feeders have no load."})
    calcs.append({"id": "calc-spares", "group": "Feeders", "title": "Spare feeder capacity", "claim": "Calculated value",
                  "method": "Spare outgoing feeders / total outgoing feeders", "standard": "Customer specification 3.1.6 (≥ 20 % per bus section)",
                  "inputs": [("Outgoing feeders", f"{spares['outgoing']} ({spares['power']} power + {spares['control']} control transformer)"),
                             ("Spare feeders", f"{spares['spares']} — {', '.join(spares['spareTags']) or 'none'}")],
                  "result": f"{spares['sparePct']:.0f} %", "status": "pass" if spares["sparePct"] >= 20 else "fail",
                  "note": "Counts provisional spares from the load list and any spare added in the emulator."})
    calcs.append({"id": "calc-shipping", "group": "Enclosure", "title": "Shipping section length", "claim": "Calculated value",
                  "method": "Contiguous panel groups vs 2.4–3.0 m", "standard": "Customer specification 3.3.8",
                  "inputs": [("Panel widths", ", ".join(f"{w} mm" for w in widths)),
                             ("Planned split", " / ".join(f"{s['lengthMm']:.0f}" for s in ship["greedySections"]) + " mm"),
                             ("Required", f"{ship_req[0]:.0f}–{ship_req[1]:.0f} mm per section")],
                  "result": "Valid panel-boundary split exists" if ship["feasible"] else "No valid panel-boundary split",
                  "status": "pass" if ship["feasible"] else "fail",
                  "note": f"Total length {ship['totalMm']:.0f} mm; at least {ship['minSectionsNeeded']} sections by the {ship_req[1]:.0f} mm limit, at most {ship['maxSectionsPossible']} by the {ship_req[0]:.0f} mm minimum."})
    if derating:
        calcs.append({"id": "calc-derating", "group": "Thermal", "title": "Ambient & altitude derating (test lever)", "claim": "Derating check",
                      "method": "Effective rating = rated × k_ambient × k_altitude", "standard": "Indicative factors — confirm with manufacturer tables",
                      "inputs": [("Rated current", f"{base_rating:,.0f} A"), ("Ambient", f"{derating['ambientC']} °C → k = {derating['ambientFactor']}"),
                                 ("Altitude", f"{derating['altitudeM']} m → k = {derating['altitudeFactor']}"), ("Applied load", f"{derating['loadA']:,.0f} A ({loading_lever} % of {flc:,.0f} A)")],
                      "result": f"{derating['effectiveA']:,.0f} A effective", "status": "pass" if derating["pass"] else "fail",
                      "note": f"Margin {derating['marginPct']:+.1f} % against the applied load. Screening only."})
    calcs.append({"id": "calc-temp", "group": "Thermal", "title": "Enclosure temperature-rise estimate", "claim": "Design estimate",
                  "method": "ΔT = P_losses / (U × A_eff), U = 5.5 W/m²K", "standard": "First-order screening only (NOT a certified IEC TR 60890 calculation)",
                  "inputs": [("Estimated losses", f"{temp['lossesW'] / 1000:.2f} kW"), ("Effective area", f"{temp['areaM2']} m²"), ("Heat flux", f"{temp['powerW_m2']} W/m²")],
                  "result": f"ΔT ≈ {temp['deltaTK']} K", "status": "pass" if temp["deltaTK"] <= 45 else "warn",
                  "note": f"Internal air ≈ {ambient + temp['deltaTK']:.0f} °C at {ambient} °C ambient. Confirm by calculation / type test."})
    calcs.append({"id": "calc-force", "group": "Busbars", "title": "Busbar electromagnetic force", "claim": "Calculated value",
                  "method": "i_p = κ√2·I_k; F' = 2×10⁻⁷·i_p²/d; F = F'·l", "standard": "IEC 60865 (κ = 1.8, peak factor 2.55)",
                  "inputs": [("Fault current", f"{force['faultKA']:.1f} kA ({basis_note})"), ("Peak current", f"{force['peakKA']:.1f} kA"),
                             ("Phase spacing", f"{force['spacingMm']:.0f} mm"), ("Support span (assumed)", f"{force['spanMm']:.0f} mm")],
                  "result": f"{force['forceSpan_kN']:.1f} kN per span", "status": "warn",
                  "note": f"{force['forcePerM_N']:,.0f} N/m between bars. Support span is an assumption — verify against the busbar support drawing."})
    calcs.append({"id": "calc-arc", "group": "Safety", "title": "Arc-flash incident energy (screening)", "claim": "Safety estimate",
                  "method": "Box model: E = η·V·I_arc·t / (4πd²)", "standard": "IEEE 1584-style screening only — not an arc-flash study",
                  "inputs": [("Bolted fault", f"{arc['boltedKA']:.1f} kA ({basis_note})"), ("Arcing current (assumed 50 %)", f"{arc['arcingKA']:.1f} kA"),
                             ("Clearing time (lever)", f"{arc['clearingS']} s"), ("Working distance", f"{arc['distanceMm']:.0f} mm")],
                  "result": f"{arc['incidentCalcm2']:.1f} cal/cm²", "status": "warn",
                  "note": f"{arc['ppe']}. A full IEEE 1584 study with actual relay settings is required before labelling."})
    calcs.append({"id": "calc-heaters", "group": "Auxiliary", "title": "Space heater load", "claim": "Design estimate",
                  "method": "Σ panel heater ratings (one front per panel)", "standard": "Design instruction 4.06.04",
                  "inputs": [("Heater count", heaters["detail"]), ("Total", f"{heaters['totalW']} W")],
                  "result": f"{heaters['totalW'] / 1000:.2f} kW", "status": "pass", "note": "Assumes one heater per panel."})
    calcs.append({"id": "calc-ct", "group": "Auxiliary", "title": "240 V control transformer load", "claim": "Design estimate",
                  "method": "Heaters + allowance; VA = W / 0.95", "standard": "Customer specification 3.8.2.3",
                  "inputs": [("Heater load", f"{cts['heaterW']} W"), ("Other auxiliary allowance", f"{cts['otherW']} W"), ("Transformer", "2 kVA each")],
                  "result": f"{cts['utilisationPct']:.0f} % utilisation", "status": "pass" if cts["pass"] else "warn",
                  "note": cts["assumption"] + " Screening estimate only."})
    calcs.append({"id": "calc-weight", "group": "Enclosure", "title": "Approximate weight", "claim": "Design estimate",
                  "method": "Sheet steel + busbars + device mass build-up", "standard": "Screening estimate ±25 %",
                  "inputs": [("Enclosure steel & frame", f"{weight['steelKg']:.0f} kg"), ("Main busbar", f"{weight['mainBusbarKg']:.0f} kg"),
                             ("Earth busbar", f"{weight['earthBusbarKg']:.0f} kg"), ("Devices & accessories", f"{weight['devicesKg']:.0f} kg")],
                  "result": f"≈ {weight['totalKg']:,.0f} kg", "status": "warn", "note": weight["assumption"]})
    calcs.append({"id": "calc-heat", "group": "Enclosure", "title": "Heat loss", "claim": "Design estimate",
                  "method": "Sum of device, transformer and heater losses", "standard": "Screening estimate",
                  "inputs": [("Devices", f"{heat['devicesW']:.0f} W"), ("Control transformers", f"{heat['transformersW']:.0f} W"), ("Space heaters", f"{heat['heatersW']:.0f} W")],
                  "result": f"≈ {heat['totalW'] / 1000:.2f} kW", "status": "warn", "note": "Device loss table is an estimate; replace with manufacturer loss data."})

    # ---- checks -------------------------------------------------------------
    checks = []

    def add(cid, title, status, result, detail, qid=None):
        checks.append({"id": cid, "title": title, "status": status, "result": result, "detail": detail, "questionId": qid})

    q_z = next((q["id"] for q in qs_raw if q.get("key") == "transformerImpedance"), None)
    if z is None or not tx_kva:
        add("CHK-01", f"Fault level ≤ {lim_txt} at incomer", "open", "Awaiting Z_T",
            (f"Threshold Z_T = {threshold:.2f} % (c = 1.05)." if threshold else "Transformer impedance not yet known."), q_z)
    elif fault["pass"]:
        add("CHK-01", f"Fault level ≤ {lim_txt} at incomer", "pass", f"{fault['ka']:.1f} kA",
            f"Z_T = {z} % → {fault['ka']:.1f} kA vs {lim_txt} rating (c = 1.05, upstream impedance ignored).")
    else:
        add("CHK-01", f"Fault level ≤ {lim_txt} at incomer", "fail", f"{fault['ka']:.1f} kA",
            f"Exceeds the {lim_txt} limit by {fault['ka'] - fault_limit:.1f} kA. Need Z_T ≥ {threshold:.2f} % or a higher rating." if fault_limit else "No fault level limit recorded.")
    add("CHK-02", "Incomer breaker ≥ transformer full-load current",
        "pass" if (r.get("incomerRatedA") and flc and r["incomerRatedA"] >= flc) else ("open" if not r.get("incomerRatedA") else "fail"),
        f"{r.get('incomerRatedA') or 'TBC'} A vs FLC {flc:,.0f} A" if flc else "FLC TBC",
        "Incomer rating must be at least the transformer full-load current." if (r.get("incomerRatedA") and flc) else "Confirm the incomer breaker rating and transformer kVA.")
    add("CHK-03", "Connected load ≤ transformer rating", "pass" if loading_pct <= 100 else "warn",
        f"{loading_pct:.1f} %", f"{connected:.1f} kVA connected against {tx_kva or 'TBC'} kVA before diversity.")
    if feeder_frames:
        worst = min(feeder_frames, key=lambda x: x["ratioPct"])
        add("CHK-04", "Feeder breakers ≥ 125 % of FLC", "pass" if all(x["pass"] for x in feeder_frames) else "fail",
            f"Lowest {worst['ratioPct']} % ({worst['tag']})", "; ".join(f"{x['tag']} {x['ratioPct']}%" for x in feeder_frames))
    else:
        add("CHK-04", "Feeder breakers ≥ 125 % of FLC", "open", "No loaded feeders", "Upload a load list or add loaded feeders to run this check.")
    add("CHK-05", "Spare feeders ≥ 20 % of outgoing feeders", "pass" if spares["sparePct"] >= 20 else "fail",
        f"{spares['spares']} of {spares['outgoing']} outgoing ({spares['sparePct']:.0f} %)", f"Spares: {', '.join(spares['spareTags']) or 'none'}.")
    q_ship = next((q["id"] for q in qs_raw if q.get("key") == "shippingSections"), None)
    if ship["feasible"]:
        add("CHK-06", "Shipping sections within 2.4–3.0 m", "pass", " / ".join(f"{s['lengthMm']:.0f}" for s in ship["greedySections"]) + " mm",
            "A panel-boundary split satisfies the shipping range.")
    elif ans.get(q_ship) and ans[q_ship].get("value") == "not_mandatory":
        add("CHK-06", "Shipping sections within 2.4–3.0 m", "warn", "Deviation recorded",
            "Planned split " + " / ".join(f"{s['lengthMm']:.0f}" for s in ship["greedySections"]) + " mm; deviation noted for the client (answered).", q_ship)
    else:
        add("CHK-06", "Shipping sections within 2.4–3.0 m", "fail", "No valid panel-boundary split",
            "Planned split " + " / ".join(f"{s['lengthMm']:.0f}" for s in ship["greedySections"]) + " mm; sections outside 2.4–3.0 m need a deviation or factory confirmation.", q_ship)
    q_amb = next((q["id"] for q in qs_raw if q.get("key") == "ambient"), None)
    add("CHK-07", "Design ambient agreed", "pass" if not q_amb or ans.get(q_amb) else "warn",
        f"{ambient} °C", f"Design ambient {ambient} °C used for derating and temperature-rise screening." if not q_amb or ans.get(q_amb) else "Sources disagree on the design ambient — see questions.", q_amb)
    q_aux = next((q["id"] for q in qs_raw if q.get("key") == "auxBusbar"), None)
    aux_val = answer_value(project, q_aux) if q_aux else None
    add("CHK-08", "Auxiliary busbar ≥ 25 × 3 mm Cu", "pass" if aux_val == "25x3" else ("warn" if aux_val is None else "fail"),
        "25 × 3 mm" if aux_val == "25x3" else ("Open" if aux_val is None else "5 × 5 mm retained"),
        "Specification 3.8.4 requires at least 25 × 3 mm copper." if aux_val != "25x3" else "Meets specification 3.8.4.", q_aux)
    if derating:
        add("CHK-09", "Design ambient derating / temperature rise", "pass" if derating["pass"] else "fail",
            f"{derating['effectiveA']:,.0f} A effective", f"ΔT ≈ {temp['deltaTK']} K; derating at {derating['ambientC']} °C / {derating['altitudeM']} m: {derating['effectiveA']:,.0f} A effective vs {derating['loadA']:,.0f} A applied. Design estimate only.")

    # ---- design basis -------------------------------------------------------
    params = {p["key"]: p for p in project.get("parameters", [])}

    def pv(key, fallback="TBC"):
        p = params.get(key)
        if not p or p.get("status") == "missing":
            return fallback
        v = p.get("value")
        unit = p.get("unit", "")
        return f"{v} {unit}".strip() if not isinstance(v, str) or unit not in v else v

    def q_item(key, label):
        q = next((x for x in qs_raw if x.get("key") == key), None)
        if not q:
            return None
        a = ans.get(q["id"])
        if a is None:
            return {"label": label, "value": "OPEN — " + q.get("question", ""), "source": q["id"], "status": "open"}
        lab = f"{a.get('value')} {q.get('unit', '')}".strip()
        for o in q.get("options", []):
            if o["value"] == a.get("value"):
                lab = o["label"]
        return {"label": label, "value": lab, "source": f"{q['id']} (answered by {a.get('by')})", "status": "confirmed"}

    sys_items = [
        {"label": "Rated voltage / frequency", "value": f"{pv('ratedVoltage')} ± 10 %, {pv('frequencyHz')}, {pv('phases', '3Ph 3W')}", "source": "Extracted", "status": "confirmed"},
        {"label": "Fault level / duration", "value": f"{pv('faultLevelKA')} for {pv('faultDurationS')}", "source": "Extracted", "status": "confirmed"},
        {"label": "Transformer", "value": f"{pv('transformerKva')} → {flc:,.0f} A FLC" if flc else "TBC", "source": "Extracted", "status": "confirmed" if tx_kva else "open"},
    ]
    for key, label in [("transformerImpedance", "Transformer impedance Z_T"), ("ambient", "Design ambient"), ("governingFeederList", "Governing feeder list")]:
        it = q_item(key, label)
        if it:
            sys_items.append(it)
    const_items = [
        {"label": "Board type", "value": pv("boardType", model["construction"]["type"]), "source": "Extracted" if "boardType" in params else "Provisional", "status": "confirmed" if "boardType" in params else "assumption"},
        {"label": "Degree of protection", "value": pv("ipRating", "TBC"), "source": "Extracted" if "ipRating" in params else "TBC", "status": "confirmed" if "ipRating" in params else "open"},
        {"label": "Form of separation", "value": pv("formOfSeparation", "TBC"), "source": "Extracted" if "formOfSeparation" in params else "TBC", "status": "confirmed" if "formOfSeparation" in params else "open"},
        {"label": "Overall dimensions (provisional)", "value": "%d mm (L) × %d mm (H); depths %s mm" % (const["lengthMm"], const["heightMm"], ", ".join(sorted({str(x["depthMm"]) for x in model["panels"]}))), "source": "Provisional panel allocation", "status": "assumption"},
    ]
    bus_items = [
        {"label": "Main busbar", "value": "%s — %s" % (pv("mainBusbar", model["busbars"]["main"]["configuration"]), ("%s A" % model["busbars"]["main"]["ratingA"]) if model["busbars"]["main"].get("ratingA") else "rating TBC / manufacturer to size"), "source": "Extracted" if "mainBusbar" in params else "TBC", "status": "confirmed" if "mainBusbar" in params else "open"},
        {"label": "Derating / temperature rise", "value": (f"ΔT ≈ {temp['deltaTK']} K estimate; effective {derating['effectiveA']:,.0f} A at {derating['ambientC']} °C, {derating['altitudeM']} m" if derating else "TBC"), "source": "Design estimate (to confirm)", "status": "assumption"},
    ]
    aux_items = []
    for key, label in [("auxBusbar", "Auxiliary busbar"), ("auxVoltage", "Auxiliary supply voltage")]:
        it = q_item(key, label)
        if it:
            aux_items.append(it)
    prot_items = [
        {"label": "Feeders (provisional)", "value": f"{spares['outgoing']} outgoing ({spares['power']} power + {spares['control']} control transformer); {spares['spares']} spare ({spares['sparePct']:.0f} %); connected load {connected:.0f} kVA", "source": "Provisional allocation from the load list / extraction", "status": "assumption" if model.get("provisional") else "confirmed"},
        {"label": "Weight / heat load", "value": f"≈ {weight['totalKg']:,.0f} kg; ≈ {heat['totalW'] / 1000:.2f} kW (design estimate, to confirm)", "source": "Design estimate", "status": "assumption"},
    ]
    sections = [{"title": "System", "items": sys_items}, {"title": "Enclosure & construction", "items": const_items},
                {"title": "Busbars", "items": bus_items}]
    if aux_items:
        sections.append({"title": "Auxiliary supply", "items": aux_items})
    sections.append({"title": "Feeders & protection", "items": prot_items})

    blockers = [q for q in qs_raw if q.get("blocking") and ans.get(q["id"]) is None]
    non_block_open = [q for q in qs_raw if not q.get("blocking") and ans.get(q["id"]) is None]
    confirmed_meta = project.get("meta", {}).get("designBasis", {})
    design_basis = {"sections": sections, "blockersOpen": len(blockers), "blockerIds": [q["id"] for q in blockers],
                    "nonBlockingOpen": len(non_block_open), "canConfirm": len(blockers) == 0,
                    "confirmed": bool(confirmed_meta.get("confirmed")), "confirmedBy": confirmed_meta.get("by"),
                    "confirmedRole": confirmed_meta.get("role"), "confirmedAt": confirmed_meta.get("at"),
                    "revision": project.get("meta", {}).get("revision", "R0")}

    # ---- BOM / nameplates (derived for provisional boards) -------------------
    bom_rows = []
    acbs = [f for f in model["feeders"] if f["type"] == "ACB"]
    mccbs = [f for f in model["feeders"] if f["type"] == "MCCB"]
    for rating in sorted({f["ratingA"] for f in acbs if f.get("ratingA")}, reverse=True):
        group = [f for f in acbs if f["ratingA"] == rating]
        bom_rows.append({"category": "A", "isHeader": False, "sl": len(bom_rows) + 1, "description": "Air circuit breaker, draw-out, 3WT",
                         "rating": f"{rating} A", "make": "TBC", "qty": str(len(group)),
                         "location": ", ".join(f["tag"] for f in group), "status": "Derived (TBC make)"})
    for rating in sorted({f["ratingA"] for f in mccbs if f.get("ratingA")}, reverse=True):
        group = [f for f in mccbs if f["ratingA"] == rating]
        bom_rows.append({"category": "A", "isHeader": False, "sl": len(bom_rows) + 1, "description": "Moulded case circuit breaker, 3VJ, LSIG",
                         "rating": f"{rating} A", "make": "TBC", "qty": str(len(group)),
                         "location": ", ".join(f["tag"] for f in group), "status": "Derived (TBC make)"})
    empties = [f for f in model["feeders"] if f["type"] == "EMPTY"]
    if empties:
        bom_rows.append({"category": "B", "isHeader": False, "sl": len(bom_rows) + 1, "description": "Unallocated compartment (EMPTY-1)", "rating": "—",
                         "make": "—", "qty": str(len(empties)), "location": ", ".join(f"{f['tag']} ({f['modules']}M)" for f in empties), "status": "Provisional"})
    bom_rows.append({"category": "C", "isHeader": False, "sl": len(bom_rows) + 1, "description": "Switchboard enclosure, busbars, wiring and accessories", "rating": "—",
                     "make": "TBC", "qty": "1", "location": "complete board", "status": "Provisional — curate against the customer BOM"})
    bom_header = {"version": "R0", "generatedFrom": f"Design model rev {project['meta'].get('revision', 'R0')}",
                  "note": "Provisional BOM derived from the extracted load list. Upload a customer BOM or build the catalogue mapping to complete it."}

    qs = []
    for q in qs_raw:
        qq = copy.deepcopy(q)
        a = ans.get(q["id"])
        qq["answer"] = a.get("value") if a else None
        qq["answerLabel"] = next((o["label"] for o in q.get("options", []) if a and o["value"] == a.get("value")), None)
        qq["answeredBy"] = a.get("by") if a else None
        qq["answeredAt"] = a.get("at") if a else None
        qq["note"] = a.get("note", "") if a else ""
        qq["status"] = "resolved" if a else "open"
        qs.append(qq)
    blockers_open = [q for q in qs if q.get("blocking") and q["status"] == "open"]

    basis_confirmed = bool(confirmed_meta.get("confirmed"))
    signed = project.get("signoff", {}).get("status") == "signed"
    failed_checks = [c for c in checks if c["status"] == "fail"]
    stages = [
        {"id": "sources", "label": "Documents & sources", "state": "done", "detail": f"{len(project['documents'])} source(s) · {len(project['parameters'])} parameters extracted"},
        {"id": "questions", "label": "Resolve questions", "state": "done" if not blockers_open else "active",
         "detail": f"{len(blockers_open)} blocking open · {sum(1 for q in qs if q['status'] == 'resolved')} of {len(qs)} answered"},
        {"id": "basis", "label": "Confirm design basis", "state": "done" if basis_confirmed else ("ready" if not blockers_open else "waiting"),
         "detail": f"Confirmed by {confirmed_meta.get('by')}" if basis_confirmed else ("Ready for engineer confirmation" if not blockers_open else "Answer blocking questions first")},
        {"id": "checks", "label": "Checks & calculations", "state": "done" if (basis_confirmed and not failed_checks) else ("warn" if basis_confirmed else "waiting"),
         "detail": f"{sum(1 for c in checks if c['status'] == 'pass')} pass · {sum(1 for c in checks if c['status'] == 'fail')} fail · {sum(1 for c in checks if c['status'] == 'open')} open"},
        {"id": "documents", "label": "Documents & 3D", "state": "done" if basis_confirmed else "waiting",
         "detail": "Drawings, BOM and 3D are generated from the provisional model — verify before design freeze"},
        {"id": "signoff", "label": "Engineer sign-off", "state": "done" if signed else ("ready" if (basis_confirmed and not blockers_open) else "waiting"),
         "detail": f"Signed by {project['signoff'].get('by')}" if signed else "Required before client issue"},
    ]
    total_checks = len(checks)
    pass_like = sum(1 for c in checks if c["status"] == "pass")
    pct = 20 + (20 * ((len(qs) - len(blockers_open)) / len(qs)) if qs else 20)
    if basis_confirmed:
        pct += 20 + 15 * (pass_like / total_checks if total_checks else 0)
    if signed:
        pct += 25
    readiness = {"pct": round(pct), "stage": ("Signed off" if signed else "Design basis confirmed" if basis_confirmed else "Requirements gathering" if blockers_open else "Ready to confirm basis"),
                 "blockingOpen": len(blockers_open), "answered": sum(1 for q in qs if q["status"] == "resolved"), "totalQuestions": len(qs),
                 "passChecks": pass_like, "failChecks": sum(1 for c in checks if c["status"] == "fail"), "openChecks": sum(1 for c in checks if c["status"] == "open")}

    comp_items = []
    for c in checks:
        comp_items.append({"clause": c["id"], "requirement": c["title"], "status": "MET" if c["status"] == "pass" else ("NOT MET" if c["status"] == "fail" else "PARTIAL"),
                           "response": c["result"], "action": c["detail"], "resolved": False, "verify": "Calculated"})
    compliance = {"items": comp_items, "summary": {"total": len(comp_items), "MET": sum(1 for i in comp_items if i["status"] == "MET"),
                                                   "PARTIAL": sum(1 for i in comp_items if i["status"] == "PARTIAL"),
                                                   "NOT MET": sum(1 for i in comp_items if i["status"] == "NOT MET"), "CONFLICT": 0, "EVIDENCE": 0, "N/A": 0,
                                                   "resolved": 0}}

    # nameplates
    nameplates = []
    for i, f in enumerate([x for x in model["feeders"] if x["type"] != "EMPTY"]):
        rating = (f"2 kVA control transformer" if f["type"] == "CT" else (f"{f['ratingA']} A {f['type']}" if f.get("ratingA") else f["type"]))
        nameplates.append({"sl": i + 1, "feeder": f["tag"], "compCode": f.get("compCode", ""), "type": rating, "description": f.get("description", ""),
                           "npType": "TYPE-B", "wiring": f.get("wiring") or "—", "cable": f.get("cable") or "—", "door": f.get("door") or "—"})

    evidence = {"openCompliance": [i for i in compliance["items"] if i["status"] == "NOT MET"],
                "unansweredQuestions": [q["id"] for q in qs if q["status"] == "open"], "blockersOpen": len(blockers_open)}

    return {
        "readiness": readiness, "stages": stages, "checks": checks, "calculations": calcs, "compliance": compliance,
        "designBasis": design_basis, "questions": qs, "fault": fault,
        "faultBase": {"flcA": flc, "thresholdPct": threshold, "kva": tx_kva, "voltageV": tx_v, "c": c},
        "spares": spares, "shipping": shipping, "shippingPlanned": ship_planned, "connectedKva": connected, "loadingPct": loading_pct,
        "feederFrames": feeder_frames, "weights": weight, "heat": heat, "heaters": heaters, "derating": derating, "tempRise": temp,
        "force": force, "arc": arc, "ctSizing": cts, "bom": bom_rows, "bomHeader": bom_header, "nameplates": nameplates,
        "levers": facts["levers"], "evidence": evidence,
    }
