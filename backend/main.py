"""FastAPI backend for PlantGuard AI — Production Disruption Early Warning System."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, List

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from assistant import answer_question
from data_pipeline import (
    generate_synthetic_plant_dataset,
    ingest_csv_bytes,
    preprocess_dataframe,
    save_telemetry_to_db,
)
from database import clear_operational_data, fetch_all, fetch_one, get_conn, init_db, utc_now_iso
from ml_engine import ml_engine
from risk_engine import evaluate_all_lines


def _ensure_seeded() -> None:
    """Seed SQLite with baseline synthetic manufacturing dataset if empty."""
    existing = fetch_all("SELECT line_id FROM production_lines LIMIT 1")
    if not existing:
        df_raw = generate_synthetic_plant_dataset("baseline")
        df_clean, _ = preprocess_dataframe(df_raw, is_synthetic=1, batch_id="seed-baseline")
        save_telemetry_to_db(df_clean, replace_existing=True)
        evaluate_all_lines(force_reopen_alerts=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    _ensure_seeded()
    yield


app = FastAPI(
    title="PlantGuard AI API",
    description="AI-Enabled Production Disruption Early Warning System (TCS Technology Day Manufacturing PS-1)",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class WhatIfInput(BaseModel):
    machine_temp_c: float = Field(88.0, ge=20.0, le=160.0)
    vibration_mm_s: float = Field(4.5, ge=0.1, le=20.0)
    downtime_minutes: float = Field(14.0, ge=0.0, le=60.0)
    defect_rate_pct: float = Field(2.4, ge=0.0, le=50.0)
    stock_coverage_ratio: float = Field(0.95, ge=0.05, le=3.0)
    material_delay_hours: float = Field(2.0, ge=0.0, le=72.0)
    staffing_coverage_ratio: float = Field(0.92, ge=0.2, le=1.5)
    absenteeism_pct: float = Field(8.0, ge=0.0, le=80.0)
    demand_to_target_ratio: float = Field(1.12, ge=0.4, le=2.5)
    delivery_deadline_hours: float = Field(12.0, ge=1.0, le=120.0)
    temp_trend_delta: float = Field(8.5, ge=-10.0, le=40.0)


class AssistantQuery(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)


def _assemble_dashboard_payload() -> Dict[str, Any]:
    lines = fetch_all("SELECT * FROM production_lines ORDER BY line_id")
    preds_raw = fetch_all("SELECT * FROM predictions ORDER BY priority_score DESC")
    alerts = fetch_all(
        """
        SELECT * FROM alerts
        ORDER BY
            CASE status WHEN 'ACTIVE' THEN 0 WHEN 'ACKNOWLEDGED' THEN 1 ELSE 2 END,
            CASE severity WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END,
            created_at DESC
        """
    )
    telemetry = fetch_all("SELECT * FROM operational_telemetry ORDER BY timestamp ASC, line_id ASC")
    batches = fetch_all("SELECT * FROM uploaded_batches ORDER BY uploaded_at DESC LIMIT 10")

    # Map latest telemetry per line
    latest_tel_map: Dict[str, Dict[str, Any]] = {}
    for row in telemetry:
        latest_tel_map[row["line_id"]] = row

    pred_map: Dict[str, Dict[str, Any]] = {}
    prioritized_risks: List[Dict[str, Any]] = []
    line_meta_map = {l["line_id"]: l for l in lines}

    for p in preds_raw:
        lid = p["line_id"]
        parsed = {
            "line_id": lid,
            "line_name": line_meta_map.get(lid, {}).get("line_name", lid),
            "machine_id": line_meta_map.get(lid, {}).get("machine_id", "MCH"),
            "predicted_at": p["predicted_at"],
            "risk_level": p["risk_level"],
            "risk_probability": p["risk_probability"],
            "disruption_type": p["disruption_type"],
            "priority_score": p["priority_score"],
            "contributing_factors": json.loads(p["contributing_factors_json"]),
            "explanation": p["explanation"],
            "root_cause": json.loads(p["root_cause_json"]),
            "impact": json.loads(p["impact_json"]),
            "recommendations": json.loads(p["recommendations_json"]),
            "risk_indicators": json.loads(p["risk_indicators_json"]),
            "is_synthetic": bool(p["is_synthetic"]),
        }
        pred_map[lid] = parsed
        prioritized_risks.append(parsed)

    enriched_lines: List[Dict[str, Any]] = []
    for l in lines:
        lid = l["line_id"]
        latest = latest_tel_map.get(lid, {})
        pred = pred_map.get(lid, {})
        # Compute aggregated downtime for this line
        line_tel = [t for t in telemetry if t["line_id"] == lid]
        total_dt = round(sum(float(t["downtime_minutes"]) for t in line_tel), 1)
        avg_defect = round(
            sum(float(t["defect_rate_pct"]) for t in line_tel) / max(len(line_tel), 1), 2
        )
        enriched_lines.append(
            {
                **l,
                "total_downtime_minutes": total_dt,
                "avg_defect_rate_pct": avg_defect,
                "latest_telemetry": latest,
                "prediction": pred,
            }
        )

    total_output = sum(int(l["actual_output"]) for l in lines)
    total_target = max(sum(int(l["target_output"]) for l in lines), 1)
    attainment_pct = round((total_output / total_target) * 100.0, 1)

    severity_rank = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
    highest_sev = "LOW"
    for p in prioritized_risks:
        if severity_rank.get(p["risk_level"], 0) > severity_rank.get(highest_sev, 0):
            highest_sev = p["risk_level"]

    active_disruptions = sum(1 for p in prioritized_risks if p["risk_level"] != "LOW")
    open_alerts = sum(1 for a in alerts if a["status"] != "RESOLVED")
    high_priority_alerts = sum(
        1 for a in alerts if a["status"] != "RESOLVED" and a["severity"] in {"CRITICAL", "HIGH"}
    )
    total_cost_exposure = sum(
        int(p["impact"]["estimated_cost_impact_usd"]) for p in prioritized_risks
    )
    total_units_at_risk = sum(
        int(p["impact"]["estimated_production_loss_units"]) for p in prioritized_risks
    )

    is_synthetic = all(bool(t["is_synthetic"]) for t in telemetry) if telemetry else True

    # Build time-series grouped by timestamp for multi-line charts
    ts_buckets: Dict[str, Dict[str, Any]] = {}
    for row in telemetry:
        ts = row["timestamp"]
        short_label = ts[11:16] + "Z" if len(ts) >= 16 else ts
        bucket = ts_buckets.setdefault(ts, {"timestamp": ts, "time_label": short_label})
        lid = row["line_id"]
        bucket[f"{lid}_temp"] = row["machine_temp_c"]
        bucket[f"{lid}_vib"] = row["vibration_mm_s"]
        bucket[f"{lid}_defect"] = row["defect_rate_pct"]
        bucket[f"{lid}_output"] = row["output_units"]
        bucket[f"{lid}_target"] = row["target_units"]
        bucket[f"{lid}_stock"] = row["material_stock_units"]
        bucket[f"{lid}_downtime"] = row["downtime_minutes"]

    telemetry_series = [ts_buckets[k] for k in sorted(ts_buckets.keys())]

    # Aggregate downtime reasons across plant
    reason_counts: Dict[str, float] = {}
    for row in telemetry:
        reason = row.get("downtime_reason_norm") or "None"
        if reason != "None" and float(row["downtime_minutes"]) > 0:
            reason_counts[reason] = round(reason_counts.get(reason, 0.0) + float(row["downtime_minutes"]), 1)

    downtime_by_reason = [
        {"reason": k, "minutes": v}
        for k, v in sorted(reason_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    return {
        "kpis": {
            "total_production_output": total_output,
            "production_target": total_target,
            "target_attainment_pct": attainment_pct,
            "overall_plant_risk": highest_sev,
            "active_disruptions": active_disruptions,
            "open_alerts": open_alerts,
            "high_priority_alerts": high_priority_alerts,
            "total_cost_exposure_usd": total_cost_exposure,
            "total_units_at_risk": total_units_at_risk,
            "lines_monitored": len(lines),
            "is_synthetic_data": is_synthetic,
        },
        "lines": enriched_lines,
        "prioritized_risks": prioritized_risks,
        "telemetry_series": telemetry_series,
        "downtime_by_reason": downtime_by_reason,
        "alerts": alerts,
        "model_info": ml_engine.metadata,
        "upload_batches": batches,
    }


@app.get("/api/health")
def health_check() -> Dict[str, str]:
    return {"status": "ok", "service": "PlantGuard AI", "timestamp": utc_now_iso()}


@app.get("/api/dashboard")
def get_dashboard() -> Dict[str, Any]:
    return _assemble_dashboard_payload()


@app.post("/api/predict/simulate")
def simulate_ml_prediction(payload: WhatIfInput) -> Dict[str, Any]:
    """Run live Scikit-learn Random Forest inference on user-supplied operational parameters."""
    features = payload.model_dump()
    result = ml_engine.predict(features)
    return {
        "input_features": features,
        "prediction": result,
        "is_synthetic_simulation": True,
        "note": "Live inference computed by trained Scikit-learn RandomForestClassifier (not a validated factory forecast).",
    }


@app.post("/api/upload-csv")
async def upload_csv(
    file: UploadFile = File(...),
    replace_existing: bool = Query(True, description="Replace current telemetry with uploaded CSV dataset"),
) -> Dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a valid .csv file.")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    try:
        batch_info = ingest_csv_bytes(raw, file.filename, replace_existing=replace_existing)
        evaluate_all_lines(force_reopen_alerts=True)
        dashboard = _assemble_dashboard_payload()
        return {"batch": batch_info, "dashboard": dashboard}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"CSV processing failed: {exc}") from exc


@app.post("/api/data/load-scenario")
def load_scenario(scenario: str = Query("baseline", pattern="^(baseline|surge)$")) -> Dict[str, Any]:
    """Load baseline or disruption-surge synthetic dataset and re-run ML + prioritization."""
    clear_operational_data()
    df_raw = generate_synthetic_plant_dataset(scenario)
    df_clean, stats = preprocess_dataframe(df_raw, is_synthetic=1, batch_id=f"seed-{scenario}")
    save_telemetry_to_db(df_clean, replace_existing=True)
    evaluate_all_lines(force_reopen_alerts=True)
    return {
        "scenario": scenario,
        "preprocessing_stats": stats,
        "dashboard": _assemble_dashboard_payload(),
    }


@app.post("/api/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int) -> Dict[str, Any]:
    alert = fetch_one("SELECT * FROM alerts WHERE id = ?", (alert_id,))
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE alerts
            SET status = 'ACKNOWLEDGED',
                acknowledged_at = ?,
                escalation_status = CASE
                    WHEN escalation_status = 'TEAM_ASSIGNED' THEN 'ACKNOWLEDGED_BY_TEAM'
                    ELSE escalation_status || '_ACK'
                END
            WHERE id = ?
            """,
            (utc_now_iso(), alert_id),
        )
    return {"alert": fetch_one("SELECT * FROM alerts WHERE id = ?", (alert_id,))}


