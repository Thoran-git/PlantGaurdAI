"""Rule-based, live-data-grounded PlantGuard AI Assistant."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from database import fetch_all


def _load_live_context() -> Dict[str, Any]:
    lines = fetch_all("SELECT * FROM production_lines ORDER BY line_id")
    preds = fetch_all("SELECT * FROM predictions ORDER BY priority_score DESC")
    alerts = fetch_all("SELECT * FROM alerts ORDER BY created_at DESC")
    latest_tel = fetch_all(
        """
        SELECT t.* FROM operational_telemetry t
        INNER JOIN (
            SELECT line_id, MAX(timestamp) AS max_ts
            FROM operational_telemetry
            GROUP BY line_id
        ) m ON t.line_id = m.line_id AND t.timestamp = m.max_ts
        ORDER BY t.line_id
        """
    )

    line_map = {l["line_id"]: l for l in lines}
    tel_map = {t["line_id"]: t for t in latest_tel}

    enriched_preds = []
    for p in preds:
        item = dict(p)
        item["contributing_factors"] = json.loads(p["contributing_factors_json"])
        item["root_cause"] = json.loads(p["root_cause_json"])
        item["impact"] = json.loads(p["impact_json"])
        item["recommendations"] = json.loads(p["recommendations_json"])
        item["line_meta"] = line_map.get(p["line_id"], {})
        item["latest_telemetry"] = tel_map.get(p["line_id"], {})
        enriched_preds.append(item)

    return {
        "lines": lines,
        "predictions": enriched_preds,
        "alerts": alerts,
        "telemetry": latest_tel,
    }


def _find_mentioned_line(q: str, preds: List[Dict[str, Any]]) -> Dict[str, Any] | None:
    q_up = q.upper()
    for p in preds:
        lid = p["line_id"].upper()
        mid = str(p.get("line_meta", {}).get("machine_id", "")).upper()
        if lid in q_up or lid.replace("-", " ") in q_up or (mid and mid in q_up):
            return p
        # Match "line a", "line b", etc.
        short = lid.replace("LINE-", "LINE ")
        if short in q_up:
            return p
    return None


def answer_question(question: str) -> Dict[str, Any]:
    """Generate a grounded, non-hallucinated response from live plant telemetry, ML predictions, and alerts."""
    q = question.strip()
    ql = q.lower()
    ctx = _load_live_context()
    preds = ctx["predictions"]
    alerts = ctx["alerts"]

    if not preds:
        return {
            "answer": "No operational telemetry is currently loaded in the system. Upload a CSV dataset or load the baseline dataset to run early-warning analysis.",
            "cited_lines": [],
            "suggested_followups": ["Load baseline plant data", "Which production line has the highest disruption risk?"],
        }

    top = preds[0]
    mentioned = _find_mentioned_line(q, preds)
    target_pred = mentioned or top

    total_loss_units = sum(p["impact"]["estimated_production_loss_units"] for p in preds)
    total_cost_usd = sum(p["impact"]["estimated_cost_impact_usd"] for p in preds)
    total_downtime_hrs = sum(p["impact"]["estimated_downtime_hours"] for p in preds)
    active_alerts = [a for a in alerts if a["status"] != "RESOLVED"]

    # 1. Highest risk / What should be addressed first
    if any(k in ql for k in ["highest", "first", "top risk", "most critical", "priorit", "address first"]):
        imp = top["impact"]
        top_rec = top["recommendations"][0] if top["recommendations"] else {}
        lines_summary = "\n".join(
            f"- **{p['line_id']}** ({p['risk_level']} | Priority {p['priority_score']}/100): "
            f"{p['disruption_type']} — {p['risk_probability']*100:.1f}% probability, "
            f"est. loss {p['impact']['estimated_production_loss_units']} units (${p['impact']['estimated_cost_impact_usd']:,})"
            for p in preds
        )
        answer = (
            f"**Highest-Priority Disruption:** **{top['line_id']}** ({top['line_meta'].get('line_name', top['line_id'])}) "
            f"ranks **#1** with a Priority Score of **{top['priority_score']}/100** (**{top['risk_level']}**, "
            f"**{top['risk_probability']*100:.1f}%** disruption probability for **{top['disruption_type']}**).\n\n"
            f"**Why it must be addressed first:** {top['root_cause']['what_could_go_wrong']} "
            f"Unmitigated impact is estimated at **{imp['estimated_production_loss_units']} lost units**, "
            f"**{imp['estimated_downtime_hours']}h downtime**, and **${imp['estimated_cost_impact_usd']:,}** operational cost.\n\n"
            f"**Immediate Action ({top_rec.get('responsible_team', 'Operations')}):** {top_rec.get('action', 'Inspect immediately.')}\n\n"
            f"**Full Line Priority Ranking:**\n{lines_summary}"
        )
        return {
            "answer": answer,
            "cited_lines": [p["line_id"] for p in preds],
            "suggested_followups": [
                f"Why is {top['line_id']} showing a warning?",
                "What should the maintenance team do?",
                "What is the expected production impact?",
            ],
        }

    # 2. Why is machine/line showing a warning / root cause
    if any(k in ql for k in ["why", "warning", "root cause", "signal", "machine", "showing"]):
        p = target_pred
        tel = p["latest_telemetry"]
        rc = p["root_cause"]
        signals_md = "\n".join(f"- {s}" for s in rc["operational_signals"])
        factors_md = "\n".join(
            f"- **{f['label']}**: {f['current_value']}{f['unit']} (baseline {f['baseline']}{f['unit']}, status: {f['status']})"
            for f in p["contributing_factors"]
        )
        notes = rc.get("textual_issue_notes") or []
        notes_md = f"\n\n**Operator Issue Notes:** \"{notes[0]}\"" if notes else ""
        answer = (
            f"**Early Warning Diagnosis for {p['line_id']} ({p['line_meta'].get('machine_id', 'Machine')}):**\n"
            f"- **Predicted Disruption:** {p['disruption_type']} (**{p['risk_level']}**, {p['risk_probability']*100:.1f}% probability)\n"
            f"- **Temperature / Vibration:** {tel.get('machine_temp_c', 'N/A')}°C / {tel.get('vibration_mm_s', 'N/A')} mm/s\n\n"
            f"**Detected Signals:**\n{signals_md}\n\n"
            f"**Top Random Forest Model Drivers:**\n{factors_md}"
            f"{notes_md}\n\n"
            f"**If No Action Is Taken:** {rc['if_no_action']}"
        )
        return {
            "answer": answer,
            "cited_lines": [p["line_id"]],
            "suggested_followups": [
                "What should the maintenance team do?",
                f"What is the expected production impact for {p['line_id']}?",
                "How can the plant manager prevent production delays?",
            ],
        }

    # 3. Expected production impact / cost / loss
    if any(k in ql for k in ["impact", "loss", "cost", "downtime", "delay", "financial"]):
        if mentioned:
            p = mentioned
            imp = p["impact"]
            cb = imp["cost_breakdown"]
            answer = (
                f"**Projected Unmitigated Impact — {p['line_id']} ({p['disruption_type']}):**\n"
                f"- **Production Loss:** {imp['estimated_production_loss_units']} units\n"
                f"- **Expected Downtime:** {imp['estimated_downtime_hours']} hours\n"
                f"- **Delivery Delay Risk:** {imp['delivery_delay_risk_pct']}% (est. +{imp['estimated_delivery_delay_hours']}h delay on {p['line_meta'].get('active_order_id', 'active order')})\n"
                f"- **Operational Cost Impact:** ${imp['estimated_cost_impact_usd']:,} "
                f"(Downtime: ${cb['downtime_cost_usd']:,}, Scrap/Rework: ${cb['scrap_rework_cost_usd']:,}, Overtime/Expedite: ${cb['overtime_expedite_cost_usd']:,})\n\n"
                f"**Key Assumption:** {imp['assumptions'][0]} {imp['assumptions'][-1]}"
            )
            cited = [p["line_id"]]
        else:
            breakdown = "\n".join(
                f"- **{p['line_id']}** ({p['risk_level']}): {p['impact']['estimated_production_loss_units']} units | "
                f"{p['impact']['estimated_downtime_hours']}h downtime | "
                f"{p['impact']['delivery_delay_risk_pct']}% delay risk | "
                f"**${p['impact']['estimated_cost_impact_usd']:,}**"
                for p in preds
            )
            answer = (
                f"**Plant-Wide Projected Impact (If Unmitigated):**\n"
                f"- **Total Estimated Production Loss:** {total_loss_units:,} units\n"
                f"- **Total Potential Downtime:** {total_downtime_hrs:.1f} hours\n"
                f"- **Total Operational Cost Exposure:** **${total_cost_usd:,}**\n\n"
                f"**Impact Breakdown by Line:**\n{breakdown}\n\n"
                f"*Note: Estimates use simulated/operational baselines and reflect unmitigated impact before preventive action.*"
            )
            cited = [p["line_id"] for p in preds]
        return {
            "answer": answer,
            "cited_lines": cited,
            "suggested_followups": [
                "Which disruption should be addressed first?",
                "How can the plant manager prevent production delays?",
            ],
        }

    # 4. Maintenance team specific guidance
    if any(k in ql for k in ["maintenance", "technician", "engineer", "repair", "cooling", "bearing", "spindle"]):
        maint_items = []
        for p in preds:
            for rec in p["recommendations"]:
                if "maintenance" in rec["responsible_team"].lower() or "quality" in rec["responsible_team"].lower():
                    maint_items.append((p["line_id"], p["line_meta"].get("machine_id", ""), rec))
        if maint_items:
            items_md = "\n".join(
                f"- **[{rec['urgency']}] {lid} ({mid}):** {rec['action']}\n  *Trigger:* {rec['trigger_condition']}"
                for lid, mid, rec in maint_items
            )
            answer = (
                f"**Maintenance & Calibration Action Plan:**\n{items_md}\n\n"
                f"Prioritize **{maint_items[0][0]} ({maint_items[0][1]})** first to prevent unplanned spindle/mechanical stoppage."
            )
        else:
            answer = "No acute mechanical or thermal maintenance triggers are currently active. Continue routine preventive lubrication and sensor checks."
        return {
            "answer": answer,
            "cited_lines": [x[0] for x in maint_items] or [top["line_id"]],
            "suggested_followups": [
                "How can the plant manager prevent production delays?",
                "What alerts are currently active?",
            ],
        }

    # 5. Plant manager / prevent delays / recommendations
    if any(k in ql for k in ["manager", "prevent", "recommend", "action", "do next", "mitigat", "delay"]):
        plan_lines = []
        for idx, p in enumerate(preds[:3], start=1):
            if p["recommendations"]:
                rec = p["recommendations"][0]
                plan_lines.append(
                    f"{idx}. **{p['line_id']} ({p['risk_level']}, Priority {p['priority_score']}) — {rec['responsible_team']}:**\n"
                    f"   - Action: {rec['action']}\n"
                    f"   - Benefit: {rec['expected_benefit']}"
                )
        answer = (
            f"**Plant Manager Delay-Prevention Action Plan:**\n"
            + "\n".join(plan_lines)
            + f"\n\nExecuting the top interventions across **{', '.join(p['line_id'] for p in preds[:3])}** directly addresses "
            f"**${total_cost_usd:,}** in projected operational cost exposure and protects delivery SLAs."
        )
        return {
            "answer": answer,
            "cited_lines": [p["line_id"] for p in preds[:3]],
            "suggested_followups": [
                "What alerts are currently active?",
                "What is the material stockout status?",
            ],
        }

    # 6. Material / inventory / supply
    if any(k in ql for k in ["material", "stock", "inventory", "supply", "shortage", "vendor"]):
        mat_lines = "\n".join(
            f"- **{p['line_id']} ({p['latest_telemetry'].get('material_name', 'Material')}):** "
            f"{p['latest_telemetry'].get('material_stock_units', 0):.0f} / {p['latest_telemetry'].get('material_required_units', 0):.0f} units "
            f"(coverage {p['risk_indicators'] if isinstance(p['risk_indicators'], dict) else json.loads(p['risk_indicators_json']).get('stock_coverage_ratio', 1)*100:.0f}%, "
            f"delay {p['latest_telemetry'].get('material_delay_hours', 0):.1f}h)"
            for p in preds
        )
        answer = f"**Material Availability & Stockout Exposure:**\n{mat_lines}"
        return {
            "answer": answer,
            "cited_lines": [p["line_id"] for p in preds],
            "suggested_followups": ["Which disruption should be addressed first?", "How can the plant manager prevent production delays?"],
        }

    # 7. Quality / defect / workforce / alerts
    if any(k in ql for k in ["alert", "escalat", "status", "summary", "overview"]):
        if active_alerts:
            alerts_md = "\n".join(
                f"- **[{a['severity']}] {a['line_id']}** ({a['status']} | {a['escalation_status']}): {a['recommended_intervention']} *(Team: {a['responsible_team']})*"
                for a in active_alerts
            )
        else:
            alerts_md = "- No unresolved alerts at this time."
        answer = (
            f"**Live Plant Overview:**\n"
            f"- **Lines Monitored:** {len(preds)} | **Active/Open Alerts:** {len(active_alerts)}\n"
            f"- **Highest Risk Line:** {top['line_id']} ({top['risk_level']}, {top['risk_probability']*100:.1f}%)\n"
            f"- **Unmitigated Cost Exposure:** ${total_cost_usd:,}\n\n"
            f"**Active Escalations:**\n{alerts_md}"
        )
        return {
            "answer": answer,
            "cited_lines": [p["line_id"] for p in preds],
            "suggested_followups": [
                "Which production line has the highest disruption risk?",
                "What should the maintenance team do?",
            ],
        }

    # Default contextual summary grounded in live data
    answer = (
        f"Based on live PlantGuard AI telemetry across **{len(preds)} production lines**:\n"
        f"- **Top Priority Risk:** **{top['line_id']}** ({top['risk_level']}, Priority {top['priority_score']}/100) — "
        f"{top['disruption_type']} ({top['risk_probability']*100:.1f}% probability).\n"
        f"- **Root Signal:** {top['root_cause']['operational_signals'][0]}\n"
        f"- **Projected Plant Exposure:** {total_loss_units:,} units at risk, ${total_cost_usd:,} estimated cost impact.\n"
        f"- **Top Recommended Action:** {top['recommendations'][0]['action'] if top['recommendations'] else 'Monitor closely.'}\n\n"
        "Ask me about a specific line (e.g., *LINE-A* or *LINE-B*), maintenance tasks, financial impact, or material stockouts."
    )
    return {
        "answer": answer,
        "cited_lines": [top["line_id"]],
        "suggested_followups": [
            "Which production line has the highest disruption risk?",
            "Why is LINE-A showing a warning?",
            "What is the expected production impact?",
            "What should the maintenance team do?",
        ],
    }
