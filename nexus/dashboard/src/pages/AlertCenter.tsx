import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertFeed } from '../components/Alerts/AlertFeed';
import { getAlerts, acknowledgeAlert } from '../api/alerts';
import { AlertCard } from '../components/Alerts/AlertCard';
import { AlertResponse, AlertSeverity } from '../api/types';

export default function AlertCenter() {
  const [alerts, setAlerts] = useState<AlertResponse[]>([]);
  const [filter, setFilter] = useState<AlertSeverity | 'ALL'>('ALL');
  const [loading, setLoading] = useState(true);

  const loadAlerts = async () => {
    setLoading(true);
    const data = await getAlerts({ since_hours: 72, limit: 200 }).catch(() => []);
    setAlerts(data);
    setLoading(false);
  };

  useEffect(() => { loadAlerts(); }, []);

  const filtered = filter === 'ALL' ? alerts : alerts.filter(a => a.severity === filter);

  const handleAck = async (alertId: string) => {
    await acknowledgeAlert(alertId, 'analyst').catch(() => {});
    setAlerts(prev => prev.map(a => a.alert_id === alertId ? { ...a, acknowledged: true } : a));
  };

  const counts = {
    ALL: alerts.length,
    IMMEDIATE: alerts.filter(a => a.severity === 'IMMEDIATE').length,
    HEIGHTENED: alerts.filter(a => a.severity === 'HEIGHTENED').length,
    WATCH: alerts.filter(a => a.severity === 'WATCH').length,
  };

  return (
    <div style={{ background: '#0f1117', minHeight: '100vh', padding: '24px 32px', color: '#e8ecf0' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <div>
          <Link to="/" style={{ color: '#8fa0bb', textDecoration: 'none', fontSize: 12 }}>← Dashboard</Link>
          <h1 style={{ fontSize: 18, fontWeight: 700, color: '#C9A84C', marginTop: 4 }}>Alert Center</h1>
        </div>
        <button onClick={loadAlerts} style={{
          background: '#1a2035', border: '1px solid #2d3a5a', color: '#8fa0bb',
          borderRadius: 6, padding: '6px 14px', cursor: 'pointer', fontSize: 12,
        }}>
          Refresh
        </button>
      </div>

      {/* Filter tabs */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 20 }}>
        {(['ALL', 'IMMEDIATE', 'HEIGHTENED', 'WATCH'] as const).map(f => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            style={{
              background: filter === f ? '#C9A84C' : '#1a2035',
              color: filter === f ? '#0f1117' : '#8fa0bb',
              border: '1px solid #2d3a5a', borderRadius: 6,
              padding: '6px 14px', cursor: 'pointer', fontSize: 12, fontWeight: 600,
            }}
          >
            {f} ({counts[f as keyof typeof counts]})
          </button>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 20 }}>
        {/* Historical alerts list */}
        <div>
          {loading && <div style={{ color: '#8fa0bb', fontSize: 12 }}>Loading alerts...</div>}
          {!loading && filtered.length === 0 && (
            <div style={{ color: '#8fa0bb', fontSize: 12 }}>No alerts found for the selected filter.</div>
          )}
          {filtered.map(alert => (
            <AlertCard key={alert.alert_id} alert={alert} onAcknowledge={handleAck} />
          ))}
        </div>

        {/* Live stream */}
        <div style={{ background: '#1a2035', borderRadius: 8, padding: '16px', height: 'fit-content' }}>
          <AlertFeed maxAlerts={20} />
        </div>
      </div>
    </div>
  );
}