@app.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int) -> Dict[str, Any]:
    alert = fetch_one("SELECT * FROM alerts WHERE id = ?", (alert_id,))
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE alerts
            SET status = 'RESOLVED',
                acknowledged_at = COALESCE(acknowledged_at, ?),
                resolved_at = ?,
                escalation_status = 'CLOSED_MITIGATED'
            WHERE id = ?
            """,
            (now, now, alert_id),
        )
    return {"alert": fetch_one("SELECT * FROM alerts WHERE id = ?", (alert_id,))}


@app.post("/api/alerts/{alert_id}/escalate")
def escalate_alert(alert_id: int) -> Dict[str, Any]:
    alert = fetch_one("SELECT * FROM alerts WHERE id = ?", (alert_id,))
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE alerts
            SET escalation_status = 'ESCALATED_PLANT_MANAGER',
                severity = CASE WHEN severity = 'MEDIUM' THEN 'HIGH' ELSE severity END
            WHERE id = ?
            """,
            (alert_id,),
        )
    return {"alert": fetch_one("SELECT * FROM alerts WHERE id = ?", (alert_id,))}


@app.post("/api/assistant/chat")
def assistant_chat(payload: AssistantQuery) -> Dict[str, Any]:
    return answer_question(payload.question)


# Serve built React SPA in single-service deployments (Render, Railway, Docker)
_FRONTEND_DIST = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist"
)
if os.path.isdir(_FRONTEND_DIST):
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")
