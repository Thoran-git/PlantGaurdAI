"""End-to-end verification tests for PlantGuard AI backend."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main
from data_pipeline import ingest_csv_bytes


def run_all_tests() -> None:
    main.init_db()
    main._ensure_seeded()

    # 1. Dashboard payload & prioritization ordering
    dash = main._assemble_dashboard_payload()
    assert len(dash["lines"]) == 4, f"Expected 4 lines, got {len(dash['lines'])}"
    scores = [r["priority_score"] for r in dash["prioritized_risks"]]
    assert scores == sorted(scores, reverse=True), f"Priority scores not sorted descending: {scores}"
    assert dash["kpis"]["overall_plant_risk"] in {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
    assert dash["model_info"]["severity_accuracy"] > 0.80

    # 2. Root cause, business impact & assumptions
    top = dash["prioritized_risks"][0]
    assert top["root_cause"]["what_could_go_wrong"]
    assert len(top["root_cause"]["operational_signals"]) >= 1
    assert top["root_cause"]["if_no_action"]
    assert len(top["impact"]["assumptions"]) >= 3
    assert top["impact"]["estimated_cost_impact_usd"] > 0

    # 3. Condition-based recommendations
    assert len(top["recommendations"]) >= 1
    assert top["recommendations"][0]["responsible_team"]

    # 4. What-if ML simulation
    sim_high = main.simulate_ml_prediction(
        main.WhatIfInput(machine_temp_c=97.0, vibration_mm_s=6.4, downtime_minutes=28.0, temp_trend_delta=14.0)
    )
    assert sim_high["prediction"]["risk_level"] in {"HIGH", "CRITICAL"}
    sim_low = main.simulate_ml_prediction(
        main.WhatIfInput(
            machine_temp_c=66.0,
            vibration_mm_s=1.5,
            downtime_minutes=0.0,
            defect_rate_pct=0.8,
            stock_coverage_ratio=1.3,
            material_delay_hours=0.0,
            staffing_coverage_ratio=1.0,
            absenteeism_pct=2.0,
            demand_to_target_ratio=0.95,
            delivery_deadline_hours=30.0,
            temp_trend_delta=0.0,
        )
    )
    assert sim_low["prediction"]["risk_level"] == "LOW"

    # 5. CSV Upload with missing values & timestamp normalization
    sample_csv_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "sample_data",
        "plant_telemetry_sample.csv",
    )
    with open(sample_csv_path, "rb") as f:
        csv_bytes = f.read()
    batch = ingest_csv_bytes(csv_bytes, "plant_telemetry_sample.csv", replace_existing=True)
    assert batch["rows_cleaned"] == 48
    assert batch["missing_values_imputed"] >= 3
    main.evaluate_all_lines(force_reopen_alerts=True)

    # 6. Alert Acknowledge / Escalate / Resolve workflow
    dash2 = main._assemble_dashboard_payload()
    assert len(dash2["alerts"]) >= 1
    alert_id = dash2["alerts"][0]["id"]
    ack_res = main.acknowledge_alert(alert_id)["alert"]
    assert ack_res["status"] == "ACKNOWLEDGED"
    esc_res = main.escalate_alert(alert_id)["alert"]
    assert esc_res["escalation_status"] == "ESCALATED_PLANT_MANAGER"
    res_res = main.resolve_alert(alert_id)["alert"]
    assert res_res["status"] == "RESOLVED"

    # 7. Natural Language Assistant grounded checks
    for q in [
        "Which production line has the highest disruption risk?",
        "Why is LINE-A showing a warning?",
        "What is the expected production impact?",
        "What should the maintenance team do?",
        "How can the plant manager prevent production delays?",
    ]:
        ans = main.answer_question(q)
        assert len(ans["answer"]) > 60
        assert len(ans["cited_lines"]) >= 1

    # 8. Reset back to clean baseline so alerts start ACTIVE for UI demo
    main.load_scenario("baseline")
    print("ALL_E2E_TESTS_PASSED")


if __name__ == "__main__":
    run_all_tests()
