"""Data generation, preprocessing, normalization, and risk-indicator engineering."""

from __future__ import annotations

import io
import math
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from database import get_conn, utc_now_iso

# Canonical production lines metadata (used for defaults and new CSV lines)
DEFAULT_LINES: Dict[str, Dict[str, Any]] = {
    "LINE-A": {
        "line_name": "Line A - Precision CNC Machining",
        "plant_zone": "Bay 1 - Machining",
        "machine_id": "CNC-A104",
        "target_output": 480,
        "unit_value_usd": 145.0,
        "hourly_downtime_cost_usd": 4200.0,
        "active_order_id": "ORD-8841 (Auto Tier-1)",
        "delivery_deadline_hours": 10.0,
        "order_priority": "CRITICAL",
        "material_name": "Titanium Billet Alloy-6",
    },
    "LINE-B": {
        "line_name": "Line B - Automated Assembly & Welding",
        "plant_zone": "Bay 2 - Assembly",
        "machine_id": "WLD-B209",
        "target_output": 620,
        "unit_value_usd": 110.0,
        "hourly_downtime_cost_usd": 3600.0,
        "active_order_id": "ORD-8854 (EV Powertrain)",
        "delivery_deadline_hours": 14.0,
        "order_priority": "HIGH",
        "material_name": "HV Busbar Copper Pack",
    },
    "LINE-C": {
        "line_name": "Line C - Surface Coating & Packaging",
        "plant_zone": "Bay 3 - Finishing",
        "machine_id": "PKG-C312",
        "target_output": 900,
        "unit_value_usd": 58.0,
        "hourly_downtime_cost_usd": 2100.0,
        "active_order_id": "ORD-8860 (Industrial OEM)",
        "delivery_deadline_hours": 24.0,
        "order_priority": "MEDIUM",
        "material_name": "Polymer Sealant Resin",
    },
    "LINE-D": {
        "line_name": "Line D - Electronics PCB & Calibration",
        "plant_zone": "Bay 4 - Cleanroom",
        "machine_id": "SMT-D401",
        "target_output": 540,
        "unit_value_usd": 165.0,
        "hourly_downtime_cost_usd": 3900.0,
        "active_order_id": "ORD-8872 (Grid Telemetry)",
        "delivery_deadline_hours": 36.0,
        "order_priority": "LOW",
        "material_name": "Controller IC Module",
    },
}

DOWNTIME_REASON_RULES: List[Tuple[List[str], str]] = [
    (["temp", "heat", "cool", "thermal", "spindle", "overheat", "chill"], "Thermal / Cooling Fault"),
    (["vibrat", "bearing", "motor", "align", "jam", "mech", "axis"], "Mechanical / Bearing Wear"),
    (["mat", "stock", "supply", "short", "part", "wait", "vendor", "resin", "billet"], "Material Shortage"),
    (["qual", "defect", "scrap", "calibrat", "spec", "inspect", "coat", "solder"], "Quality Deviation"),
    (["work", "shift", "absent", "operator", "staff", "crew", "sick"], "Workforce Constraint"),
    (["demand", "rush", "order", "changeover", "retool", "schedule"], "Demand / Changeover"),
]


def normalize_timestamp(ts: Any) -> str:
    """Parse varied timestamp formats and normalize to ISO-8601 UTC."""
    if ts is None or (isinstance(ts, float) and math.isnan(ts)) or str(ts).strip() == "":
        return utc_now_iso()
    raw = str(ts).strip()
    try:
        parsed = pd.to_datetime(raw, utc=True, errors="coerce")
        if pd.isna(parsed):
            return utc_now_iso()
        return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return utc_now_iso()


def normalize_downtime_reason(raw_reason: Any, issue_note: Any = "") -> str:
    """Map noisy raw downtime reasons and textual notes into canonical categories."""
    combined = f"{'' if pd.isna(raw_reason) else raw_reason} {'' if pd.isna(issue_note) else issue_note}".lower().strip()
    if not combined or combined in {"none", "na", "n/a", "normal", "ok", "-"}:
        return "None"
    for keywords, canonical in DOWNTIME_REASON_RULES:
        if any(kw in combined for kw in keywords):
            return canonical
    return "Unscheduled Micro-Stop"


