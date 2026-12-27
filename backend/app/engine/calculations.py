"""Plain, tested engineering calculations (no AI, no drawing).

Every function is deterministic and returns numbers with the assumptions used.
Claim labels are kept deliberately honest:
  - "Calculated value"    deterministic formula result
  - "Design estimate"     screening estimate with stated assumptions
  - "Derating check"      indicative factors; manufacturer tables required
  - "Safety estimate"     screening only; not an arc-flash study
"""
from __future__ import annotations

import math
from itertools import combinations

SQRT3 = math.sqrt(3.0)


# ---------------------------------------------------------------------------
# Transformer and fault level (IEC 60909 voltage factor method)
# ---------------------------------------------------------------------------
def transformer_flc(kva: float, voltage_v: float = 415.0) -> float:
    """Transformer full-load current in amperes."""
    return kva * 1000.0 / (SQRT3 * voltage_v)


def fault_level_ka(kva: float, voltage_v: float, z_pct: float, c: float = 1.05) -> float:
    """Three-phase fault current at transformer LV terminals: I_k = c * I_FLC / Z_T.

    Ignores upstream impedance (conservative). z_pct is the transformer
    percentage impedance. Returns kA.
    """
    if z_pct <= 0:
        raise ValueError("z_pct must be positive")
    return c * transformer_flc(kva, voltage_v) / (z_pct / 100.0) / 1000.0


def min_impedance_pct(kva: float, voltage_v: float, limit_ka: float, c: float = 1.05) -> float:
    """Minimum transformer impedance (%) so that fault level <= limit_ka."""
    i_flc = transformer_flc(kva, voltage_v)
    return c * i_flc / (limit_ka * 1000.0) * 100.0


# ---------------------------------------------------------------------------
# Loading checks
# ---------------------------------------------------------------------------
def incomer_loading_pct(loads_kva, transformer_kva: float) -> float:
    return sum(float(x) for x in loads_kva if x is not None) / transformer_kva * 100.0


def feeder_frames(feeders, voltage_v: float = 415.0, min_ratio: float = 1.25):
    """Check each loaded power feeder against 125% of full-load current (spec 3.2.2).

    Uses the load-list current where present (it is the customer's stated value);
    otherwise derives FLC from kVA.
    """
    rows = []
    for f in feeders:
        if f.get("isIncomer") or f.get("spare") or f.get("type") in ("EMPTY", "CT"):
            continue
        if f.get("loadKva") is None and f.get("loadA") is None:
            continue
        flc = f.get("loadA")
        if flc is None:
            flc = transformer_flc(f["loadKva"], voltage_v)
        rated = f.get("ratingA") or 0
        ratio = rated / flc if flc else 0.0
        rows.append({
            "tag": f["tag"], "description": f.get("description", ""),
            "ratedA": rated, "flcA": round(flc, 1),
            "ratioPct": round(ratio * 100.0, 1),
            "requiredA": round(flc * min_ratio, 1),
            "pass": ratio >= min_ratio,
        })
    return rows


def spare_stats(feeders):
    outgoing = [f for f in feeders if not f.get("isIncomer") and f.get("type") != "EMPTY"]
    spares = [f for f in outgoing if f.get("spare") and f.get("type") in ("ACB", "MCCB")]
    power = [f for f in outgoing if f.get("type") in ("ACB", "MCCB")]
    control = [f for f in outgoing if f.get("type") == "CT"]
    return {
        "outgoing": len(outgoing), "power": len(power), "control": len(control),
        "spares": len(spares), "sparePct": round(len(spares) / len(outgoing) * 100.0, 1) if outgoing else 0.0,
        "spareTags": [f["tag"] for f in spares],
    }


