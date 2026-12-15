"""Scikit-learn Random Forest early-warning prediction engine for PlantGuard AI."""

from __future__ import annotations

import os
import pickle
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

MODEL_BUNDLE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plantguard_rf_models.pkl")

FEATURE_NAMES = [
    "machine_temp_c",
    "vibration_mm_s",
    "downtime_minutes",
    "defect_rate_pct",
    "stock_coverage_ratio",
    "material_delay_hours",
    "staffing_coverage_ratio",
    "absenteeism_pct",
    "demand_to_target_ratio",
    "delivery_deadline_hours",
    "temp_trend_delta",
]

FEATURE_META: Dict[str, Dict[str, Any]] = {
    "machine_temp_c": {"label": "Machine Temperature", "unit": "°C", "baseline": 70.0, "direction": "high"},
    "vibration_mm_s": {"label": "Spindle Vibration", "unit": "mm/s", "baseline": 2.0, "direction": "high"},
    "downtime_minutes": {"label": "Recent Downtime", "unit": "min/hr", "baseline": 2.0, "direction": "high"},
    "defect_rate_pct": {"label": "Defect Rate", "unit": "%", "baseline": 1.2, "direction": "high"},
    "stock_coverage_ratio": {"label": "Material Stock Coverage", "unit": "x", "baseline": 1.15, "direction": "low"},
    "material_delay_hours": {"label": "Supplier Delay", "unit": "hrs", "baseline": 0.5, "direction": "high"},
    "staffing_coverage_ratio": {"label": "Workforce Coverage", "unit": "x", "baseline": 1.0, "direction": "low"},
    "absenteeism_pct": {"label": "Absenteeism Rate", "unit": "%", "baseline": 4.0, "direction": "high"},
    "demand_to_target_ratio": {"label": "Demand / Target Load", "unit": "x", "baseline": 1.0, "direction": "high"},
    "delivery_deadline_hours": {"label": "Delivery Window", "unit": "hrs", "baseline": 24.0, "direction": "low"},
    "temp_trend_delta": {"label": "Thermal Drift Rate", "unit": "°C", "baseline": 0.5, "direction": "high"},
}