def compute_risk_indicators(row: Dict[str, Any]) -> Dict[str, float]:
    """Derive engineered operational risk indicators from raw telemetry."""
    temp = float(row["machine_temp_c"])
    vib = float(row["vibration_mm_s"])
    stock = float(row["material_stock_units"])
    req = max(float(row["material_required_units"]), 1.0)
    mat_delay = float(row["material_delay_hours"])
    defect = float(row["defect_rate_pct"])
    w_avail = float(row["worker_available"])
    w_req = max(float(row["worker_required"]), 1.0)
    absent = float(row["absenteeism_pct"])
    demand = float(row["demand_units"])
    target = max(float(row["target_units"]), 1.0)
    downtime = float(row["downtime_minutes"])

    thermal_stress = max(0.0, min(1.0, (temp - 65.0) / 35.0))
    vibration_anomaly = max(0.0, min(1.0, (vib - 2.2) / 5.5))
    stock_ratio = stock / req
    material_shortage_idx = max(0.0, min(1.0, (1.05 - stock_ratio) * 1.4 + (mat_delay / 12.0) * 0.45))
    quality_dev_idx = max(0.0, min(1.0, (defect - 1.2) / 7.0))
    workforce_deficit_idx = max(0.0, min(1.0, (1.0 - (w_avail / w_req)) * 1.5 + (absent / 35.0) * 0.4))
    demand_pressure_idx = max(0.0, min(1.0, ((demand / target) - 0.9) / 0.55))
    downtime_idx = max(0.0, min(1.0, downtime / 45.0))

    return {
        "thermal_stress_index": round(thermal_stress, 3),
        "vibration_anomaly_index": round(vibration_anomaly, 3),
        "material_shortage_index": round(material_shortage_idx, 3),
        "quality_deviation_index": round(quality_dev_idx, 3),
        "workforce_deficit_index": round(workforce_deficit_idx, 3),
        "demand_pressure_index": round(demand_pressure_idx, 3),
        "downtime_intensity_index": round(downtime_idx, 3),
        "stock_coverage_ratio": round(stock_ratio, 3),
        "staffing_coverage_ratio": round(w_avail / w_req, 3),
        "demand_to_target_ratio": round(demand / target, 3),
    }


