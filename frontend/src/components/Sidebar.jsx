import React from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Boxes,
  CheckCircle2,
  Cpu,
  Gauge,
  LayoutDashboard,
  ShieldAlert,
  Users,
} from 'lucide-react';

export const NAV_SECTIONS = [
  {
    group: 'Operations Overview',
    items: [
      { id: 'executive', label: 'Executive Dashboard', icon: LayoutDashboard },
      { id: 'production', label: 'Production Monitoring', icon: Activity },
    ],
  },
  {
    group: 'Telemetry & Inputs',
    items: [
      { id: 'machines', label: 'Machine Health', icon: Cpu },
      { id: 'materials', label: 'Material Availability', icon: Boxes },
      { id: 'quality', label: 'Quality Monitoring', icon: CheckCircle2 },
      { id: 'workforce', label: 'Workforce Monitoring', icon: Users },
    ],
  },
  {
    group: 'Early Warning & Action',
    items: [
      { id: 'prediction', label: 'AI Risk Prediction', icon: Gauge },
      { id: 'impact', label: 'Business Impact Analysis', icon: BarChart3 },
      { id: 'alerts', label: 'Recommendations & Alerts', icon: AlertTriangle, showAlertCount: true },
      { id: 'assistant', label: 'PlantGuard AI Assistant', icon: Bot },
    ],
  },
];

export function Sidebar({ activeSection, onSelect, openAlertsCount, mobileOpen, onCloseMobile }) {
  return (
    <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
      <div className="sidebar-brand">
        <div className="brand-row">
          <div className="brand-logo">
            <ShieldAlert size={20} strokeWidth={2.4} />
          </div>
          <div>
            <div className="brand-title">PlantGuard AI</div>
            <div className="brand-tagline">Predict. Prevent. Produce.</div>
          </div>
        </div>
        <div className="flow-pill">DETECT → IMPACT → PRIORITIZE → ACT</div>
      </div>

      <nav className="sidebar-nav">
        {NAV_SECTIONS.map((group) => (
          <div key={group.group}>
            <div className="nav-section-label">{group.group}</div>
            {group.items.map((item) => {
              const Icon = item.icon;
              const isActive = activeSection === item.id;
              return (
                <button
                  key={item.id}
                  className={`nav-btn ${isActive ? 'active' : ''}`}
                  onClick={() => {
                    onSelect(item.id);
                    onCloseMobile();
                  }}
                >
                  <span className="nav-btn-left">
                    <Icon size={16} />
                    <span>{item.label}</span>
                  </span>
                  {item.showAlertCount && openAlertsCount > 0 && (
                    <span className="nav-count">{openAlertsCount}</span>
                  )}
                </button>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div>TCS Technology Day • Manufacturing PS-1</div>
        <div style={{ color: '#94a3b8', marginTop: 2 }}>SQLite + FastAPI + Scikit-learn</div>
      </div>
    </aside>
  );
}