SEVERITY_CLASSES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def _generate_synthetic_training_data(n_samples: int = 2400) -> pd.DataFrame:
    """
    Generate labeled synthetic manufacturing telemetry vectors covering normal operation
    and 5 core disruption scenarios for Random Forest training.
    """
    rng = np.random.default_rng(2026)
    rows: List[Dict[str, Any]] = []

    scenarios = [
        "Normal Operation",
        "Machine Downtime",
        "Material Shortage",
        "Quality Deviation",
        "Workforce Constraint",
        "Demand Surge Overload",
    ]
    weights = [0.28, 0.18, 0.16, 0.14, 0.12, 0.12]

    for _ in range(n_samples):
        sc = rng.choice(scenarios, p=weights)

        # Healthy baseline
        temp = float(rng.normal(68.5, 3.2))
        vib = float(np.clip(rng.normal(1.9, 0.35), 0.6, 12.0))
        downtime = float(np.clip(rng.exponential(2.0), 0.0, 60.0))
        defect = float(np.clip(rng.normal(1.1, 0.4), 0.1, 15.0))
        stock_cov = float(np.clip(rng.normal(1.22, 0.14), 0.2, 2.0))
        mat_delay = float(np.clip(rng.exponential(0.5), 0.0, 24.0))
        staff_cov = float(np.clip(rng.normal(0.98, 0.04), 0.4, 1.2))
        absent = float(np.clip(rng.normal(4.0, 2.0), 0.0, 50.0))
        demand_ratio = float(np.clip(rng.normal(0.98, 0.08), 0.6, 1.6))
        deadline = float(np.clip(rng.normal(24.0, 6.0), 4.0, 48.0))
        temp_delta = float(rng.normal(0.4, 1.2))

        severity_intensity = float(rng.uniform(0.2, 1.0))

        if sc == "Machine Downtime":
            temp += 14.0 + severity_intensity * 18.0
            vib += 1.8 + severity_intensity * 3.8
            downtime += 10.0 + severity_intensity * 26.0
            temp_delta += 5.0 + severity_intensity * 11.0
        elif sc == "Material Shortage":
            stock_cov = float(np.clip(0.95 - severity_intensity * 0.62 + rng.normal(0, 0.04), 0.15, 1.05))
            mat_delay = 2.5 + severity_intensity * 12.0
            downtime += severity_intensity * 14.0
        elif sc == "Quality Deviation":
            defect = 2.8 + severity_intensity * 5.4 + float(rng.normal(0, 0.3))
            temp += severity_intensity * 4.5
            vib += severity_intensity * 0.8
            downtime += severity_intensity * 9.0
        elif sc == "Workforce Constraint":
            staff_cov = float(np.clip(0.86 - severity_intensity * 0.34 + rng.normal(0, 0.03), 0.4, 0.92))
            absent = 14.0 + severity_intensity * 25.0
            downtime += severity_intensity * 11.0
        elif sc == "Demand Surge Overload":
            demand_ratio = 1.18 + severity_intensity * 0.35
            deadline = float(np.clip(16.0 - severity_intensity * 10.0, 4.0, 20.0))
            temp += severity_intensity * 5.0
            stock_cov = float(np.clip(stock_cov - severity_intensity * 0.25, 0.35, 1.4))

        # Compute deterministic composite stress score to assign consistent severity labels
        stress = (
            max(0.0, (temp - 72.0) / 26.0) * 0.24
            + max(0.0, (vib - 2.3) / 4.5) * 0.20
            + max(0.0, (downtime - 5.0) / 30.0) * 0.14
            + max(0.0, (defect - 1.8) / 5.5) * 0.18
            + max(0.0, (1.02 - stock_cov) / 0.50) * 0.24
            + max(0.0, (mat_delay - 1.5) / 9.0) * 0.18
            + max(0.0, (0.95 - staff_cov) / 0.35) * 0.15
            + max(0.0, (absent - 8.0) / 25.0) * 0.09
            + max(0.0, (demand_ratio - 1.05) / 0.4) * 0.14
            + max(0.0, (temp_delta - 2.5) / 12.0) * 0.10
            + (0.12 if deadline < 14.0 and demand_ratio > 1.1 else 0.0)
        )

        # Label with realistic boundary noise
        noisy_stress = stress + float(rng.normal(0, 0.02))
        if sc == "Normal Operation" and noisy_stress < 0.24:
            sev = "LOW"
        elif noisy_stress >= 0.62:
            sev = "CRITICAL"
        elif noisy_stress >= 0.39:
            sev = "HIGH"
        elif noisy_stress >= 0.22:
            sev = "MEDIUM"
        else:
            sev = "LOW"

        disruption_label = "Normal Operation" if sev == "LOW" else sc

        rows.append(
            {
                "machine_temp_c": round(temp, 2),
                "vibration_mm_s": round(vib, 2),
                "downtime_minutes": round(downtime, 2),
                "defect_rate_pct": round(defect, 2),
                "stock_coverage_ratio": round(stock_cov, 3),
                "material_delay_hours": round(mat_delay, 2),
                "staffing_coverage_ratio": round(staff_cov, 3),
                "absenteeism_pct": round(absent, 2),
                "demand_to_target_ratio": round(demand_ratio, 3),
                "delivery_deadline_hours": round(deadline, 2),
                "temp_trend_delta": round(temp_delta, 2),
                "severity": sev,
                "disruption_type": disruption_label,
            }
        )

    return pd.DataFrame(rows)