def preprocess_dataframe(df: pd.DataFrame, is_synthetic: int = 1, batch_id: str = "seed") -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Clean, impute missing values, normalize timestamps and downtime reasons,
    and engineer risk indicators for a raw telemetry DataFrame.
    """
    df = df.copy()
    rows_total = len(df)

    # Standardize column names
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # Ensure required columns exist with sensible defaults before imputation
    defaults: Dict[str, Any] = {
        "line_id": "LINE-A",
        "timestamp": utc_now_iso(),
        "machine_id": "MCH-001",
        "machine_temp_c": 72.0,
        "vibration_mm_s": 2.4,
        "machine_status": "RUNNING",
        "downtime_minutes": 0.0,
        "downtime_reason_raw": "None",
        "output_units": 40,
        "target_units": 45,
        "defect_rate_pct": 1.5,
        "inspection_result": "PASS",
        "material_name": "Standard Alloy",
        "material_stock_units": 500.0,
        "material_required_units": 450.0,
        "material_delay_hours": 0.0,
        "worker_available": 10,
        "worker_required": 10,
        "absenteeism_pct": 4.0,
        "shift_name": "Shift-1 (Morning)",
        "demand_units": 450,
        "order_priority": "MEDIUM",
        "delivery_deadline_hours": 18.0,
        "issue_note": "",
    }

    for col, val in defaults.items():
        if col not in df.columns:
            df[col] = val

    numeric_cols = [
        "machine_temp_c",
        "vibration_mm_s",
        "downtime_minutes",
        "output_units",
        "target_units",
        "defect_rate_pct",
        "material_stock_units",
        "material_required_units",
        "material_delay_hours",
        "worker_available",
        "worker_required",
        "absenteeism_pct",
        "demand_units",
        "delivery_deadline_hours",
    ]

    missing_imputed = 0
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        na_count = int(df[col].isna().sum())
        if na_count > 0:
            missing_imputed += na_count
            median_val = df[col].median()
            fill_val = float(defaults[col]) if pd.isna(median_val) else float(median_val)
            df[col] = df[col].fillna(fill_val)

    cat_cols = ["line_id", "machine_id", "machine_status", "inspection_result", "material_name", "shift_name", "order_priority"]
    for col in cat_cols:
        na_count = int(df[col].isna().sum())
        if na_count > 0:
            missing_imputed += na_count
            mode_series = df[col].dropna().mode()
            fill_val = str(defaults[col]) if mode_series.empty else str(mode_series.iloc[0])
            df[col] = df[col].fillna(fill_val)
        df[col] = df[col].astype(str).str.strip()

    # Fill text columns cleanly without counting optional empty issue notes as errors
    df["downtime_reason_raw"] = df["downtime_reason_raw"].fillna("None").astype(str).str.strip()
    df["issue_note"] = df["issue_note"].fillna("").astype(str).str.strip()
    df["line_id"] = df["line_id"].str.upper()

    # Normalize timestamps & downtime reasons
    df["timestamp"] = df["timestamp"].apply(normalize_timestamp)
    df["downtime_reason_norm"] = [
        normalize_downtime_reason(r, n) for r, n in zip(df["downtime_reason_raw"], df["issue_note"])
    ]

    # Clamp bounds
    df["output_units"] = df["output_units"].round().astype(int).clip(lower=0)
    df["target_units"] = df["target_units"].round().astype(int).clip(lower=1)
    df["worker_available"] = df["worker_available"].round().astype(int).clip(lower=0)
    df["worker_required"] = df["worker_required"].round().astype(int).clip(lower=1)
    df["demand_units"] = df["demand_units"].round().astype(int).clip(lower=1)
    df["downtime_minutes"] = df["downtime_minutes"].clip(lower=0.0)
    df["defect_rate_pct"] = df["defect_rate_pct"].clip(lower=0.0, upper=100.0)
    df["absenteeism_pct"] = df["absenteeism_pct"].clip(lower=0.0, upper=100.0)
    df["is_synthetic"] = int(is_synthetic)
    df["batch_id"] = batch_id

    stats = {
        "rows_total": rows_total,
        "rows_cleaned": len(df),
        "missing_values_imputed": missing_imputed,
        "lines_affected": sorted(df["line_id"].unique().tolist()),
    }
    return df, stats


def generate_synthetic_plant_dataset(scenario: str = "baseline") -> pd.DataFrame:
    """
    Generate realistic 12-hour time-series operational data across 4 production lines.
    scenario='baseline': realistic mix (LINE-A Critical/High thermal+vib, LINE-B High material+demand, LINE-C Medium quality+workforce, LINE-D Healthy).
    scenario='surge': escalated plant-wide stress scenario for live demo simulation.
    """
    rng = np.random.default_rng(42 if scenario == "baseline" else int(datetime.now().timestamp()) % 100000)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    hours = 12
    records: List[Dict[str, Any]] = []

    for h_idx in range(hours):
        ts = (now - timedelta(hours=(hours - 1 - h_idx))).strftime("%Y-%m-%dT%H:%M:%SZ")
        progress = h_idx / max(hours - 1, 1)  # 0.0 -> 1.0 shows early warning build-up!
        shift_name = "Shift-1 (Morning)" if h_idx < 6 else "Shift-2 (Afternoon)"

        for line_id, meta in DEFAULT_LINES.items():
            hourly_target = int(meta["target_output"] / 12)

            if line_id == "LINE-A":
                # Progressive spindle overheating & bearing vibration build-up
                temp = 74.0 + progress * 22.5 + float(rng.normal(0, 1.1))
                vib = 2.6 + progress * 4.2 + float(rng.normal(0, 0.25))
                if scenario == "surge":
                    temp += 4.5
                    vib += 1.0
                downtime = max(0.0, 2.0 + progress * 26.0 + float(rng.normal(0, 2.0)))
                status = "WARNING" if progress < 0.7 else ("CRITICAL_WARN" if temp > 92 else "DEGRADED")
                raw_reason = "Spindle thermal trip" if progress > 0.45 else "Minor cooling lag"
                defect = 1.6 + progress * 2.1 + float(rng.normal(0, 0.2))
                insp = "FAIL" if defect > 3.2 else "PASS"
                stock = 490.0 - progress * 55.0
                req = 480.0
                mat_delay = 0.5
                w_req, w_avail, absent = 12, 11, 8.3
                demand = int(meta["target_output"] * 1.12)
                note = (
                    "Operator reported rising spindle bearing whine and coolant pressure drop on CNC-A104."
                    if h_idx >= hours - 3
                    else "Routine CNC coolant check logged."
                )

            elif line_id == "LINE-B":
                # Material replenishment delay + high EV powertrain demand pressure
                temp = 70.5 + float(rng.normal(0, 1.5))
                vib = 2.2 + float(rng.normal(0, 0.2))
                stock = 650.0 - progress * 390.0
                req = 620.0
                mat_delay = 1.5 + progress * 7.5
                if scenario == "surge":
                    stock -= 80.0
                    mat_delay += 3.0
                downtime = max(0.0, 1.0 + (18.0 if progress > 0.6 else 2.0) + float(rng.normal(0, 1.5)))
                status = "DEGRADED" if progress > 0.55 else "RUNNING"
                raw_reason = "Waiting on HV copper busbar vendor" if progress > 0.5 else "None"
                defect = 1.3 + float(rng.normal(0, 0.2))
                insp = "PASS"
                w_req, w_avail, absent = 14, 13, 7.1
                demand = int(meta["target_output"] * (1.28 if scenario == "baseline" else 1.38))
                note = (
                    "Inbound copper busbar shipment delayed at port; buffer stock below 4-hour threshold."
                    if h_idx >= hours - 3
                    else "High priority EV powertrain order expedited."
                )

            elif line_id == "LINE-C":
                # Quality deviation (surface coating defects) + shift absenteeism
                temp = 73.0 + progress * 6.0 + float(rng.normal(0, 1.0))
                vib = 2.4 + progress * 0.9 + float(rng.normal(0, 0.2))
                defect = 1.8 + progress * 4.4 + float(rng.normal(0, 0.35))
                if scenario == "surge":
                    defect += 1.8
                insp = "FAIL" if defect > 4.0 else ("REWORK" if defect > 2.8 else "PASS")
                downtime = max(0.0, 3.0 + progress * 12.0 + float(rng.normal(0, 1.5)))
                status = "WARNING" if defect > 4.2 else "RUNNING"
                raw_reason = "Nozzle recalibration & rework" if defect > 3.5 else "None"
                stock = 940.0
                req = 900.0
                mat_delay = 0.0
                w_req = 10
                w_avail = 7 if h_idx >= 6 else 9
                absent = 30.0 if h_idx >= 6 else 10.0
                demand = int(meta["target_output"] * 1.04)
                note = (
                    "Coating thickness out of tolerance on Shift-2; 3 operators absent causing inspection backlog."
                    if h_idx >= hours - 3
                    else "Coating viscosity check within range."
                )

            else:  # LINE-D
                temp = 66.0 + float(rng.normal(0, 1.2))
                vib = 1.6 + float(rng.normal(0, 0.15))
                downtime = max(0.0, float(rng.normal(1.2, 0.8)))
                status = "RUNNING"
                raw_reason = "None"
                defect = max(0.3, 0.8 + float(rng.normal(0, 0.15)))
                insp = "PASS"
                stock = 680.0
                req = 540.0
                mat_delay = 0.0
                w_req, w_avail, absent = 10, 10, 0.0
                demand = int(meta["target_output"] * 0.95)
                if scenario == "surge":
                    temp += 9.0
                    defect += 1.6
                    w_avail = 8
                    absent = 20.0
                note = "Automated SMT calibration nominal."

            actual_hourly = max(0, int(hourly_target * max(0.35, 1.0 - downtime / 60.0) - (defect * 0.3)))

            records.append(
                {
                    "line_id": line_id,
                    "timestamp": ts,
                    "machine_id": meta["machine_id"],
                    "machine_temp_c": round(temp, 2),
                    "vibration_mm_s": round(vib, 2),
                    "machine_status": status,
                    "downtime_minutes": round(downtime, 1),
                    "downtime_reason_raw": raw_reason,
                    "output_units": actual_hourly,
                    "target_units": hourly_target,
                    "defect_rate_pct": round(defect, 2),
                    "inspection_result": insp,
                    "material_name": meta["material_name"],
                    "material_stock_units": round(max(0.0, stock), 1),
                    "material_required_units": req,
                    "material_delay_hours": round(mat_delay, 1),
                    "worker_available": w_avail,
                    "worker_required": w_req,
                    "absenteeism_pct": round(absent, 1),
                    "shift_name": shift_name,
                    "demand_units": demand,
                    "order_priority": meta["order_priority"],
                    "delivery_deadline_hours": meta["delivery_deadline_hours"],
                    "issue_note": note,
                }
            )

    return pd.DataFrame(records)


def save_telemetry_to_db(df: pd.DataFrame, replace_existing: bool = True) -> None:
    """Persist cleaned telemetry DataFrame and rebuild grouped production_lines summary."""
    with get_conn() as conn:
        if replace_existing:
            conn.execute("DELETE FROM operational_telemetry")
            conn.execute("DELETE FROM production_lines")

        rows = df.to_dict(orient="records")
        conn.executemany(
            """
            INSERT INTO operational_telemetry (
                line_id, timestamp, machine_id, machine_temp_c, vibration_mm_s,
                machine_status, downtime_minutes, downtime_reason_raw, downtime_reason_norm,
                output_units, target_units, defect_rate_pct, inspection_result,
                material_name, material_stock_units, material_required_units, material_delay_hours,
                worker_available, worker_required, absenteeism_pct, shift_name,
                demand_units, order_priority, delivery_deadline_hours, issue_note,
                is_synthetic, batch_id
            ) VALUES (
                :line_id, :timestamp, :machine_id, :machine_temp_c, :vibration_mm_s,
                :machine_status, :downtime_minutes, :downtime_reason_raw, :downtime_reason_norm,
                :output_units, :target_units, :defect_rate_pct, :inspection_result,
                :material_name, :material_stock_units, :material_required_units, :material_delay_hours,
                :worker_available, :worker_required, :absenteeism_pct, :shift_name,
                :demand_units, :order_priority, :delivery_deadline_hours, :issue_note,
                :is_synthetic, :batch_id
            )
            """,
            rows,
        )

        # Group by production line using ALL telemetry currently stored
        all_rows = pd.read_sql_query("SELECT * FROM operational_telemetry", conn)
        conn.execute("DELETE FROM production_lines")

        for line_id, grp in all_rows.groupby("line_id"):
            grp_sorted = grp.sort_values("timestamp")
            latest = grp_sorted.iloc[-1]
            meta = DEFAULT_LINES.get(
                str(line_id),
                {
                    "line_name": f"{line_id} - Production Unit",
                    "plant_zone": "General Floor",
                    "machine_id": str(latest["machine_id"]),
                    "target_output": int(grp_sorted["target_units"].sum()),
                    "unit_value_usd": 120.0,
                    "hourly_downtime_cost_usd": 3000.0,
                    "active_order_id": f"ORD-{line_id}",
                    "delivery_deadline_hours": float(latest["delivery_deadline_hours"]),
                    "order_priority": str(latest["order_priority"]),
                },
            )
            actual_total = int(grp_sorted["output_units"].sum())
            target_total = max(int(grp_sorted["target_units"].sum()), 1)

            conn.execute(
                """
                INSERT INTO production_lines (
                    line_id, line_name, plant_zone, machine_id, target_output, actual_output,
                    unit_value_usd, hourly_downtime_cost_usd, status, active_order_id,
                    delivery_deadline_hours, order_priority
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(line_id),
                    meta["line_name"],
                    meta["plant_zone"],
                    str(latest["machine_id"]),
                    target_total,
                    actual_total,
                    float(meta["unit_value_usd"]),
                    float(meta["hourly_downtime_cost_usd"]),
                    str(latest["machine_status"]),
                    meta["active_order_id"],
                    float(latest["delivery_deadline_hours"]),
                    str(latest["order_priority"]),
                ),
            )


