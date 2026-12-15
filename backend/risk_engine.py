"""Root cause analysis, business impact estimation, risk prioritization, and recommendation engine."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from data_pipeline import compute_risk_indicators
from database import fetch_all, sync_alert_for_line, upsert_prediction, utc_now_iso
from ml_engine import ml_engine

SEVERITY_WEIGHT = {"LOW": 0.15, "MEDIUM": 0.45, "HIGH": 0.78, "CRITICAL": 1.0}
ORDER_PRIORITY_WEIGHT = {"LOW": 0.25, "MEDIUM": 0.50, "HIGH": 0.80, "CRITICAL": 1.0}


def build_root_cause_analysis(
    line_meta: Dict[str, Any],
    latest: Dict[str, Any],
    temp_delta: float,
    prediction: Dict[str, Any],
    recent_notes: List[str],
) -> Dict[str, Any]:
    """Explain what could go wrong, signal indicators, strategic importance, and inaction outcome."""
    dtype = prediction["disruption_type"]
    risk_level = prediction["risk_level"]
    temp = float(latest["machine_temp_c"])
    vib = float(latest["vibration_mm_s"])
    stock = float(latest["material_stock_units"])
    req = max(float(latest["material_required_units"]), 1.0)
    mat_delay = float(latest["material_delay_hours"])
    defect = float(latest["defect_rate_pct"])
    w_avail = int(latest["worker_available"])
    w_req = max(int(latest["worker_required"]), 1)
    absent = float(latest["absenteeism_pct"])
    demand = int(latest["demand_units"])
    target = max(int(line_meta["target_output"]), 1)
    deadline = float(line_meta["delivery_deadline_hours"])

    signals: List[str] = []
    if temp >= 82.0 or temp_delta >= 5.0:
        signals.append(f"Machine temperature elevated at {temp:.1f}°C (+{temp_delta:.1f}°C drift over window)")
    if vib >= 3.5:
        signals.append(f"Spindle vibration spike at {vib:.2f} mm/s (warning threshold > 3.5 mm/s)")
    if stock / req < 0.95 or mat_delay >= 2.0:
        signals.append(
            f"Material buffer at {stock:.0f}/{req:.0f} units ({stock/req*100:.0f}% coverage) with {mat_delay:.1f}h supplier delay"
        )
    if defect >= 2.5:
        signals.append(f"Defect rate climbed to {defect:.2f}% (UCL threshold 2.5%)")
    if w_avail < w_req or absent >= 12.0:
        signals.append(f"Workforce coverage at {w_avail}/{w_req} operators ({absent:.1f}% absenteeism)")
    if demand / target >= 1.12:
        signals.append(f"Order demand ({demand} units) exceeds line target ({target} units) with {deadline:.0f}h deadline")

    if not signals:
        signals.append("All telemetry, material, quality, and staffing metrics within normal operating corridors.")

    if dtype == "Machine Downtime":
        what_could_go_wrong = (
            f"Progressive thermal and mechanical stress on {latest['machine_id']} risks an unplanned spindle seizure "
            "or emergency thermal trip within the next 2–4 hours."
        )
        why_important = (
            f"{line_meta['line_name']} feeds high-value order {line_meta['active_order_id']} "
            f"(priority: {line_meta['order_priority']}, due in {deadline:.0f}h)."
        )
        if_no_action = (
            "Bearing failure could force an unscheduled 6–12 hour teardown, causing severe missed SLA penalties, "
            "emergency maintenance overtime, and cascading downstream line starvation."
        )
    elif dtype == "Material Shortage":
        what_could_go_wrong = (
            f"Inventory of {latest['material_name']} is depleting faster than replenishment arrives, "
            "threatening imminent line starvation."
        )
        why_important = (
            f"Order {line_meta['active_order_id']} carries {line_meta['order_priority']} delivery priority with only "
            f"{deadline:.0f}h remaining before customer commit."
        )
        if_no_action = (
            "Line will hit hard stockout within hours, idling skilled operators, forcing rushed air-freight expediting, "
            "and delaying customer shipment commitments."
        )
    elif dtype == "Quality Deviation":
        what_could_go_wrong = (
            "Process drift and inspection failures indicate tooling/nozzle miscalibration, "
            "producing off-spec units at an accelerating scrap rate."
        )
        why_important = (
            "Unchecked quality escapes increase scrap cost, trigger customer containment holds, and consume capacity for rework."
        )
        if_no_action = (
            "Defect rate can breach critical containment limits (>6%), forcing full batch quarantine, "
            "100% manual re-inspection, and lost net good output."
        )
    elif dtype == "Workforce Constraint":
        what_could_go_wrong = (
            "Operator shortage and shift absenteeism leave critical workstations understaffed, "
            "slowing cycle throughput and delaying quality checks."
        )
        why_important = (
            "Understaffed stations bottleneck multi-stage flow and increase operator fatigue errors."
        )
        if_no_action = (
            "Backlog will compound across Shift-2 into Shift-3, requiring expensive overtime and missing shift production targets."
        )
    elif dtype == "Demand Surge Overload":
        what_could_go_wrong = (
            "Expedited demand volume exceeds nominal line capacity within the tight delivery window, "
            "pushing equipment beyond sustainable cycle rates."
        )
        why_important = (
            f"Order {line_meta['active_order_id']} has a {deadline:.0f}h commit window and high SLA exposure."
        )
        if_no_action = (
            "Over-speeding assets elevates thermal/defect risk while still missing on-time-in-full (OTIF) delivery."
        )
    else:
        what_could_go_wrong = "No immediate disruption trajectory detected; standard preventive monitoring active."
        why_important = "Sustaining stable OEE protects plant margin and buffers capacity for higher-risk lines."
        if_no_action = "Routine shift execution continues normally under standard preventive maintenance intervals."

    return {
        "what_could_go_wrong": what_could_go_wrong,
        "operational_signals": signals,
        "why_important": why_important,
        "if_no_action": if_no_action,
        "textual_issue_notes": recent_notes[:3],
        "severity_context": f"{risk_level} risk classified by Random Forest early-warning model.",
    }


def estimate_business_impact(
    line_meta: Dict[str, Any],
    latest: Dict[str, Any],
    prediction: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Estimate quantitative business impact (production loss, downtime, delivery delay, operational cost)
    with explicit, transparent calculation assumptions.
    """
    prob = float(prediction["risk_probability"])
    risk_level = prediction["risk_level"]
    dtype = prediction["disruption_type"]
    target_shift = max(int(line_meta["target_output"]), 1)
    hourly_rate = target_shift / 12.0  # 12-hour observation window
    unit_value = float(line_meta["unit_value_usd"])
    hourly_downtime_cost = float(line_meta["hourly_downtime_cost_usd"])
    deadline = float(line_meta["delivery_deadline_hours"])
    defect = float(latest["defect_rate_pct"])

    base_downtime_hours = {
        "Machine Downtime": 5.5,
        "Material Shortage": 4.5,
        "Quality Deviation": 2.8,
        "Workforce Constraint": 2.2,
        "Demand Surge Overload": 1.8,
        "Normal Operation": 0.2,
    }.get(dtype, 2.0)

    sev_mult = {"LOW": 0.25, "MEDIUM": 0.65, "HIGH": 1.0, "CRITICAL": 1.35}[risk_level]
    est_downtime_hours = round(base_downtime_hours * sev_mult * (0.55 + 0.65 * prob), 1)

    # Production loss includes lost hours + scrap/rework loss
    scrap_units = round(target_shift * (max(0.0, defect - 1.2) / 100.0) * sev_mult)
    est_production_loss_units = int(round(est_downtime_hours * hourly_rate * 0.85 + scrap_units))

    # Delivery delay risk %
    slack_ratio = est_downtime_hours / max(deadline, 1.0)
    delivery_delay_risk_pct = round(min(98.0, max(3.0, (prob * 65.0) + (slack_ratio * 95.0))), 1)
    est_delivery_delay_hours = round(est_downtime_hours * (1.25 if line_meta["order_priority"] in {"CRITICAL", "HIGH"} else 0.9), 1)

    # Cost breakdown
    downtime_cost = round(est_downtime_hours * hourly_downtime_cost)
    scrap_rework_cost = round(scrap_units * unit_value * 0.65)
    overtime_expedite_cost = round(
        (950.0 if dtype in {"Material Shortage", "Demand Surge Overload"} else 620.0) * sev_mult * (0.6 + prob)
    )
    total_cost_impact = int(downtime_cost + scrap_rework_cost + overtime_expedite_cost)

    assumptions = [
        f"Hourly output baseline derived from line shift target ({hourly_rate:.1f} units/hr across 12h window).",
        f"Unplanned downtime cost modeled at ${hourly_downtime_cost:,.0f}/hr (idle machine + fixed overhead).",
        f"Scrap & rework valued at 65% of unit value (${unit_value:,.0f}/unit) above 1.2% baseline defect rate.",
        f"Delivery delay risk incorporates remaining SLA window ({deadline:.0f}h) and ML disruption probability ({prob*100:.0f}%).",
        "Estimates assume no preventive intervention is taken (unmitigated scenario).",
    ]

    return {
        "estimated_production_loss_units": est_production_loss_units,
        "estimated_downtime_hours": est_downtime_hours,
        "delivery_delay_risk_pct": delivery_delay_risk_pct,
        "estimated_delivery_delay_hours": est_delivery_delay_hours,
        "estimated_cost_impact_usd": total_cost_impact,
        "cost_breakdown": {
            "downtime_cost_usd": downtime_cost,
            "scrap_rework_cost_usd": scrap_rework_cost,
            "overtime_expedite_cost_usd": overtime_expedite_cost,
        },
        "assumptions": assumptions,
    }


