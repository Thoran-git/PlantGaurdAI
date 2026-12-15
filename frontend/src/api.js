const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data.detail) msg = data.detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getDashboard: () => request('/dashboard'),
  simulatePrediction: (payload) =>
    request('/predict/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  loadScenario: (scenario) =>
    request(`/data/load-scenario?scenario=${encodeURIComponent(scenario)}`, {
      method: 'POST',
    }),
  uploadCsv: async (file, replaceExisting = true) => {
    const formData = new FormData();
    formData.append('file', file);
    return request(`/upload-csv?replace_existing=${replaceExisting}`, {
      method: 'POST',
      body: formData,
    });
  },
  acknowledgeAlert: (id) => request(`/alerts/${id}/acknowledge`, { method: 'POST' }),
  resolveAlert: (id) => request(`/alerts/${id}/resolve`, { method: 'POST' }),
  escalateAlert: (id) => request(`/alerts/${id}/escalate`, { method: 'POST' }),
  askAssistant: (question) =>
    request('/assistant/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    }),
};
