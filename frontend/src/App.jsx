import React, { useCallback, useEffect, useState } from 'react';
import { Flame, Menu, RefreshCw, RotateCcw, Upload } from 'lucide-react';
import { api } from './api';
import { CsvUploadModal } from './components/CsvUploadModal';
import { Sidebar } from './components/Sidebar';
import {
  AIRiskPredictionView,
  AssistantView,
  BusinessImpactView,
  RecommendationsAlertsView,
} from './components/ViewsIntelligence';
import {
  ExecutiveDashboardView,
  MachineHealthView,
  MaterialAvailabilityView,
  ProductionMonitoringView,
  QualityMonitoringView,
  WorkforceMonitoringView,
} from './components/ViewsOperational';

const SECTION_META = {
  executive: {
    title: 'Executive Dashboard',
    subtitle: 'Plant-wide production continuity, early-warning risk posture & cost exposure',
  },
  production: {
    title: 'Production Monitoring',
    subtitle: 'Hourly output attainment, normalized downtime reasons & order demand logs',
  },
  machines: {
    title: 'Machine Health',
    subtitle: 'Real-time thermal drift, spindle vibration telemetry & equipment status',
  },
  materials: {
    title: 'Material Availability',
    subtitle: 'Raw material inventory buffers, stockout risk & supplier replenishment delays',
  },
  quality: {
    title: 'Quality Monitoring',
    subtitle: 'Defect rate SPC trends, inspection results & scrap prevention',
  },
  workforce: {
    title: 'Workforce Monitoring',
    subtitle: 'Shift operator availability, staffing coverage ratios & absenteeism tracking',
  },
  prediction: {
    title: 'AI Risk Prediction',
    subtitle: 'Scikit-learn Random Forest early-warning classifier, feature drivers & simulator',
  },
  impact: {
    title: 'Business Impact Analysis',
    subtitle: 'Root cause reasoning, unmitigated cost exposure, assumptions & risk ranking',
  },
  alerts: {
    title: 'Recommendations & Alerts',
    subtitle: 'Condition-based preventive actions & interactive escalation workflows',
  },
  assistant: {
    title: 'PlantGuard AI Assistant',
    subtitle: 'Natural language operational intelligence grounded in live plant data',
  },
};

export default function App() {
  const [activeSection, setActiveSection] = useState('executive');
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionBusy, setActionBusy] = useState(false);
  const [error, setError] = useState('');
  const [uploadOpen, setUploadOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const fetchDashboard = useCallback(async () => {
    setError('');
    try {
      const data = await api.getDashboard();
      setDashboard(data);
    } catch (err) {
      setError(err.message || 'Unable to connect to PlantGuard AI backend.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  const handleLoadScenario = async (scenario) => {
    setActionBusy(true);
    setError('');
    try {
      const res = await api.loadScenario(scenario);
      setDashboard(res.dashboard);
    } catch (err) {
      setError(err.message || 'Failed to switch scenario.');
    } finally {
      setActionBusy(false);
    }
  };

  const openAlertsCount = dashboard
    ? dashboard.alerts.filter((a) => a.status !== 'RESOLVED').length
    : 0;

  const meta = SECTION_META[activeSection] || SECTION_META.executive;

  const renderSection = () => {
    if (!dashboard) return null;
    switch (activeSection) {
      case 'executive':
        return <ExecutiveDashboardView data={dashboard} onNavigate={setActiveSection} />;
      case 'production':
        return <ProductionMonitoringView data={dashboard} />;
      case 'machines':
        return <MachineHealthView data={dashboard} />;
      case 'materials':
        return <MaterialAvailabilityView data={dashboard} />;
      case 'quality':
        return <QualityMonitoringView data={dashboard} />;
      case 'workforce':
        return <WorkforceMonitoringView data={dashboard} />;
      case 'prediction':
        return <AIRiskPredictionView data={dashboard} />;
      case 'impact':
        return <BusinessImpactView data={dashboard} />;
      case 'alerts':
        return <RecommendationsAlertsView data={dashboard} onDashboardUpdate={setDashboard} />;
      case 'assistant':
        return <AssistantView />;
      default:
        return <ExecutiveDashboardView data={dashboard} onNavigate={setActiveSection} />;
    }
  };

  return (
    <div className="app-shell">
      <Sidebar
        activeSection={activeSection}
        onSelect={setActiveSection}
        openAlertsCount={openAlertsCount}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="mobile-menu-btn"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label="Toggle Menu"
            >
              <Menu size={18} />
            </button>
            <div>
              <div className="page-title">{meta.title}</div>
              <div className="page-subtitle">{meta.subtitle}</div>
            </div>
          </div>

          <div className="topbar-actions">
            {dashboard?.kpis?.is_synthetic_data && (
              <span className="synthetic-tag">Synthetic Simulation Data</span>
            )}
            <button
              className="btn btn-sm"
              disabled={actionBusy}
              onClick={() => handleLoadScenario('baseline')}
              title="Reset to Baseline Shift Dataset"
            >
              <RotateCcw size={14} /> Baseline
            </button>
            <button
              className="btn btn-sm btn-danger"
              disabled={actionBusy}
              onClick={() => handleLoadScenario('surge')}
              title="Simulate Escalated Multi-Line Stress Event"
            >
              <Flame size={14} /> Simulate Surge
            </button>
            <button className="btn btn-sm btn-primary" onClick={() => setUploadOpen(true)}>
              <Upload size={14} /> Upload CSV
            </button>
            <button
              className="btn btn-sm"
              disabled={loading || actionBusy}
              onClick={fetchDashboard}
              title="Refresh Dashboard"
            >
              <RefreshCw size={14} />
            </button>
          </div>
        </header>

        <main className="content-body">
          {error && (
            <div className="warning-banner" style={{ borderColor: 'rgba(239,68,68,0.45)', color: '#fca5a5' }}>
              <span>{error}</span>
              <button className="btn btn-sm" onClick={fetchDashboard} style={{ marginLeft: 'auto' }}>
                Retry
              </button>
            </div>
          )}

          {loading ? (
            <div className="card" style={{ textAlign: 'center', padding: 48, color: 'var(--text-secondary)' }}>
              Initializing PlantGuard AI telemetry and Random Forest models...
            </div>
          ) : (
            renderSection()
          )}
        </main>
      </div>

      <CsvUploadModal
        isOpen={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploadSuccess={(newDashboard) => setDashboard(newDashboard)}
      />
    </div>
  );
}