def compute_priority_score(
    line_meta: Dict[str, Any],
    prediction: Dict[str, Any],
    impact: Dict[str, Any],
) -> float:
    """
    Intelligent Risk Prioritization Engine (0-100):
    Weights: Probability (25%), Severity (25%), Production Impact (20%), Delivery Urgency (15%), Operational Cost (15%).
    """
    prob_score = float(prediction["risk_probability"]) * 100.0
    sev_score = SEVERITY_WEIGHT.get(prediction["risk_level"], 0.2) * 100.0
    prod_loss_ratio = min(1.0, impact["estimated_production_loss_units"] / max(int(line_meta["target_output"]) * 0.5, 1.0))
    prod_score = prod_loss_ratio * 100.0

    deadline = float(line_meta["delivery_deadline_hours"])
    prio_w = ORDER_PRIORITY_WEIGHT.get(str(line_meta["order_priority"]).upper(), 0.5)
    urgency_raw = min(1.0, (24.0 / max(deadline, 2.0)) * 0.55 + prio_w * 0.45)
    urgency_score = urgency_raw * 100.0

    cost_score = min(1.0, impact["estimated_cost_impact_usd"] / 35000.0) * 100.0

    composite = (
        0.25 * prob_score
        + 0.25 * sev_score
        + 0.20 * prod_score
        + 0.15 * urgency_score
        + 0.15 * cost_score
    )
    return round(min(99.9, max(1.0, composite)), 1)


