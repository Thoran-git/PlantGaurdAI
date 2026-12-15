import React, { useState } from 'react';
import { CheckCircle2, FileSpreadsheet, Upload, X } from 'lucide-react';
import { api } from '../api';

export function CsvUploadModal({ isOpen, onClose, onUploadSuccess }) {
  const [file, setFile] = useState(null);
  const [replaceExisting, setReplaceExisting] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  if (!isOpen) return null;

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      setError('Please select a CSV file first.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const res = await api.uploadCsv(file, replaceExisting);
      setResult(res.batch);
      onUploadSuccess(res.dashboard);
    } catch (err) {
      setError(err.message || 'CSV upload failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="card-header" style={{ marginBottom: 10 }}>
          <div className="card-title">
            <FileSpreadsheet size={18} color="#06b6d4" />
            Upload Operational Telemetry CSV
          </div>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={14} />
          </button>
        </div>

        <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: 14 }}>
          Ingests structured production logs, machine readings, material stock, quality, workforce shifts, and issue notes.
          Automatically imputes missing values, normalizes timestamps & downtime reasons, and re-runs Random Forest predictions.
        </p>

        <form onSubmit={handleUpload} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <label
            style={{
              border: '1.5px dashed rgba(6, 182, 212, 0.45)',
              borderRadius: 12,
              padding: 20,
              textAlign: 'center',
              cursor: 'pointer',
              background: 'rgba(6, 182, 212, 0.04)',
            }}
          >
            <Upload size={24} color="#06b6d4" style={{ marginBottom: 6 }} />
            <div style={{ fontSize: '0.86rem', fontWeight: 600 }}>
              {file ? file.name : 'Click to choose a .csv dataset'}
            </div>
            <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)', marginTop: 4 }}>
              Sample files available in <span className="mono">sample_data/</span>
            </div>
            <input
              type="file"
              accept=".csv"
              style={{ display: 'none' }}
              onChange={(e) => {
                setFile(e.target.files?.[0] || null);
                setError('');
                setResult(null);
              }}
            />
          </label>

          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            <input
              type="checkbox"
              checked={replaceExisting}
              onChange={(e) => setReplaceExisting(e.target.checked)}
            />
            Replace existing plant telemetry with this batch (recommended for scenario testing)
          </label>

          {error && (
            <div className="warning-banner" style={{ borderColor: 'rgba(239,68,68,0.4)', color: '#fca5a5' }}>
              {error}
            </div>
          )}

          {result && (
            <div className="notice-banner" style={{ borderColor: 'rgba(16,185,129,0.4)', color: '#6ee7b7' }}>
              <CheckCircle2 size={16} />
              <div>
                <div style={{ fontWeight: 700 }}>Batch {result.batch_id} Processed</div>
                <div>{result.summary}</div>
              </div>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
            <button type="button" className="btn" onClick={onClose}>
              Close
            </button>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              <Upload size={14} />
              {loading ? 'Processing & Predicting...' : 'Upload & Analyze'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
