import React from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Boxes,
  CheckCircle2,
  Cpu,
  DollarSign,
  Factory,
  Gauge,
  Info,
  ShieldAlert,
  Users,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { RiskBadge, StatusBadge, riskColor } from './RiskBadge';

const LINE_COLORS = {
  'LINE-A': '#ef4444',
  'LINE-B': '#f97316',
  'LINE-C': '#06b6d4',
  'LINE-D': '#10b981',
};

const TOOLTIP_STYLE = {
  backgroundColor: '#0b1120',
  border: '1px solid rgba(148,163,184,0.25)',
  borderRadius: '10px',
  color: '#f1f5f9',
  fontSize: '12px',
};

export function ExecutiveDashboardView({ data, onNavigate }) {
  const { kpis, lines, prioritized_risks, alerts, telemetry_series, upload_batches } = data;
  const topRisk = prioritized_risks[0];
  const openAlerts = alerts.filter((a) => a.status !== 'RESOLVED');

  const lineComparison = lines.map((l) => ({
    line: l.line_id,
    actual: l.actual_output,
    target: l.target_output,
    riskProb: Math.round((l.prediction?.risk_probability || 0) * 100),
  }));

  return (
    <>
      {kpis.is_synthetic_data && (
        <div className="notice-banner">
          <Info size={16} />
          <span>
            <strong>Simulation Transparency:</strong> Displaying synthetic plant telemetry &amp; Random Forest early-warning estimates.
            Upload a plant CSV anytime to analyze custom operational data.
          </span>
        </div>
      )}

      {/* 4 Core KPI Cards */}
      <div className="grid-4">
        <div className="card kpi-card">
          <div className="kpi-label">Total Production Output</div>
          <div className="kpi-value" style={{ color: '#06b6d4' }}>
            {kpis.total_production_output.toLocaleString()}{' '}
            <span style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', fontWeight: 500 }}>
              / {kpis.production_target.toLocaleString()}
            </span>
          </div>
          <div className="kpi-meta">{kpis.target_attainment_pct}% target attainment across {kpis.lines_monitored} lines</div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-label">Overall Plant Risk</div>
          <div className="kpi-value" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <RiskBadge level={kpis.overall_plant_risk} />
            <span style={{ fontSize: '1rem', fontWeight: 600 }}>{kpis.active_disruptions} Active Risks</span>
          </div>
          <div className="kpi-meta">
            Top exposure: {topRisk ? `${topRisk.line_id} (${Math.round(topRisk.risk_probability * 100)}%)` : 'None'}
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-label">High-Priority Alerts</div>
          <div className="kpi-value" style={{ color: kpis.high_priority_alerts > 0 ? '#f87171' : '#34d399' }}>
            {kpis.open_alerts}{' '}
            <span style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', fontWeight: 500 }}>
              ({kpis.high_priority_alerts} Critical/High)
            </span>
          </div>
          <div className="kpi-meta">Unresolved escalation workflows requiring action</div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-label">Unmitigated Cost Exposure</div>
          <div className="kpi-value" style={{ color: '#fbbf24' }}>
            ${kpis.total_cost_exposure_usd.toLocaleString()}
          </div>
          <div className="kpi-meta">{kpis.total_units_at_risk.toLocaleString()} units at risk if no action taken</div>
        </div>
      </div>

      {/* 4-Step Early Warning Highlight */}
      {topRisk && (
        <div
          className="card"
          style={{
            borderColor: 'rgba(239, 68, 68, 0.38)',
            background: 'linear-gradient(135deg, rgba(239,68,68,0.08), rgba(17,25,44,0.96))',
          }}
        >
          <div className="card-header">
            <div>
              <div className="card-title">
                <ShieldAlert size={18} color="#f87171" />
                #1 Priority Early Warning: {topRisk.line_name} ({topRisk.disruption_type})
              </div>
              <div className="card-subtitle">{topRisk.explanation}</div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <RiskBadge level={topRisk.risk_level} />
              <span className="badge badge-info">Priority {topRisk.priority_score}/100</span>
            </div>
          </div>

          <div className="grid-4" style={{ marginTop: 8 }}>
            <div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>1. Detect Early</div>
              <div style={{ fontSize: '0.84rem', marginTop: 3 }}>
                {Math.round(topRisk.risk_probability * 100)}% disruption probability • {topRisk.root_cause.operational_signals[0]}
              </div>
            </div>
            <div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>2. Understand Impact</div>
              <div style={{ fontSize: '0.84rem', marginTop: 3 }}>
                Est. {topRisk.impact.estimated_production_loss_units} lost units • {topRisk.impact.estimated_downtime_hours}h downtime •{' '}
                ${topRisk.impact.estimated_cost_impact_usd.toLocaleString()}
              </div>
            </div>
            <div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>3. Prioritize Risk</div>
              <div style={{ fontSize: '0.84rem', marginTop: 3 }}>
                Ranked #1 ({topRisk.impact.delivery_delay_risk_pct}% SLA delay risk)
              </div>
            </div>
            <div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>4. Recommend Action</div>
              <div style={{ fontSize: '0.84rem', marginTop: 3, color: '#67e8f9' }}>
                {topRisk.recommendations[0]?.action}
              </div>
            </div>
          </div>
          <div style={{ marginTop: 14, display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button className="btn btn-primary btn-sm" onClick={() => onNavigate('impact')}>
              Inspect Root Cause &amp; Impact <ArrowRight size={14} />
            </button>
            <button className="btn btn-sm" onClick={() => onNavigate('alerts')}>
              Manage Alerts &amp; Escalations
            </button>
            <button className="btn btn-sm" onClick={() => onNavigate('assistant')}>
              Ask PlantGuard Assistant
            </button>
          </div>
        </div>
      )}

      {/* Charts Row */}
      <div className="grid-2-wide">
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">
                <Factory size={17} color="#06b6d4" /> Production Output vs. Target by Line
              </div>
              <div className="card-subtitle">Actual vs. shift target units and disruption risk probability</div>
            </div>
          </div>
          <div style={{ width: '100%', height: 270 }}>
            <ResponsiveContainer>
              <BarChart data={lineComparison}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="line" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <Bar dataKey="target" name="Target Units" fill="#334155" radius={[6, 6, 0, 0]} />
                <Bar dataKey="actual" name="Actual Output" fill="#06b6d4" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">
                <Gauge size={17} color="#3b82f6" /> Prioritized Disruption Queue
              </div>
              <div className="card-subtitle">Ranked by Probability, Severity, Production, Delivery &amp; Cost</div>
            </div>
            <button className="btn btn-sm" onClick={() => onNavigate('prediction')}>
              ML Details
            </button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {prioritized_risks.map((r, idx) => (
              <div
                key={r.line_id}
                style={{
                  padding: '11px 13px',
                  borderRadius: 10,
                  background: 'var(--bg-elevated)',
                  border: '1px solid var(--border-subtle)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 12,
                }}
              >
                <div style={{ minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span className="mono" style={{ fontSize: '0.75rem', color: '#67e8f9', fontWeight: 700 }}>
                      #{idx + 1}
                    </span>
                    <strong style={{ fontSize: '0.86rem' }}>{r.line_id}</strong>
                    <RiskBadge level={r.risk_level} />
                  </div>
                  <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', marginTop: 3 }}>
                    {r.disruption_type} • Loss: {r.impact.estimated_production_loss_units}u • $
                    {r.impact.estimated_cost_impact_usd.toLocaleString()}
                  </div>
                </div>
                <div style={{ textAlign: 'right', flexShrink: 0 }}>
                  <div style={{ fontSize: '0.98rem', fontWeight: 800, color: riskColor(r.risk_level) }}>
                    {r.priority_score}
                  </div>
                  <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>Priority Score</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Line Health Summary & Recent Alerts */}
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div className="card-title">
              <Activity size={17} color="#10b981" /> Production Line Status Matrix
            </div>
            <button className="btn btn-sm" onClick={() => onNavigate('production')}>
              Full Telemetry
            </button>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Line</th>
                  <th>Status</th>
                  <th>Output / Target</th>
                  <th>Risk Prob.</th>
                  <th>Order SLA</th>
                </tr>
              </thead>
              <tbody>
                {lines.map((l) => (
                  <tr key={l.line_id}>
                    <td>
                      <div style={{ fontWeight: 700 }}>{l.line_id}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{l.machine_id}</div>
                    </td>
                    <td>
                      <StatusBadge status={l.status} />
                    </td>
                    <td>
                      {l.actual_output} / {l.target_output}
                    </td>
                    <td style={{ fontWeight: 700, color: riskColor(l.prediction?.risk_level) }}>
                      {Math.round((l.prediction?.risk_probability || 0) * 100)}%
                    </td>
                    <td>
                      <div>{l.order_priority}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        Due in {l.delivery_deadline_hours}h
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div className="card-title">
              <AlertTriangle size={17} color="#f59e0b" /> Open Alerts &amp; Data Ingestion
            </div>
            <button className="btn btn-sm" onClick={() => onNavigate('alerts')}>
              Open Queue ({openAlerts.length})
            </button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {openAlerts.slice(0, 3).map((a) => (
              <div
                key={a.id}
                style={{
                  padding: '10px 12px',
                  borderRadius: 10,
                  background: 'rgba(15, 23, 42, 0.7)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <strong style={{ fontSize: '0.84rem' }}>{a.title}</strong>
                  <RiskBadge level={a.severity} />
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', marginTop: 4 }}>
                  {a.recommended_intervention}
                </div>
                <div style={{ fontSize: '0.71rem', color: '#67e8f9', marginTop: 4 }}>
                  Team: {a.responsible_team} • {a.escalation_status}
                </div>
              </div>
            ))}
            {openAlerts.length === 0 && (
              <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
                All operational alerts have been resolved.
              </div>
            )}
            {upload_batches.length > 0 && (
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', paddingTop: 6, borderTop: '1px solid var(--border-subtle)' }}>
                Latest CSV Batch: <span className="mono">{upload_batches[0].filename}</span> — {upload_batches[0].summary}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Temperature Early-Warning Signal Trend */}
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">Early-Warning Thermal Signal Drift (12-Hour Telemetry)</div>
            <div className="card-subtitle">Rising temperature slopes trigger pre-failure Random Forest risk alerts</div>
          </div>
        </div>
        <div style={{ width: '100%', height: 240 }}>
          <ResponsiveContainer>
            <AreaChart data={telemetry_series}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
              <XAxis dataKey="time_label" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} domain={[55, 105]} unit="°C" />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend />
              <ReferenceLine y={85} stroke="#f59e0b" strokeDasharray="4 4" label={{ value: 'Warning 85°C', fill: '#fbbf24', fontSize: 11 }} />
              {lines.map((l) => (
                <Area
                  key={l.line_id}
                  type="monotone"
                  dataKey={`${l.line_id}_temp`}
                  name={`${l.line_id} Temp`}
                  stroke={LINE_COLORS[l.line_id] || '#3b82f6'}
                  fill={LINE_COLORS[l.line_id] || '#3b82f6'}
                  fillOpacity={0.1}
                  strokeWidth={2}
                />
              ))}
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </>
  );
}

export function ProductionMonitoringView({ data }) {
  const { lines, telemetry_series, downtime_by_reason } = data;

  return (
    <>
      <div className="grid-4">
        {lines.map((l) => {
          const pct = Math.min(100, Math.round((l.actual_output / Math.max(l.target_output, 1)) * 100));
          return (
            <div className="card" key={l.line_id}>
              <div className="card-header" style={{ marginBottom: 8 }}>
                <strong>{l.line_id}</strong>
                <StatusBadge status={l.status} />
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: 8 }}>{l.line_name}</div>
              <div style={{ fontSize: '1.3rem', fontWeight: 800 }}>
                {l.actual_output}{' '}
                <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)', fontWeight: 500 }}>
                  / {l.target_output} units
                </span>
              </div>
              <div className="progress-track" style={{ margin: '8px 0' }}>
                <div
                  className="progress-fill"
                  style={{ width: `${pct}%`, background: pct >= 90 ? '#10b981' : pct >= 75 ? '#06b6d4' : '#f97316' }}
                />
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--text-secondary)' }}>
                Attainment: {pct}% • Total Downtime: {l.total_downtime_minutes} min
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Hourly Production Output by Line</div>
              <div className="card-subtitle">Time-series output trajectory across active lines</div>
            </div>
          </div>
          <div style={{ width: '100%', height: 280 }}>
            <ResponsiveContainer>
              <LineChart data={telemetry_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="time_label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                {lines.map((l) => (
                  <Line
                    key={l.line_id}
                    type="monotone"
                    dataKey={`${l.line_id}_output`}
                    name={`${l.line_id} Output`}
                    stroke={LINE_COLORS[l.line_id] || '#06b6d4'}
                    strokeWidth={2.2}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Downtime by Normalized Root Reason</div>
              <div className="card-subtitle">Automated NLP mapping from raw operator logs &amp; issue notes</div>
            </div>
          </div>
          <div style={{ width: '100%', height: 280 }}>
            <ResponsiveContainer>
              <BarChart data={downtime_by_reason} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" stroke="#94a3b8" fontSize={11} unit="m" />
                <YAxis dataKey="reason" type="category" stroke="#cbd5e1" fontSize={11} width={150} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="minutes" name="Downtime (min)" fill="#3b82f6" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">Order Demand &amp; Textual Issue Notes Log</div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Line / Order</th>
                <th>Demand vs. Target</th>
                <th>Delivery Commit</th>
                <th>Normalized Downtime Reason</th>
                <th>Latest Operator Note</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => {
                const t = l.latest_telemetry || {};
                return (
                  <tr key={l.line_id}>
                    <td>
                      <strong>{l.line_id}</strong>
                      <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>{l.active_order_id}</div>
                    </td>
                    <td>
                      {t.demand_units} / {l.target_output} units ({Math.round((t.demand_units / Math.max(l.target_output, 1)) * 100)}%)
                    </td>
                    <td>
                      <RiskBadge level={l.order_priority} />{' '}
                      <span style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', marginLeft: 4 }}>
                        {l.delivery_deadline_hours}h left
                      </span>
                    </td>
                    <td>{t.downtime_reason_norm || 'None'}</td>
                    <td style={{ maxWidth: 320, fontSize: '0.8rem', color: '#cbd5e1' }}>{t.issue_note || '—'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export function MachineHealthView({ data }) {
  const { lines, telemetry_series } = data;

  return (
    <>
      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">
                <Cpu size={17} color="#ef4444" /> Machine Temperature Time-Series (°C)
              </div>
              <div className="card-subtitle">Thermal runaway detection threshold at 85°C</div>
            </div>
          </div>
          <div style={{ width: '100%', height: 270 }}>
            <ResponsiveContainer>
              <LineChart data={telemetry_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="time_label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} domain={[55, 105]} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <ReferenceLine y={85} stroke="#ef4444" strokeDasharray="4 4" />
                {lines.map((l) => (
                  <Line
                    key={l.line_id}
                    type="monotone"
                    dataKey={`${l.line_id}_temp`}
                    name={`${l.machine_id} (${l.line_id})`}
                    stroke={LINE_COLORS[l.line_id] || '#3b82f6'}
                    strokeWidth={2.3}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">
                <Activity size={17} color="#f59e0b" /> Spindle Vibration Trend (mm/s)
              </div>
              <div className="card-subtitle">ISO bearing wear warning threshold at 3.5 mm/s</div>
            </div>
          </div>
          <div style={{ width: '100%', height: 270 }}>
            <ResponsiveContainer>
              <LineChart data={telemetry_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="time_label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <ReferenceLine y={3.5} stroke="#f59e0b" strokeDasharray="4 4" />
                {lines.map((l) => (
                  <Line
                    key={l.line_id}
                    type="monotone"
                    dataKey={`${l.line_id}_vib`}
                    name={`${l.machine_id} Vib`}
                    stroke={LINE_COLORS[l.line_id] || '#06b6d4'}
                    strokeWidth={2.3}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">Machine Telemetry &amp; Downtime Diagnostics</div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Machine ID</th>
                <th>Production Line</th>
                <th>Status</th>
                <th>Current Temp</th>
                <th>Vibration</th>
                <th>12h Downtime</th>
                <th>Raw / Normalized Reason</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => {
                const t = l.latest_telemetry || {};
                const tempHigh = Number(t.machine_temp_c) >= 85;
                const vibHigh = Number(t.vibration_mm_s) >= 3.5;
                return (
                  <tr key={l.line_id}>
                    <td className="mono" style={{ fontWeight: 700 }}>{l.machine_id}</td>
                    <td>{l.line_name}</td>
                    <td><StatusBadge status={t.machine_status} /></td>
                    <td style={{ color: tempHigh ? '#f87171' : '#e2e8f0', fontWeight: tempHigh ? 700 : 500 }}>
                      {t.machine_temp_c}°C
                    </td>
                    <td style={{ color: vibHigh ? '#fb923c' : '#e2e8f0', fontWeight: vibHigh ? 700 : 500 }}>
                      {t.vibration_mm_s} mm/s
                    </td>
                    <td>{l.total_downtime_minutes} min</td>
                    <td>
                      <div>{t.downtime_reason_norm}</div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Raw: {t.downtime_reason_raw}</div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export function MaterialAvailabilityView({ data }) {
  const { lines } = data;
  const matChart = lines.map((l) => {
    const t = l.latest_telemetry || {};
    return {
      line: l.line_id,
      available: Number(t.material_stock_units || 0),
      required: Number(t.material_required_units || 0),
      delay: Number(t.material_delay_hours || 0),
    };
  });

  return (
    <>
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <Boxes size={17} color="#06b6d4" /> Available Stock vs. Shift Required Quantity
            </div>
            <div className="card-subtitle">Identifies lines approaching stockout starvation before stoppage occurs</div>
          </div>
        </div>
        <div style={{ width: '100%', height: 280 }}>
          <ResponsiveContainer>
            <BarChart data={matChart}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
              <XAxis dataKey="line" stroke="#94a3b8" fontSize={12} />
              <YAxis stroke="#94a3b8" fontSize={12} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend />
              <Bar dataKey="required" name="Required Units" fill="#475569" radius={[6, 6, 0, 0]} />
              <Bar dataKey="available" name="Available Stock" radius={[6, 6, 0, 0]}>
                {matChart.map((entry) => (
                  <Cell
                    key={entry.line}
                    fill={entry.available < entry.required * 0.75 ? '#ef4444' : entry.available < entry.required ? '#f97316' : '#10b981'}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">Material Inventory &amp; Stockout Risk Breakdown</div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Line</th>
                <th>Critical Material</th>
                <th>Available / Required</th>
                <th>Coverage</th>
                <th>Supplier Delay</th>
                <th>Stockout Risk</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => {
                const t = l.latest_telemetry || {};
                const cov = (Number(t.material_stock_units || 0) / Math.max(Number(t.material_required_units || 1), 1)) * 100;
                const stockRisk = cov < 65 ? 'CRITICAL' : cov < 90 || Number(t.material_delay_hours) >= 4 ? 'HIGH' : cov < 105 ? 'MEDIUM' : 'LOW';
                return (
                  <tr key={l.line_id}>
                    <td><strong>{l.line_id}</strong></td>
                    <td>{t.material_name}</td>
                    <td>{t.material_stock_units} / {t.material_required_units}</td>
                    <td style={{ fontWeight: 700 }}>{cov.toFixed(0)}%</td>
                    <td>{t.material_delay_hours} hrs</td>
                    <td><RiskBadge level={stockRisk} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export function QualityMonitoringView({ data }) {
  const { lines, telemetry_series } = data;

  return (
    <>
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <CheckCircle2 size={17} color="#10b981" /> Defect Rate Trajectory (%) vs. Upper Control Limit (2.5%)
            </div>
            <div className="card-subtitle">Tracks progressive quality drift across lines before scrap escalates</div>
          </div>
        </div>
        <div style={{ width: '100%', height: 280 }}>
          <ResponsiveContainer>
            <LineChart data={telemetry_series}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
              <XAxis dataKey="time_label" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} unit="%" />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend />
              <ReferenceLine y={2.5} stroke="#f59e0b" strokeDasharray="4 4" label={{ value: 'UCL 2.5%', fill: '#fbbf24', fontSize: 11 }} />
              {lines.map((l) => (
                <Line
                  key={l.line_id}
                  type="monotone"
                  dataKey={`${l.line_id}_defect`}
                  name={`${l.line_id} Defect %`}
                  stroke={LINE_COLORS[l.line_id] || '#06b6d4'}
                  strokeWidth={2.3}
                  dot={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid-4">
        {lines.map((l) => {
          const t = l.latest_telemetry || {};
          const defect = Number(t.defect_rate_pct || 0);
          return (
            <div className="card" key={l.line_id}>
              <div className="card-header" style={{ marginBottom: 6 }}>
                <strong>{l.line_id}</strong>
                <StatusBadge status={t.inspection_result} />
              </div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, color: defect > 3.5 ? '#f87171' : defect > 2.2 ? '#fbbf24' : '#34d399' }}>
                {defect}%
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', marginTop: 4 }}>
                Latest Defect Rate • 12h Avg: {l.avg_defect_rate_pct}%
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', marginTop: 8 }}>
                {t.issue_note || 'No quality deviations logged.'}
              </div>
            </div>
          );
        })}
      </div>
    </>
  );
}

export function WorkforceMonitoringView({ data }) {
  const { lines } = data;
  const staffData = lines.map((l) => {
    const t = l.latest_telemetry || {};
    return {
      line: l.line_id,
      available: Number(t.worker_available || 0),
      required: Number(t.worker_required || 0),
      absenteeism: Number(t.absenteeism_pct || 0),
    };
  });

  return (
    <>
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <Users size={17} color="#3b82f6" /> Active Shift Operator Availability vs. Required Headcount
            </div>
            <div className="card-subtitle">Detects shift understaffing and absenteeism bottlenecks</div>
          </div>
        </div>
        <div style={{ width: '100%', height: 270 }}>
          <ResponsiveContainer>
            <BarChart data={staffData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
              <XAxis dataKey="line" stroke="#94a3b8" fontSize={12} />
              <YAxis stroke="#94a3b8" fontSize={12} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend />
              <Bar dataKey="required" name="Required Operators" fill="#475569" radius={[6, 6, 0, 0]} />
              <Bar dataKey="available" name="Available Operators" fill="#06b6d4" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title">Shift Schedules &amp; Absenteeism Matrix</div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Line</th>
                <th>Active Shift</th>
                <th>Available / Required</th>
                <th>Absenteeism Rate</th>
                <th>Staffing Status</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => {
                const t = l.latest_telemetry || {};
                const gap = Number(t.worker_required || 0) - Number(t.worker_available || 0);
                const level = gap >= 3 || Number(t.absenteeism_pct) >= 25 ? 'HIGH' : gap >= 1 ? 'MEDIUM' : 'LOW';
                return (
                  <tr key={l.line_id}>
                    <td><strong>{l.line_id}</strong> — {l.line_name}</td>
                    <td>{t.shift_name}</td>
                    <td>{t.worker_available} / {t.worker_required} operators</td>
                    <td style={{ fontWeight: 700, color: Number(t.absenteeism_pct) >= 15 ? '#fbbf24' : '#34d399' }}>
                      {t.absenteeism_pct}%
                    </td>
                    <td><RiskBadge level={level} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
