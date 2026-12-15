# PlantGuard AI — Predict. Prevent. Produce.

**AI-Enabled Production Disruption Early Warning System**  
*Built strictly from TCS Technology Day — Domain: Manufacturing (Problem Statement 1)*

---

## 1. Problem Alignment & Core Workflow

Manufacturing plants experience unexpected disruptions from **machine downtime**, **material delays**, **quality deviations**, **workforce constraints**, and **changing demand priorities**. PlantGuard AI shifts plant teams from reactive firefighting to proactive early warning through a four-stage intelligence loop:

> **DETECT EARLY → UNDERSTAND IMPACT → PRIORITIZE RISKS → RECOMMEND ACTIONS**

### Capabilities Implemented
1. **Production Overview (Executive Dashboard)** — Total output vs. target, attainment %, plant-wide risk posture, open high-priority alerts, and unmitigated cost exposure.
2. **Multi-Input Operational Monitoring** — Machine health (temperature, vibration, status, downtime), Material availability (stock vs. required, supplier delays, stockout risk), Quality monitoring (defect rates vs. UCL, inspection status), Workforce monitoring (headcount coverage, shift schedules, absenteeism), and Order demand priorities.
3. **AI Early Warning Prediction (Scikit-learn)** — Dual `RandomForestClassifier` pipeline predicting disruption severity (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), risk probability, disruption type, contributing operational factors, and plain-English explanations, plus an interactive What-If ML Simulator. *(Explicitly labeled as trained on synthetic operational simulations, not validated factory forecasts.)*
4. **Root Cause & Business Impact Analysis** — Structured explanations (*what could go wrong*, *detected operational signals*, *why it matters*, *what happens if no action is taken*) paired with estimated production loss, downtime hours, delivery delay risk, and cost impact with explicit assumptions.
5. **Intelligent Risk Prioritization** — Ranks disruptions 0–100 across Probability (25%), Severity (25%), Production Impact (20%), Delivery Urgency (15%), and Operational Cost (15%).
6. **Condition-Based AI Recommendation Engine** — Generates role-friendly preventive actions (Plant Manager, Production Supervisor, Maintenance Team, Quality Engineering, Supply Chain) triggered by actual detected conditions.
7. **Alert & Escalation Workflow** — Interactive Acknowledge, Escalate to Plant Manager, and Resolve actions persisted in SQLite.
8. **PlantGuard AI Assistant** — Natural language operational Q&A grounded strictly in live SQLite telemetry, ML predictions, and alerts (zero hallucinated metrics).
9. **Data Preprocessing & CSV Upload** — Handles structured tables, time-series readings, and textual issue notes with missing-value imputation, ISO-8601 UTC timestamp normalization, downtime reason normalization, line grouping, and risk-indicator engineering.

---

## 2. Architecture

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                     React + Vite + Recharts Frontend                    │
│  10-Section Industrial SaaS UI (Executive, Telemetry, ML, Impact, Chat) │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ Vite Proxy (/api -> :8000)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         FastAPI Backend (Python)                        │
│  • main.py          REST API & Dashboard Aggregation                    │
│  • data_pipeline.py Synthetic Data, CSV Ingestion & Preprocessing       │
│  • ml_engine.py     Scikit-learn RandomForest (Severity & Type)         │
│  • risk_engine.py   Root Cause, Cost Impact, Priority Score & Alerts    │
│  • assistant.py     Live-Data-Grounded PlantGuard AI Assistant          │
│  • database.py      SQLite Persistence (plantguard.db)                  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Installation & Running Locally

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm

### Step 1: Start the Backend (FastAPI + Scikit-learn + SQLite)
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
On startup, the backend initializes `backend/plantguard.db`, seeds 12-hour baseline synthetic telemetry across 4 production lines (`LINE-A` to `LINE-D`), trains/loads the Random Forest classifiers, and computes prioritized risks and alerts.

### Step 2: Start the Frontend (React + Vite)
In a separate terminal:
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser. (Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.)

---

## 4. Sample Datasets

Located in `sample_data/`:
- `sample_data/plant_telemetry_sample.csv` — 48-row multi-line operational dataset including intentional missing values and mixed timestamp formats to demonstrate automated cleaning, imputation, and normalization.
- `sample_data/disruption_surge_scenario.csv` — Escalated multi-line disruption scenario for live stress-testing via **Upload CSV**.

---

## 5. Verification & Testing

Run the end-to-end backend test suite:
```bash
python backend/test_e2e.py
```
Build verification for the React frontend:
```bash
cd frontend
npm run build
```

---

## 6. Hackathon Demo Workflow for Judges

1. **Executive Dashboard (`DETECT → IMPACT → PRIORITIZE → ACT`)**: Show `LINE-A` flagged at the top as `CRITICAL` (`Machine Downtime` early warning) with Priority Score, projected production loss, and unmitigated cost exposure.
2. **Telemetry Drill-Down (`Machine Health`, `Material Availability`, `Quality Monitoring`, `Workforce Monitoring`)**: Inspect rising spindle temperature/vibration slopes on `CNC-A104`, copper busbar stockout exposure on `LINE-B`, and defect/absenteeism trends on `LINE-C`.
3. **AI Risk Prediction**: Show the Random Forest validation accuracy, global feature importances, synthetic data transparency notice, and adjust the **Interactive ML What-If Simulator** sliders to trigger live model inference.
4. **Business Impact Analysis**: Click lines in the prioritized table to inspect root-cause reasoning (*what could go wrong*, *if no action is taken*) and explicit cost-estimation assumptions.
5. **Recommendations & Alerts**: Trigger **Acknowledge**, **Escalate**, and **Resolve** buttons on active alerts and watch counts update live.
6. **CSV Upload & Surge Simulation**: Click **Upload CSV** and load `sample_data/disruption_surge_scenario.csv` (or click **Simulate Surge** in the header) to see real-time preprocessing, missing-value imputation, and re-prioritization.
7. **PlantGuard AI Assistant**: Ask *"Which production line has the highest disruption risk?"* or *"What should the maintenance team do?"* to show data-grounded decision support.
