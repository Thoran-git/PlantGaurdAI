import React from 'react';

export function RiskBadge({ level }) {
  const norm = String(level || 'LOW').toUpperCase();
  const cls =
    norm === 'CRITICAL'
      ? 'badge-critical'
      : norm === 'HIGH'
      ? 'badge-high'
      : norm === 'MEDIUM'
      ? 'badge-medium'
      : 'badge-low';

  return <span className={`badge ${cls}`}>{norm}</span>;
}

export function StatusBadge({ status }) {
  const norm = String(status || 'RUNNING').toUpperCase();
  const cls =
    norm.includes('CRITICAL') || norm === 'FAIL' || norm === 'ACTIVE'
      ? 'badge-critical'
      : norm.includes('WARN') || norm === 'DEGRADED' || norm === 'REWORK' || norm === 'ACKNOWLEDGED'
      ? 'badge-high'
      : norm === 'RESOLVED' || norm === 'PASS' || norm === 'RUNNING'
      ? 'badge-low'
      : 'badge-info';

  return <span className={`badge ${cls}`}>{norm}</span>;
}

export function riskColor(level) {
  switch (String(level || '').toUpperCase()) {
    case 'CRITICAL':
      return '#ef4444';
    case 'HIGH':
      return '#f97316';
    case 'MEDIUM':
      return '#f59e0b';
    default:
      return '#10b981';
  }
}
