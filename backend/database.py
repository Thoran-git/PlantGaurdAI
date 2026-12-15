"""SQLite database schema and data access helpers for PlantGuard AI."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plantguard.db")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create all required SQLite tables if they do not exist."""
    with get_conn() as conn:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS production_lines (
                line_id TEXT PRIMARY KEY,
                line_name TEXT NOT NULL,
                plant_zone TEXT NOT NULL,
                machine_id TEXT NOT NULL,
                target_output INTEGER NOT NULL,
                actual_output INTEGER NOT NULL,
                unit_value_usd REAL NOT NULL,
                hourly_downtime_cost_usd REAL NOT NULL,
                status TEXT NOT NULL,
                active_order_id TEXT NOT NULL,
                delivery_deadline_hours REAL NOT NULL,
                order_priority TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS operational_telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                line_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                machine_id TEXT NOT NULL,
                machine_temp_c REAL NOT NULL,
                vibration_mm_s REAL NOT NULL,
                machine_status TEXT NOT NULL,
                downtime_minutes REAL NOT NULL,
                downtime_reason_raw TEXT,
                downtime_reason_norm TEXT,
                output_units INTEGER NOT NULL,
                target_units INTEGER NOT NULL,
                defect_rate_pct REAL NOT NULL,
                inspection_result TEXT NOT NULL,
                material_name TEXT NOT NULL,
                material_stock_units REAL NOT NULL,
                material_required_units REAL NOT NULL,
                material_delay_hours REAL NOT NULL,
                worker_available INTEGER NOT NULL,
                worker_required INTEGER NOT NULL,
                absenteeism_pct REAL NOT NULL,
                shift_name TEXT NOT NULL,
                demand_units INTEGER NOT NULL,
                order_priority TEXT NOT NULL,
                delivery_deadline_hours REAL NOT NULL,
                issue_note TEXT,
                is_synthetic INTEGER NOT NULL DEFAULT 1,
                batch_id TEXT NOT NULL DEFAULT 'seed'
            );

            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                line_id TEXT UNIQUE NOT NULL,
                predicted_at TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                risk_probability REAL NOT NULL,
                disruption_type TEXT NOT NULL,
                priority_score REAL NOT NULL,
                contributing_factors_json TEXT NOT NULL,
                explanation TEXT NOT NULL,
                root_cause_json TEXT NOT NULL,
                impact_json TEXT NOT NULL,
                recommendations_json TEXT NOT NULL,
                risk_indicators_json TEXT NOT NULL,
                is_synthetic INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_key TEXT UNIQUE NOT NULL,
                line_id TEXT NOT NULL,
                severity TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                disruption_type TEXT NOT NULL,
                recommended_intervention TEXT NOT NULL,
                responsible_team TEXT NOT NULL,
                escalation_status TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                created_at TEXT NOT NULL,
                acknowledged_at TEXT,
                resolved_at TEXT
            );

            CREATE TABLE IF NOT EXISTS uploaded_batches (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                rows_total INTEGER NOT NULL,
                rows_cleaned INTEGER NOT NULL,
                missing_values_imputed INTEGER NOT NULL,
                lines_affected TEXT NOT NULL,
                summary TEXT NOT NULL
            );
            """
        )


def clear_operational_data() -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM operational_telemetry")
        conn.execute("DELETE FROM predictions")
        conn.execute("DELETE FROM alerts")
        conn.execute("DELETE FROM production_lines")


def fetch_all(query: str, params: tuple = ()) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def fetch_one(query: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(query, params).fetchone()
        return dict(row) if row else None


def upsert_prediction(pred: Dict[str, Any]) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO predictions (
                line_id, predicted_at, risk_level, risk_probability, disruption_type,
                priority_score, contributing_factors_json, explanation,
                root_cause_json, impact_json, recommendations_json,
                risk_indicators_json, is_synthetic
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(line_id) DO UPDATE SET
                predicted_at=excluded.predicted_at,
                risk_level=excluded.risk_level,
                risk_probability=excluded.risk_probability,
                disruption_type=excluded.disruption_type,
                priority_score=excluded.priority_score,
                contributing_factors_json=excluded.contributing_factors_json,
                explanation=excluded.explanation,
                root_cause_json=excluded.root_cause_json,
                impact_json=excluded.impact_json,
                recommendations_json=excluded.recommendations_json,
                risk_indicators_json=excluded.risk_indicators_json,
                is_synthetic=excluded.is_synthetic
            """,
            (
                pred["line_id"],
                pred["predicted_at"],
                pred["risk_level"],
                pred["risk_probability"],
                pred["disruption_type"],
                pred["priority_score"],
                json.dumps(pred["contributing_factors"]),
                pred["explanation"],
                json.dumps(pred["root_cause"]),
                json.dumps(pred["impact"]),
                json.dumps(pred["recommendations"]),
                json.dumps(pred["risk_indicators"]),
                int(pred.get("is_synthetic", 1)),
            ),
        )


def sync_alert_for_line(alert: Dict[str, Any]) -> None:
    """Insert new alert or update active alert without overwriting Resolved/Acknowledged state unless severity escalates."""
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM alerts WHERE alert_key = ?", (alert["alert_key"],)
        ).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO alerts (
                    alert_key, line_id, severity, title, description, disruption_type,
                    recommended_intervention, responsible_team, escalation_status,
                    status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
                """,
                (
                    alert["alert_key"],
                    alert["line_id"],
                    alert["severity"],
                    alert["title"],
                    alert["description"],
                    alert["disruption_type"],
                    alert["recommended_intervention"],
                    alert["responsible_team"],
                    alert["escalation_status"],
                    utc_now_iso(),
                ),
            )
        else:
            if existing["status"] == "RESOLVED":
                # Re-open only if CRITICAL/HIGH re-occurs from a new upload
                if alert.get("force_reopen"):
                    conn.execute(
                        """
                        UPDATE alerts SET
                            severity=?, title=?, description=?, disruption_type=?,
                            recommended_intervention=?, responsible_team=?,
                            escalation_status=?, status='ACTIVE',
                            acknowledged_at=NULL, resolved_at=NULL, created_at=?
                        WHERE alert_key=?
                        """,
                        (
                            alert["severity"],
                            alert["title"],
                            alert["description"],
                            alert["disruption_type"],
                            alert["recommended_intervention"],
                            alert["responsible_team"],
                            alert["escalation_status"],
                            utc_now_iso(),
                            alert["alert_key"],
                        ),
                    )
            else:
                conn.execute(
                    """
                    UPDATE alerts SET
                        severity=?, title=?, description=?, disruption_type=?,
                        recommended_intervention=?, responsible_team=?,
                        escalation_status=?
                    WHERE alert_key=?
                    """,
                    (
                        alert["severity"],
                        alert["title"],
                        alert["description"],
                        alert["disruption_type"],
                        alert["recommended_intervention"],
                        alert["responsible_team"],
                        alert["escalation_status"],
                        alert["alert_key"],
                    ),
                )