class PlantGuardMLEngine:
    """Trains and serves Random Forest models for production disruption early warning."""

    def __init__(self) -> None:
        self.severity_model: RandomForestClassifier | None = None
        self.type_model: RandomForestClassifier | None = None
        self.metadata: Dict[str, Any] = {}
        self.load_or_train()

    def load_or_train(self, force_retrain: bool = False) -> None:
        if not force_retrain and os.path.exists(MODEL_BUNDLE_PATH):
            try:
                with open(MODEL_BUNDLE_PATH, "rb") as f:
                    bundle = pickle.load(f)
                self.severity_model = bundle["severity_model"]
                self.type_model = bundle["type_model"]
                self.metadata = bundle["metadata"]
                return
            except Exception:
                pass
        self.train()

    def train(self) -> Dict[str, Any]:
        df = _generate_synthetic_training_data(2400)
        X = df[FEATURE_NAMES]
        y_sev = df["severity"]
        y_type = df["disruption_type"]

        X_train, X_test, ys_train, ys_test, yt_train, yt_test = train_test_split(
            X, y_sev, y_type, test_size=0.2, random_state=42, stratify=y_sev
        )

        sev_clf = RandomForestClassifier(
            n_estimators=180,
            max_depth=12,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
        sev_clf.fit(X_train, ys_train)

        type_clf = RandomForestClassifier(
            n_estimators=160,
            max_depth=12,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
        type_clf.fit(X_train, yt_train)

        sev_preds = sev_clf.predict(X_test)
        type_preds = type_clf.predict(X_test)

        sev_acc = float(accuracy_score(ys_test, sev_preds))
        sev_f1 = float(f1_score(ys_test, sev_preds, average="macro"))
        type_acc = float(accuracy_score(yt_test, type_preds))

        feature_importances = {
            name: round(float(imp), 4)
            for name, imp in zip(FEATURE_NAMES, sev_clf.feature_importances_)
        }

        self.severity_model = sev_clf
        self.type_model = type_clf
        self.metadata = {
            "algorithm": "RandomForestClassifier (Scikit-learn)",
            "n_estimators": 180,
            "training_samples": len(X_train),
            "validation_samples": len(X_test),
            "severity_accuracy": round(sev_acc, 4),
            "severity_macro_f1": round(sev_f1, 4),
            "disruption_type_accuracy": round(type_acc, 4),
            "feature_importances": feature_importances,
            "data_disclaimer": (
                "Model trained on synthetic manufacturing operational simulations. "
                "Predictions serve as early-warning decision support and are not validated historical plant forecasts."
            ),
        }

        with open(MODEL_BUNDLE_PATH, "wb") as f:
            pickle.dump(
                {
                    "severity_model": self.severity_model,
                    "type_model": self.type_model,
                    "metadata": self.metadata,
                },
                f,
            )

        return self.metadata

    def predict(self, features: Dict[str, float]) -> Dict[str, Any]:
        """Run Random Forest inference and return probability, class, contributing factors, and explanation."""
        assert self.severity_model is not None and self.type_model is not None

        vec = pd.DataFrame([{name: float(features.get(name, 0.0)) for name in FEATURE_NAMES}])

        sev_probs_raw = self.severity_model.predict_proba(vec)[0]
        sev_classes = list(self.severity_model.classes_)
        prob_map = {cls: round(float(p), 4) for cls, p in zip(sev_classes, sev_probs_raw)}
        for cls in SEVERITY_CLASSES:
            prob_map.setdefault(cls, 0.0)

        risk_level = str(self.severity_model.predict(vec)[0])
        # Risk probability = probability of any disruption (MEDIUM + HIGH + CRITICAL)
        disruption_prob = round(min(0.99, max(0.02, 1.0 - prob_map.get("LOW", 0.0))), 4)

        disruption_type = str(self.type_model.predict(vec)[0])
        if risk_level == "LOW" and disruption_prob < 0.35:
            disruption_type = "Normal Operation"
        elif disruption_type == "Normal Operation" and risk_level != "LOW":
            # Pick highest non-normal class probability from type_model
            type_probs = list(zip(self.type_model.classes_, self.type_model.predict_proba(vec)[0]))
            non_normal = [(t, p) for t, p in type_probs if t != "Normal Operation"]
            if non_normal:
                disruption_type = max(non_normal, key=lambda x: x[1])[0]

        # Local feature contribution ranking: combine RF global importance with normalized operational deviation
        importances = self.metadata.get("feature_importances", {})
        factors: List[Dict[str, Any]] = []
        for fname in FEATURE_NAMES:
            val = float(features.get(fname, 0.0))
            meta = FEATURE_META[fname]
            base = float(meta["baseline"])
            imp = float(importances.get(fname, 0.05))
            if meta["direction"] == "high":
                raw_dev = max(0.0, (val - base) / max(abs(base), 1.0))
            else:
                raw_dev = max(0.0, (base - val) / max(abs(base), 1.0))

            contribution = round(min(1.0, raw_dev * (0.6 + imp * 4.0)), 3)
            if raw_dev > 0.05 or imp > 0.08:
                factors.append(
                    {
                        "feature": fname,
                        "label": meta["label"],
                        "current_value": round(val, 2),
                        "baseline": base,
                        "unit": meta["unit"],
                        "model_importance": round(imp, 3),
                        "contribution_score": contribution,
                        "status": "ELEVATED" if raw_dev > 0.2 else ("WATCH" if raw_dev > 0.06 else "NOMINAL"),
                    }
                )

        factors.sort(key=lambda x: x["contribution_score"], reverse=True)
        top_factors = factors[:4]

        # Human-readable explanation
        elevated = [f for f in top_factors if f["status"] in {"ELEVATED", "WATCH"}]
        if risk_level == "LOW" or not elevated:
            explanation = (
                f"Random Forest classifier evaluates {risk_level} disruption risk ({disruption_prob*100:.1f}%). "
                "All monitored telemetry, material buffers, quality, and staffing signals remain within nominal operating bands."
            )
        else:
            drivers = ", ".join(
                f"{f['label']} at {f['current_value']}{f['unit']} (baseline {f['baseline']}{f['unit']})"
                for f in elevated[:3]
            )
            explanation = (
                f"Random Forest classifier flags {risk_level} risk ({disruption_prob*100:.1f}% disruption probability) "
                f"pointing to {disruption_type}. Primary model drivers: {drivers}."
            )

        return {
            "risk_level": risk_level,
            "risk_probability": disruption_prob,
            "class_probabilities": prob_map,
            "disruption_type": disruption_type,
            "contributing_factors": top_factors,
            "explanation": explanation,
        }


ml_engine = PlantGuardMLEngine()
