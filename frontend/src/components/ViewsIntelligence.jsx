import React, { useState } from 'react';
import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Cpu,
  DollarSign,
  Info,
  Send,
  ShieldAlert,
  Sliders,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import { RiskBadge, StatusBadge, riskColor } from './RiskBadge';

const TOOLTIP_STYLE = {
  backgroundColor: '#0b1120',
  border: '1px solid rgba(148,163,184,0.25)',
  borderRadius: '10px',
  color: '#f1f5f9',
  fontSize: '12px',
};

export function AIRiskPredictionView({ data }) {
  const { prioritized_risks, model_info } = data;
  const [simInput, setSimInput] = useState({
    machine_temp_c: 88,
    vibration_mm_s: 4.5,
    downtime_minutes: 14,
    defect_rate_pct: 2.4,
    stock_coverage_ratio: 0.92,
    material_delay_hours: 2.0,
    staffing_coverage_ratio: 0.9,
    absenteeism_pct: 10,
    demand_to_target_ratio: 1.15,
    delivery_deadline_hours: 12,
    temp_trend_delta: 9.0,
  });
  const [simResult, setSimResult] = useState(null);
  const [simLoading, setSimLoading] = useState(false);

  const importanceData = Object.entries(model_info.feature_importances || {})
    .map(([name, val]) => ({
      feature: name.replace(/_/g, ' '),
      importance: Math.round(val * 1000) / 10,
    }))
    .sort((a, b) => b.importance - a.importance);

  const runSimulation = async () => {
    setSimLoading(true);
    try {
      const res = await api.simulatePrediction(simInput);
      setSimResult(res.prediction);
    } catch (e) {
      console.error(e);
    } finally {
      setSimLoading(false);
    }
  };

  return (
    <>
      <div className="warning-banner">
        <Info size={16} />
        <span>{model_info.data_disclaimer}</span>
      </div>

      {/* Model Card + Feature Importance */}
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div className="card-title">
              <Cpu size={17} color="#06b6d4" /> Trained Random Forest Model Diagnostics
            </div>
            <span className="badge badge-info">{model_info.n_estimators} Trees</span>
          </div>
          <div className="grid-2" style={{ gap: 12 }}>
            <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
              <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Severity Accuracy (Holdout)</div>
              <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#34d399' }}>
                {Math.round((model_info.severity_accuracy || 0) * 1000) / 10}%
              </div>
            </div>
            <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
              <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Macro F1 Score</div>
              <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#06b6d4' }}>
                {Math.round((model_info.severity_macro_f1 || 0) * 1000) / 10}%
              </div>
            </div>
            <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
              <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Disruption Type Accuracy</div>
              <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#3b82f6' }}>
                {Math.round((model_info.disruption_type_accuracy || 0) * 1000) / 10}%
              </div>
            </div>
            <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
              <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Synthetic Training Samples</div>
              <div style={{ fontSize: '1.4rem', fontWeight: 800 }}>
                {(model_info.training_samples || 0) + (model_info.validation_samples || 0)}
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div className="card-title">Random Forest Global Feature Importances (%)</div>
          </div>
          <div style={{ width: '100%', height: 215 }}>
            <ResponsiveContainer>
              <BarChart data={importanceData.slice(0, 7)} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" stroke="#94a3b8" fontSize={11} unit="%" />
                <YAxis dataKey="feature" type="category" stroke="#cbd5e1" fontSize={11} width={145} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="importance" name="Importance %" fill="#06b6d4" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Live Line-Level Predictions */}
      <div className="grid-2">
        {prioritized_risks.map((r) => (
          <div className="card" key={r.line_id}>
            <div className="card-header">
              <div>
                <div className="card-title">
                  {r.line_id} — {r.disruption_type}
                </div>
                <div className="card-subtitle">{r.line_name}</div>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="mono" style={{ fontWeight: 800, color: riskColor(r.risk_level) }}>
                  {Math.round(r.risk_probability * 100)}%
                </span>
                <RiskBadge level={r.risk_level} />
              </div>
            </div>

            <p style={{ fontSize: '0.82rem', color: '#cbd5e1', marginBottom: 12 }}>{r.explanation}</p>

            <div style={{ fontSize: '0.72rem', textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700, marginBottom: 6 }}>
              Top Contributing Factors
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
              {r.contributing_factors.map((f) => (
                <div key={f.feature} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.79rem' }}>
                  <span>
                    {f.label}: <strong>{f.current_value}{f.unit}</strong>{' '}
                    <span style={{ color: 'var(--text-muted)' }}>(base {f.baseline}{f.unit})</span>
                  </span>
                  <span className={`badge ${f.status === 'ELEVATED' ? 'badge-high' : f.status === 'WATCH' ? 'badge-medium' : 'badge-low'}`}>
                    {f.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Interactive What-If Random Forest Simulator */}
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <Sliders size={17} color="#06b6d4" /> Interactive ML What-If Disruption Simulator
            </div>
            <div className="card-subtitle">
              Adjust live operational parameters and run Scikit-learn Random Forest classification on demand
            </div>
          </div>
          <button className="btn btn-primary" onClick={runSimulation} disabled={simLoading}>
            <Sparkles size={15} /> {simLoading ? 'Running Model...' : 'Run Random Forest Prediction'}
          </button>
        </div>

        <div className="grid-3" style={{ gap: 16 }}>
          <div className="input-group">
            <label className="input-label">
              <span>Machine Temp (°C)</span>
              <strong className="mono">{simInput.machine_temp_c}°C</strong>
            </label>
            <input
              type="range"
              min="55"
              max="110"
              step="1"
              value={simInput.machine_temp_c}
              onChange={(e) => setSimInput({ ...simInput, machine_temp_c: Number(e.target.value) })}
            />
          </div>
          <div className="input-group">
            <label className="input-label">
              <span>Vibration (mm/s)</span>
              <strong className="mono">{simInput.vibration_mm_s} mm/s</strong>
            </label>
            <input
              type="range"
              min="0.8"
              max="9.0"
              step="0.2"
              value={simInput.vibration_mm_s}
              onChange={(e) => setSimInput({ ...simInput, vibration_mm_s: Number(e.target.value) })}
            />
          </div>
          <div className="input-group">
            <label className="input-label">
              <span>Stock Coverage Ratio</span>
              <strong className="mono">{Math.round(simInput.stock_coverage_ratio * 100)}%</strong>
            </label>
            <input
              type="range"
              min="0.2"
              max="1.5"
              step="0.05"
              value={simInput.stock_coverage_ratio}
              onChange={(e) => setSimInput({ ...simInput, stock_coverage_ratio: Number(e.target.value) })}
            />
          </div>
          <div className="input-group">
            <label className="input-label">
              <span>Material Delay (hrs)</span>
              <strong className="mono">{simInput.material_delay_hours}h</strong>
            </label>
            <input
              type="range"
              min="0"
              max="16"
              step="0.5"
              value={simInput.material_delay_hours}
              onChange={(e) => setSimInput({ ...simInput, material_delay_hours: Number(e.target.value) })}
            />
          </div>
          <div className="input-group">
            <label className="input-label">
              <span>Defect Rate (%)</span>
              <strong className="mono">{simInput.defect_rate_pct}%</strong>
            </label>
            <input
              type="range"
              min="0.3"
              max="10.0"
              step="0.2"
              value={simInput.defect_rate_pct}
              onChange={(e) => setSimInput({ ...simInput, defect_rate_pct: Number(e.target.value) })}
            />
          </div>
          <div className="input-group">
            <label className="input-label">
              <span>Workforce Coverage</span>
              <strong className="mono">{Math.round(simInput.staffing_coverage_ratio * 100)}%</strong>
            </label>
            <input
              type="range"
              min="0.5"
              max="1.1"
              step="0.05"
              value={simInput.staffing_coverage_ratio}
              onChange={(e) => setSimInput({ ...simInput, staffing_coverage_ratio: Number(e.target.value) })}
            />
          </div>
        </div>

        {simResult && (
          <div
            style={{
              marginTop: 16,
              padding: 16,
              borderRadius: 12,
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border-accent)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <strong>Simulated ML Output:</strong>
                <RiskBadge level={simResult.risk_level} />
                <span className="badge badge-info">{simResult.disruption_type}</span>
              </div>
              <div className="mono" style={{ fontWeight: 800, color: riskColor(simResult.risk_level) }}>
                Disruption Probability: {Math.round(simResult.risk_probability * 100)}%
              </div>
            </div>
            <p style={{ fontSize: '0.83rem', color: '#cbd5e1', marginTop: 8 }}>{simResult.explanation}</p>
          </div>
        )}
      </div>
    </>
  );
}

export function BusinessImpactView({ data }) {
  const { prioritized_risks } = data;
  const [selectedLineId, setSelectedLineId] = useState(prioritized_risks[0]?.line_id || '');
  const selected = prioritized_risks.find((r) => r.line_id === selectedLineId) || prioritized_risks[0];

  const costChart = prioritized_risks.map((r) => ({
    line: r.line_id,
    downtimeCost: r.impact.cost_breakdown.downtime_cost_usd,
    scrapCost: r.impact.cost_breakdown.scrap_rework_cost_usd,
    expediteCost: r.impact.cost_breakdown.overtime_expedite_cost_usd,
  }));

  return (
    <>
      {/* Priority Ranking Table */}
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <TrendingUp size={17} color="#06b6d4" /> Intelligent Risk Prioritization Matrix
            </div>
            <div className="card-subtitle">
              Click any row to inspect full Root Cause &amp; Financial Impact assumptions
            </div>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Rank</th>
                <th>Line</th>
                <th>Risk Level</th>
                <th>Priority Score</th>
                <th>Disruption Type</th>
                <th>Est. Prod. Loss</th>
                <th>Est. Downtime</th>
                <th>Delivery Delay Risk</th>
                <th>Est. Cost Impact</th>
              </tr>
            </thead>
            <tbody>
              {prioritized_risks.map((r, i) => (
                <tr
                  key={r.line_id}
                  onClick={() => setSelectedLineId(r.line_id)}
                  style={{
                    cursor: 'pointer',
                    background: selected?.line_id === r.line_id ? 'rgba(6, 182, 212, 0.08)' : undefined,
                  }}
                >
                  <td className="mono" style={{ fontWeight: 800, color: '#67e8f9' }}>#{i + 1}</td>
                  <td><strong>{r.line_id}</strong></td>
                  <td><RiskBadge level={r.risk_level} /></td>
                  <td style={{ fontWeight: 800, color: riskColor(r.risk_level) }}>{r.priority_score} / 100</td>
                  <td>{r.disruption_type}</td>
                  <td>{r.impact.estimated_production_loss_units} units</td>
                  <td>{r.impact.estimated_downtime_hours} hrs</td>
                  <td>{r.impact.delivery_delay_risk_pct}% (+{r.impact.estimated_delivery_delay_hours}h)</td>
                  <td style={{ fontWeight: 700, color: '#fbbf24' }}>
                    ${r.impact.estimated_cost_impact_usd.toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Selected Line Root Cause & Cost Breakdown */}
      {selected && (
        <div className="grid-2-wide">
          <div className="card">
            <div className="card-header">
              <div>
                <div className="card-title">
                  <ShieldAlert size={17} color="#f97316" /> Root Cause Deep-Dive: {selected.line_name}
                </div>
                <div className="card-subtitle">Structured reasoning for plant managers &amp; engineers</div>
              </div>
              <RiskBadge level={selected.risk_level} />
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 12, fontSize: '0.84rem' }}>
              <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
                <div style={{ fontSize: '0.72rem', textTransform: 'uppercase', color: '#67e8f9', fontWeight: 700 }}>
                  What Could Go Wrong?
                </div>
                <div style={{ marginTop: 4 }}>{selected.root_cause.what_could_go_wrong}</div>
              </div>

              <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
                <div style={{ fontSize: '0.72rem', textTransform: 'uppercase', color: '#67e8f9', fontWeight: 700 }}>
                  Which Operational Signals Indicate the Problem?
                </div>
                <ul style={{ marginTop: 6, paddingLeft: 18 }}>
                  {selected.root_cause.operational_signals.map((s, idx) => (
                    <li key={idx} style={{ marginBottom: 4 }}>{s}</li>
                  ))}
                </ul>
              </div>

              <div style={{ padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
                <div style={{ fontSize: '0.72rem', textTransform: 'uppercase', color: '#67e8f9', fontWeight: 700 }}>
                  Why Is This Risk Important?
                </div>
                <div style={{ marginTop: 4 }}>{selected.root_cause.why_important}</div>
              </div>

              <div style={{ padding: 12, borderRadius: 10, background: 'rgba(239, 68, 68, 0.08)', border: '1px solid rgba(239,68,68,0.28)' }}>
                <div style={{ fontSize: '0.72rem', textTransform: 'uppercase', color: '#fca5a5', fontWeight: 700 }}>
                  What Happens If No Action Is Taken?
                </div>
                <div style={{ marginTop: 4 }}>{selected.root_cause.if_no_action}</div>
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <div className="card">
              <div className="card-header">
                <div className="card-title">
                  <DollarSign size={17} color="#fbbf24" /> Operational Cost Exposure Breakdown ($)
                </div>
              </div>
              <div style={{ width: '100%', height: 220 }}>
                <ResponsiveContainer>
                  <BarChart data={costChart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis dataKey="line" stroke="#94a3b8" fontSize={12} />
                    <YAxis stroke="#94a3b8" fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend />
                    <Bar dataKey="downtimeCost" name="Downtime $" stackId="a" fill="#ef4444" />
                    <Bar dataKey="scrapCost" name="Scrap/Rework $" stackId="a" fill="#f59e0b" />
                    <Bar dataKey="expediteCost" name="Overtime/Expedite $" stackId="a" fill="#3b82f6" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <div className="card-title">Explicit Estimation Assumptions ({selected.line_id})</div>
              </div>
              <ul style={{ paddingLeft: 18, fontSize: '0.8rem', color: 'var(--text-secondary)', display: 'flex', flexDirection: 'column', gap: 6 }}>
                {selected.impact.assumptions.map((a, idx) => (
                  <li key={idx}>{a}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

export function RecommendationsAlertsView({ data, onDashboardUpdate }) {
  const { prioritized_risks, alerts } = data;
  const [busyId, setBusyId] = useState(null);

  const handleAlertAction = async (id, action) => {
    setBusyId(id);
    try {
      if (action === 'ack') await api.acknowledgeAlert(id);
      if (action === 'resolve') await api.resolveAlert(id);
      if (action === 'escalate') await api.escalateAlert(id);
      const updated = await api.getDashboard();
      onDashboardUpdate(updated);
    } catch (e) {
      console.error(e);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      {/* Condition-Based Recommendations */}
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <Sparkles size={17} color="#06b6d4" /> Condition-Based Preventive Recommendations
            </div>
            <div className="card-subtitle">
              Role-friendly actions dynamically generated from observed telemetry, inventory, quality &amp; staffing conditions
            </div>
          </div>
        </div>
        <div className="grid-2">
          {prioritized_risks.map((r) => (
            <div
              key={r.line_id}
              style={{
                padding: 16,
                borderRadius: 12,
                background: 'var(--bg-elevated)',
                border: '1px solid var(--border-subtle)',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <div>
                  <strong>{r.line_id}</strong>{' '}
                  <span style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>({r.disruption_type})</span>
                </div>
                <RiskBadge level={r.risk_level} />
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {r.recommendations.map((rec, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: 10,
                      borderRadius: 9,
                      background: 'rgba(7, 11, 20, 0.55)',
                      border: '1px solid rgba(148,163,184,0.12)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 4 }}>
                      <span style={{ fontSize: '0.74rem', fontWeight: 700, color: '#67e8f9' }}>
                        {rec.responsible_team} ({rec.target_role})
                      </span>
                      <RiskBadge level={rec.urgency === 'IMMEDIATE' ? 'CRITICAL' : rec.urgency} />
                    </div>
                    <div style={{ fontSize: '0.83rem', fontWeight: 600 }}>{rec.action}</div>
                    <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: 4 }}>
                      Trigger: {rec.trigger_condition}
                    </div>
                    <div style={{ fontSize: '0.74rem', color: '#6ee7b7', marginTop: 2 }}>
                      Benefit: {rec.expected_benefit}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Alert & Escalation Management Table */}
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <AlertTriangle size={17} color="#f59e0b" /> Alert &amp; Escalation Workflow Management
            </div>
            <div className="card-subtitle">Acknowledge, escalate to Plant Manager, or resolve operational warnings</div>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Severity</th>
                <th>Line &amp; Alert</th>
                <th>Recommended Intervention</th>
                <th>Responsible Team</th>
                <th>Escalation Status</th>
                <th>State</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {alerts.map((a) => (
                <tr key={a.id}>
                  <td><RiskBadge level={a.severity} /></td>
                  <td>
                    <div style={{ fontWeight: 700 }}>{a.title}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', maxWidth: 280 }}>
                      {a.description}
                    </div>
                  </td>
                  <td style={{ maxWidth: 260, fontSize: '0.8rem' }}>{a.recommended_intervention}</td>
                  <td>{a.responsible_team}</td>
                  <td><span className="badge badge-info">{a.escalation_status}</span></td>
                  <td><StatusBadge status={a.status} /></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <button
                        className="btn btn-sm"
                        disabled={busyId === a.id || a.status !== 'ACTIVE'}
                        onClick={() => handleAlertAction(a.id, 'ack')}
                      >
                        <Check size={13} /> Acknowledge
                      </button>
                      <button
                        className="btn btn-sm btn-danger"
                        disabled={busyId === a.id || a.status === 'RESOLVED' || a.escalation_status === 'ESCALATED_PLANT_MANAGER'}
                        onClick={() => handleAlertAction(a.id, 'escalate')}
                      >
                        Escalate
                      </button>
                      <button
                        className="btn btn-sm btn-success"
                        disabled={busyId === a.id || a.status === 'RESOLVED'}
                        onClick={() => handleAlertAction(a.id, 'resolve')}
                      >
                        <CheckCircle2 size={13} /> Resolve
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {alerts.length === 0 && (
                <tr>
                  <td colSpan={7} style={{ textAlign: 'center', color: 'var(--text-muted)' }}>
                    No active disruption alerts.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export function AssistantView() {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text:
        'Hello! I am PlantGuard Assistant. I read live telemetry, Random Forest predictions, business impact estimates, and open alerts directly from the plant database. Ask me a question below!',
      cited: [],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const quickPrompts = [
    'Which production line has the highest disruption risk?',
    'Why is LINE-A showing a warning?',
    'What is the expected production impact?',
    'Which disruption should be addressed first?',
    'What should the maintenance team do?',
    'How can the plant manager prevent production delays?',
  ];

  const sendQuestion = async (qText) => {
    const q = (qText ?? input).trim();
    if (!q || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    if (!qText) setInput('');
    setLoading(true);
    try {
      const res = await api.askAssistant(q);
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res.answer, cited: res.cited_lines || [] },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Error querying live plant data: ${err.message}`, cited: [] },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <div className="card">
        <div className="card-header" style={{ marginBottom: 10 }}>
          <div>
            <div className="card-title">
              <Bot size={18} color="#06b6d4" /> PlantGuard Assistant — Grounded Operational Intelligence
            </div>
            <div className="card-subtitle">
              Deterministic, zero-hallucination assistant backed directly by live SQLite plant metrics and Random Forest outputs
            </div>
          </div>
        </div>

        <div className="chip-row" style={{ marginBottom: 14 }}>
          {quickPrompts.map((qp) => (
            <button key={qp} className="chip-btn" onClick={() => sendQuestion(qp)}>
              {qp}
            </button>
          ))}
        </div>

        <div className="chat-box">
          <div className="chat-messages">
            {messages.map((m, idx) => (
              <div key={idx} className={`chat-bubble ${m.role}`}>
                <div>{m.text}</div>
                {m.cited && m.cited.length > 0 && (
                  <div style={{ marginTop: 8, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {m.cited.map((lid) => (
                      <span key={lid} className="badge badge-info">
                        Source: {lid}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {loading && <div className="chat-bubble assistant">Analyzing live plant metrics...</div>}
          </div>

          <form
            className="chat-input-bar"
            onSubmit={(e) => {
              e.preventDefault();
              sendQuestion();
            }}
          >
            <input
              className="text-input"
              placeholder="Ask about line risks, machine warnings, cost impact, maintenance actions..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={loading || !input.trim()}>
              <Send size={15} /> Ask
            </button>
          </form>
        </div>
      </div>
    </>
  );
}