def ingest_csv_bytes(raw_bytes: bytes, filename: str, replace_existing: bool = True) -> Dict[str, Any]:
    """Read uploaded CSV bytes, preprocess, store in SQLite, and log batch metadata."""
    df_raw = pd.read_csv(io.BytesIO(raw_bytes))
    if df_raw.empty:
        raise ValueError("Uploaded CSV contains no rows.")

    batch_id = f"batch-{uuid.uuid4().hex[:8]}"
    df_clean, stats = preprocess_dataframe(df_raw, is_synthetic=0, batch_id=batch_id)
    save_telemetry_to_db(df_clean, replace_existing=replace_existing)

    summary = (
        f"Ingested {stats['rows_cleaned']} rows across {len(stats['lines_affected'])} production lines; "
        f"imputed {stats['missing_values_imputed']} missing values and normalized timestamps/downtime codes."
    )
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO uploaded_batches (
                id, filename, uploaded_at, rows_total, rows_cleaned,
                missing_values_imputed, lines_affected, summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                filename,
                utc_now_iso(),
                stats["rows_total"],
                stats["rows_cleaned"],
                stats["missing_values_imputed"],
                ", ".join(stats["lines_affected"]),
                summary,
            ),
        )

    return {"batch_id": batch_id, "filename": filename, "summary": summary, **stats}