# ---------------------------------------------------------------------------
# Shipping sections
# ---------------------------------------------------------------------------
def shipping_analysis(panel_widths_mm, min_mm: float = 2400.0, max_mm: float = 3000.0):
    """Split a board into contiguous shipping sections at panel boundaries.

    Returns the greedy split (fill each section up to max_mm), plus an exhaustive
    check of every panel-boundary split to see whether any arrangement meets the
    required range. Also checks the theoretical section count limits.
    """
    widths = [float(w) for w in panel_widths_mm]
    n = len(widths)
    total = sum(widths)

    # greedy split for display
    sections, cur, cur_panels = [], 0.0, []
    for i, w in enumerate(widths):
        if cur + w > max_mm and cur_panels:
            sections.append({"panels": cur_panels, "lengthMm": round(cur, 1)})
            cur, cur_panels = 0.0, []
        cur += w
        cur_panels.append(i)
    if cur_panels:
        sections.append({"panels": cur_panels, "lengthMm": round(cur, 1)})

    # exhaustive search over every possible partition (cut between panels)
    valid_splits = []
    best_min_under_max = None  # maximise the smallest section while respecting max
    for k in range(1, n + 1):
        for cuts in combinations(range(1, n), k - 1):
            bounds = (0,) + cuts + (n,)
            lengths = [round(sum(widths[bounds[j]:bounds[j + 1]]), 1) for j in range(k)]
            if max(lengths) <= max_mm:
                cand = {"sections": lengths, "min": min(lengths), "max": max(lengths)}
                if min_mm <= min(lengths):
                    valid_splits.append(cand)
                if best_min_under_max is None or min(lengths) > best_min_under_max["min"]:
                    best_min_under_max = cand

    max_sections = int(total // min_mm)
    min_sections = math.ceil(total / max_mm)
    return {
        "totalMm": round(total, 1),
        "requiredRangeMm": [min_mm, max_mm],
        "greedySections": sections,
        "validPanelBoundarySplits": valid_splits,
        "bestSplitUnderMax": best_min_under_max,
        "minSectionsNeeded": min_sections,
        "maxSectionsPossible": max_sections,
        "fourSectionsPossible": total >= 4 * min_mm,
        "feasible": len(valid_splits) > 0,
    }


# ---------------------------------------------------------------------------
# Enclosure heat / thermal / derating (design estimates)
# ---------------------------------------------------------------------------
def enclosure_area_m2(length_m: float, height_m: float, depth_m: float) -> float:
    """Effective surface area: front + two sides + top (back is against cable alley)."""
    return length_m * height_m + 2.0 * depth_m * height_m + length_m * depth_m


def temp_rise_estimate(losses_w: float, length_m: float, height_m: float, depth_m: float, u_w_m2k: float = 5.5):
    """First-order enclosure air temperature-rise screening estimate.

    dT = P_losses / (U * A_eff). U = 5.5 W/m2K is a typical painted sheet-steel
    natural convection + radiation value. This is NOT a certified IEC TR 60890
    calculation; it is a design estimate to be confirmed by calculation/type test.
    """
    area = enclosure_area_m2(length_m, height_m, depth_m)
    dt = losses_w / (u_w_m2k * area)
    return {
        "lossesW": round(losses_w, 0), "areaM2": round(area, 1),
        "uWm2K": u_w_m2k, "deltaTK": round(dt, 1),
        "powerW_m2": round(losses_w / area, 1),
    }


DEVICE_LOSSES_W = {
    "1F1": 260, "2F1": 140, "2F2": 110, "3F1": 140, "3F2": 110, "4F1": 170, "5F1": 170,
    "6F1": 95, "6F2": 80, "7F2": 55, "8F2": 55, "9F2": 30, "9F3": 30, "9F4": 30,
}
TRAFO_LOSS_W = 85  # per 2 kVA control transformer (estimate)


def heat_loss_estimate(feeders, panels=None, include_heaters: bool = True):
    devices = []
    total = 0.0
    for f in feeders:
        if f.get("type") in ("ACB", "MCCB"):
            w = DEVICE_LOSSES_W.get(f["tag"], 0)
            total += w
            devices.append({"tag": f["tag"], "lossW": w})
        elif f.get("type") == "CT":
            total += TRAFO_LOSS_W
            devices.append({"tag": f["tag"], "lossW": TRAFO_LOSS_W})
    heaters = sum((p.get("heatersW") or 0) for p in (panels or [])) if include_heaters else 0.0
    return {"devices": devices, "devicesW": round(total - (TRAFO_LOSS_W * 2 if any(f.get('type') == 'CT' for f in feeders) else 0), 0),
            "transformersW": TRAFO_LOSS_W * 2 if any(f.get("type") == "CT" for f in feeders) else 0,
            "heatersW": heaters, "totalW": round(total + heaters, 0)}


AMBIENT_FACTORS = {35: 1.05, 40: 1.00, 45: 0.94, 50: 0.88, 55: 0.82}


def altitude_factor(altitude_m: float) -> float:
    if altitude_m <= 1000:
        return 1.0
    if altitude_m <= 2000:
        return 0.95
    if altitude_m <= 3000:
        return 0.90
    return 0.85


def ambient_factor(ambient_c: float) -> float:
    keys = sorted(AMBIENT_FACTORS)
    if ambient_c <= keys[0]:
        return AMBIENT_FACTORS[keys[0]]
    if ambient_c >= keys[-1]:
        return AMBIENT_FACTORS[keys[-1]]
    for a, b in zip(keys, keys[1:]):
        if a <= ambient_c <= b:
            t = (ambient_c - a) / (b - a)
            return AMBIENT_FACTORS[a] + t * (AMBIENT_FACTORS[b] - AMBIENT_FACTORS[a])
    return 1.0


def derating_check(rated_a: float, load_a: float, ambient_c: float, altitude_m: float, loading_pct: float = 100.0):
    """Indicative busbar/device derating check (manufacturer tables to confirm)."""
    ka = ambient_factor(ambient_c)
    kal = altitude_factor(altitude_m)
    effective = rated_a * ka * kal
    applied_load = load_a * loading_pct / 100.0
    return {
        "ratedA": rated_a, "loadA": round(applied_load, 1),
        "ambientC": ambient_c, "ambientFactor": round(ka, 3),
        "altitudeM": altitude_m, "altitudeFactor": round(kal, 3),
        "effectiveA": round(effective, 1),
        "marginPct": round((effective - applied_load) / applied_load * 100.0, 1) if applied_load else 0.0,
        "pass": effective >= applied_load,
    }


# ---------------------------------------------------------------------------
# Busbar forces (IEC 60865) and arc-flash screening (IEEE 1584 style)
# ---------------------------------------------------------------------------
def busbar_force(fault_ka: float, spacing_mm: float = 25.0, span_mm: float = 500.0, kappa: float = 1.8):
    """Peak electromagnetic force between parallel busbars (IEC 60865 style).

    i_p = kappa * sqrt(2) * I_k ; F' = mu0/(2*pi) * i_p^2 / d ; F = F' * l
    Returns peak force per metre (N/m) and force on one support span (N).
    """
    i_k = fault_ka * 1000.0
    i_p = kappa * math.sqrt(2.0) * i_k
    f_per_m = 2e-7 * i_p ** 2 / (spacing_mm / 1000.0)
    f_span = f_per_m * (span_mm / 1000.0)
    return {"faultKA": fault_ka, "peakKA": round(i_p / 1000.0, 1), "kappa": kappa,
            "spacingMm": spacing_mm, "spanMm": span_mm,
            "forcePerM_N": round(f_per_m, 0), "forceSpan_N": round(f_span, 0),
            "forceSpan_kN": round(f_span / 1000.0, 1)}


def arc_flash_screening(fault_ka: float, voltage_v: float = 415.0, clearing_s: float = 0.3,
                        working_distance_mm: float = 600.0, arcing_fraction: float = 0.5,
                        incident_fraction: float = 0.5):
    """Screening incident-energy estimate, NOT an IEEE 1584 study.

    Uses a simple spherical-radiation box model: E = eta * V * I_arc * t / (4*pi*d^2).
    Arcing current assumed 50% of bolted fault, 50% of arc energy radiated toward
    the worker. Stated assumptions make the claim honestly a safety estimate only.
    """
    i_arc = fault_ka * 1000.0 * arcing_fraction
    energy_j = voltage_v * i_arc * clearing_s
    d_m = working_distance_mm / 1000.0
    j_per_m2 = incident_fraction * energy_j / (4.0 * math.pi * d_m ** 2)
    j_per_cm2 = j_per_m2 / 10000.0
    cal_per_cm2 = j_per_cm2 / 4.184
    return {
        "boltedKA": fault_ka, "arcingKA": round(i_arc / 1000.0, 1), "voltageV": voltage_v,
        "clearingS": clearing_s, "distanceMm": working_distance_mm,
        "incidentJcm2": round(j_per_cm2, 1), "incidentCalcm2": round(cal_per_cm2, 1),
        "ppe": "> 12 cal/cm² — restricted approach only" if cal_per_cm2 > 12 else
               ("8–12 cal/cm² — arc-rated clothing" if cal_per_cm2 > 8 else
                ("4–8 cal/cm² — arc-rated clothing" if cal_per_cm2 > 4 else "≤ 4 cal/cm²")),
    }


# ---------------------------------------------------------------------------
# Weights, heaters, auxiliary loads
# ---------------------------------------------------------------------------
ACB_WEIGHTS_KG = {4000: 80, 2000: 55, 1600: 45, 1250: 38, 1000: 33, 800: 28}
MCCB_WEIGHTS_KG = {630: 10, 250: 5}


def weight_estimate(model) -> dict:
    """Approximate weight build-up (design estimate, ±25%)."""
    c = model["construction"]
    L = c["lengthMm"] / 1000.0
    H = c["heightMm"] / 1000.0
    depths = {p["id"]: p["depthMm"] / 1000.0 for p in model["panels"]}
    avg_d = sum(depths.values()) / len(depths)
    area = enclosure_area_m2(L, H, avg_d)
    steel = area * 0.0018 * 7850.0 + 85.0  # 1.8 mm average sheet + frame/base channel
    bus = model["busbars"]["main"]
    bars = bus.get("barsPerPhase", 2)
    main_kg = bars * 0.160 * 0.010 * 3 * (bus["lengthMm"] / 1000.0) * 2700.0
    earth_kg = 0.050 * 0.010 * (bus["lengthMm"] / 1000.0) * 2700.0
    devices = 0.0
    for f in model["feeders"]:
        if f["type"] == "ACB":
            devices += ACB_WEIGHTS_KG.get(f["ratingA"], 30)
        elif f["type"] == "MCCB":
            devices += MCCB_WEIGHTS_KG.get(f["ratingA"], 6)
        elif f["type"] == "CT":
            devices += 30.0
    devices += 50.0  # relays, meters, CTs, terminals allowance
    total = steel + main_kg + earth_kg + devices
    return {
        "totalKg": round(total, -1), "steelKg": round(steel, -1), "mainBusbarKg": round(main_kg, -1),
        "earthBusbarKg": round(earth_kg, 1), "devicesKg": round(devices, -1),
        "assumption": "±25% screening estimate: 1.8 mm avg. sheet, 2 bars/phase Al main busbar, generic device masses.",
    }


def heater_load_w(panels) -> dict:
    total = sum(p.get("heatersW") or 0 for p in panels)
    l45 = sum(1 for p in panels if (p.get("heatersW") or 0) == 200)
    other = len(panels) - l45
    return {"totalW": total, "countL45": l45, "countOther": other,
            "detail": f"{l45} × 200 W (L4.5) + {other} × 100 W (T3.5/F4.6)"}


def control_transformer_sizing(heater_w: float, trafo_kva: float = 2.0):
    """Screening load on the 240 V auxiliary transformer (design estimate)."""
    aux_other_w = 120.0  # lamps, sockets, indicators allowance
    load_w = heater_w + aux_other_w
    load_va = load_w / 0.95  # assume 0.95 displacement factor
    return {"heaterW": heater_w, "otherW": aux_other_w, "loadW": round(load_w, 0),
            "loadVA": round(load_va, 0), "trafoVA": trafo_kva * 1000.0,
            "utilisationPct": round(load_va / (trafo_kva * 1000.0) * 100.0, 1),
            "pass": load_va <= trafo_kva * 1000.0 * 0.8,
            "assumption": "Heaters at full load + 120 W allowance; 0.95 PF. Verify against actual auxiliary schedule."}