def generate_condition_based_recommendations(
    line_meta: Dict[str, Any],
    latest: Dict[str, Any],
    temp_delta: float,
    prediction: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Generate concrete, condition-triggered preventive recommendations tailored to plant roles.
    Strictly driven by observed telemetry conditions.
    """
    recs: List[Dict[str, Any]] = []
    temp = float(latest["machine_temp_c"])
    vib = float(latest["vibration_mm_s"])
    stock = float(latest["material_stock_units"])
    req = max(float(latest["material_required_units"]), 1.0)
    mat_delay = float(latest["material_delay_hours"])
    defect = float(latest["defect_rate_pct"])
    w_avail = int(latest["worker_available"])
    w_req = max(int(latest["worker_required"]), 1)
    absent = float(latest["absenteeism_pct"])
    demand = int(latest["demand_units"])
    target = max(int(line_meta["target_output"]), 1)

    if temp >= 82.0 or temp_delta >= 5.0 or vib >= 3.5:
        recs.append(
            {
                "action": f"Inspect {latest['machine_id']} spindle bearings, flush coolant loop, and throttle speed by 10% during preventive check.",
                "trigger_condition": f"Temp {temp:.1f}°C (+{temp_delta:.1f}°C drift), Vibration {vib:.2f} mm/s",
                "responsible_team": "Maintenance Team",
                "target_role": "Maintenance Engineer & Line Supervisor",
                "urgency": "IMMEDIATE" if (temp >= 90 or vib >= 5.0) else "HIGH",
                "expected_benefit": "Prevents catastrophic bearing seizure and avoids ~5–8h unplanned teardown.",
            }
        )

    if stock / req < 0.95 or mat_delay >= 2.0:
        recs.append(
            {
                "action": f"Trigger emergency replenishment / safety-stock transfer for {latest['material_name']} and confirm vendor ETA.",
                "trigger_condition": f"Stock coverage {stock/req*100:.0f}% ({stock:.0f}/{req:.0f}), Delay {mat_delay:.1f}h",
                "responsible_team": "Supply Chain & Logistics",
                "target_role": "Materials Planner & Plant Manager",
                "urgency": "IMMEDIATE" if stock / req < 0.65 else "HIGH",
                "expected_benefit": "Bridges material gap before hard stockout stops assembly.",
            }
        )

    if defect >= 2.5 or str(latest["inspection_result"]).upper() in {"FAIL", "REWORK"}:
        recs.append(
            {
                "action": f"Perform immediate quality audit and tooling/nozzle calibration on {latest['machine_id']}; quarantine last batch.",
                "trigger_condition": f"Defect rate {defect:.2f}% (Inspection: {latest['inspection_result']})",
                "responsible_team": "Quality Engineering",
                "target_role": "QA Supervisor",
                "urgency": "HIGH" if defect >= 4.0 else "MEDIUM",
                "expected_benefit": "Halts scrap accumulation and protects OTIF quality compliance.",
            }
        )

    if w_avail < w_req or absent >= 12.0:
        recs.append(
            {
                "action": f"Reallocate {max(1, w_req - w_avail)} cross-trained operator(s) from healthy lines (e.g., LINE-D) to cover {latest['shift_name']}.",
                "trigger_condition": f"Staffing {w_avail}/{w_req} operators ({absent:.1f}% absenteeism)",
                "responsible_team": "Shift Operations",
                "target_role": "Production Supervisor",
                "urgency": "MEDIUM" if (w_req - w_avail) <= 2 else "HIGH",
                "expected_benefit": "Restores bottleneck station throughput without full overtime rollout.",
            }
        )

    if demand / target >= 1.12:
        recs.append(
            {
                "action": f"Reprioritize {line_meta['active_order_id']} queue, split non-urgent orders, and schedule staged changeover window.",
                "trigger_condition": f"Demand load {demand/target*100:.0f}% of capacity ({line_meta['delivery_deadline_hours']:.0f}h SLA)",
                "responsible_team": "Production Planning",
                "target_role": "Plant Manager",
                "urgency": "HIGH" if float(line_meta["delivery_deadline_hours"]) <= 14.0 else "MEDIUM",
                "expected_benefit": "Protects top-priority SLA delivery without overloading thermally stressed assets.",
            }
        )

    if not recs:
        recs.append(
            {
                "action": f"Maintain standard preventive schedule on {line_meta['line_name']}; keep cross-trained floaters ready.",
                "trigger_condition": "All operational KPIs nominal",
                "responsible_team": "Line Operations",
                "target_role": "Shift Supervisor",
                "urgency": "LOW",
                "expected_benefit": "Preserves high OEE and provides buffer capacity for plant-wide reallocation.",
            }
        )

    return recs


def evaluate_all_lines(force_reopen_alerts: bool = False) -> List[Dict[str, Any]]:
    """
    Group operational telemetry by line, run ML predictions, compute business impact,
    prioritize risks, generate condition-based recommendations, and sync alerts.
    """
    lines = fetch_all("SELECT * FROM production_lines ORDER BY line_id")
    telemetry_rows = fetch_all("SELECT * FROM operational_telemetry ORDER BY timestamp ASC")
    if not lines or not telemetry_rows:
        return []

    df_tel = pd.DataFrame(telemetry_rows)
    results: List[Dict[str, Any]] = []

    for line_meta in lines:
        lid = line_meta["line_id"]
        grp = df_tel[df_tel["line_id"] == lid].sort_values("timestamp")
        if grp.empty:
            continue

        latest = grp.iloc[-1].to_dict()
        # Temperature trend over window
        if len(grp) >= 4:
            early_temp = float(grp.iloc[: max(1, len(grp) // 3)]["machine_temp_c"].mean())
            temp_delta = round(float(latest["machine_temp_c"]) - early_temp, 2)
        else:
            temp_delta = 0.0

        stock_cov = float(latest["material_stock_units"]) / max(float(latest["material_required_units"]), 1.0)
        staff_cov = float(latest["worker_available"]) / max(float(latest["worker_required"]), 1.0)
        demand_ratio = float(latest["demand_units"]) / max(float(line_meta["target_output"]), 1.0)

        ml_features = {
            "machine_temp_c": float(latest["machine_temp_c"]),
            "vibration_mm_s": float(latest["vibration_mm_s"]),
            "downtime_minutes": float(grp.tail(3)["downtime_minutes"].mean()),
            "defect_rate_pct": float(latest["defect_rate_pct"]),
            "stock_coverage_ratio": round(stock_cov, 3),
            "material_delay_hours": float(latest["material_delay_hours"]),
            "staffing_coverage_ratio": round(staff_cov, 3),
            "absenteeism_pct": float(latest["absenteeism_pct"]),
            "demand_to_target_ratio": round(demand_ratio, 3),
            "delivery_deadline_hours": float(line_meta["delivery_deadline_hours"]),
            "temp_trend_delta": temp_delta,
        }

        prediction = ml_engine.predict(ml_features)
        recent_notes = [
            str(n) for n in grp["issue_note"].tolist()[::-1] if str(n).strip()
        ]
        # Deduplicate notes preserving order
        seen_notes = set()
        unique_notes = []
        for n in recent_notes:
            if n not in seen_notes:
                seen_notes.add(n)
                unique_notes.append(n)

        root_cause = build_root_cause_analysis(line_meta, latest, temp_delta, prediction, unique_notes)
        impact = estimate_business_impact(line_meta, latest, prediction)
        priority_score = compute_priority_score(line_meta, prediction, impact)
        recommendations = generate_condition_based_recommendations(line_meta, latest, temp_delta, prediction)
        indicators = compute_risk_indicators(latest)

        pred_record = {
            "line_id": lid,
            "predicted_at": utc_now_iso(),
            "risk_level": prediction["risk_level"],
            "risk_probability": prediction["risk_probability"],
            "disruption_type": prediction["disruption_type"],
            "priority_score": priority_score,
            "contributing_factors": prediction["contributing_factors"],
            "explanation": prediction["explanation"],
            "root_cause": root_cause,
            "impact": impact,
            "recommendations": recommendations,
            "risk_indicators": indicators,
            "is_synthetic": int(latest.get("is_synthetic", 1)),
        }
        upsert_prediction(pred_record)

        # Sync escalation alert for MEDIUM, HIGH, CRITICAL lines
        if prediction["risk_level"] in {"MEDIUM", "HIGH", "CRITICAL"} and recommendations:
            top_rec = recommendations[0]
            escalation_status = (
                "ESCALATED_PLANT_MANAGER"
                if prediction["risk_level"] == "CRITICAL"
                else ("ESCALATED_SUPERVISOR" if prediction["risk_level"] == "HIGH" else "TEAM_ASSIGNED")
            )
            sync_alert_for_line(
                {
                    "alert_key": f"ALERT-{lid}",
                    "line_id": lid,
                    "severity": prediction["risk_level"],
                    "title": f"{lid}: {prediction['disruption_type']} Early Warning",
                    "description": prediction["explanation"],
                    "disruption_type": prediction["disruption_type"],
                    "recommended_intervention": top_rec["action"],
                    "responsible_team": top_rec["responsible_team"],
                    "escalation_status": escalation_status,
                    "force_reopen": force_reopen_alerts,
                }
            )

        results.append(
            {
                **pred_record,
                "line_name": line_meta["line_name"],
                "machine_id": line_meta["machine_id"],
                "class_probabilities": prediction["class_probabilities"],
                "features": ml_features,
            }
        )

    results.sort(key=lambda r: r["priority_score"], reverse=True)
    return results
