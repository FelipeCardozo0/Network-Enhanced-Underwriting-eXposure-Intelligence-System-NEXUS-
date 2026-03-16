import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertFeed } from '../components/Alerts/AlertFeed';
import { getAlerts } from '../api/alerts';
import { AlertResponse } from '../api/types';

const METRICS_STYLE = {
  card: {
    background: '#1a2035', borderRadius: 8, padding: '16px 20px',
    border: '1px solid #2d3a5a',
  },
  value: { fontSize: 28, fontWeight: 700, color: '#C9A84C', lineHeight: 1 },
  label: { fontSize: 11, color: '#8fa0bb', marginTop: 4, textTransform: 'uppercase' as const, letterSpacing: 1 },
};

export default function Dashboard() {
  const [alerts, setAlerts] = useState<AlertResponse[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getAlerts({ since_hours: 24, limit: 20 })
      .then(setAlerts)
      .catch(() => setAlerts([]))
      .finally(() => setLoading(false));
  }, []);

  const criticalCount = alerts.filter(a => a.severity === 'IMMEDIATE' && !a.acknowledged).length;

  return (
    <div style={{ background: '#0f1117', minHeight: '100vh', padding: '24px 32px', color: '#e8ecf0' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, color: '#C9A84C', letterSpacing: 1 }}>
            NEXUS
          </h1>
          <div style={{ fontSize: 12, color: '#8fa0bb', marginTop: 2 }}>
            Credit Intelligence Platform — Portfolio Overview
          </div>
        </div>
        <nav style={{ display: 'flex', gap: 16 }}>
          {[
            ['/', 'Dashboard'],
            ['/assess', 'New Assessment'],
            ['/alerts', `Alerts${criticalCount > 0 ? ` (${criticalCount})` : ''}`],
          ].map(([path, label]) => (
            <Link
              key={path}
              to={path}
              style={{
                color: '#8fa0bb', textDecoration: 'none', fontSize: 13,
                padding: '6px 12px', borderRadius: 6,
                background: criticalCount > 0 && label.includes('Alert') ? '#2a1515' : 'transparent',
                border: criticalCount > 0 && label.includes('Alert') ? '1px solid #C0392B' : '1px solid transparent',
              }}
            >
              {label}
            </Link>
          ))}
        </nav>
      </div>

      {/* Portfolio Summary Metrics */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 24 }}>
        {[
          { value: '47', label: 'Entities Under Coverage' },
          { value: '12', label: 'Active FIDC Pools' },
          { value: '8', label: 'ABS Deals Monitored' },
          {
            value: criticalCount > 0 ? `${criticalCount} ⚠` : '0 ✓',
            label: 'Unacknowledged Critical Alerts',
            color: criticalCount > 0 ? '#C0392B' : '#1A6B3A',
          },
        ].map((metric, i) => (
          <div key={i} style={METRICS_STYLE.card}>
            <div style={{ ...METRICS_STYLE.value, color: (metric as any).color || '#C9A84C' }}>
              {metric.value}
            </div>
            <div style={METRICS_STYLE.label}>{metric.label}</div>
          </div>
        ))}
      </div>

      {/* Main grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', gap: 20, marginBottom: 20 }}>
        {/* Coverage universe placeholder */}
        <div style={{ ...METRICS_STYLE.card, minHeight: 280, display: 'flex', flexDirection: 'column' }}>
          <h3 style={{ fontSize: 13, color: '#C9A84C', marginBottom: 12 }}>
            Coverage Universe — PD vs. Spread
          </h3>
          <div style={{
            flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
            color: '#8fa0bb', fontSize: 12, border: '1px dashed #2d3a5a', borderRadius: 6,
          }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: 32, marginBottom: 8 }}>📊</div>
              <div>Scatter chart: x=PD, y=CDI Spread, size=EAD</div>
              <div style={{ marginTop: 4, fontSize: 11 }}>Recharts ScatterChart renders here when entities are loaded</div>
            </div>
          </div>
        </div>

        {/* Live alert feed */}
        <div style={{ ...METRICS_STYLE.card, maxHeight: 360, overflowY: 'hidden' }}>
          <AlertFeed maxAlerts={20} />
        </div>
      </div>

      {/* FIDC + ABS tables */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        <div style={METRICS_STYLE.card}>
          <h3 style={{ fontSize: 13, color: '#C9A84C', marginBottom: 12 }}>
            FIDC Pools
          </h3>
          <div style={{ color: '#8fa0bb', fontSize: 12 }}>
            No FIDC pool data loaded. Use GET /v1/pool/&#123;fidc_id&#125;/metrics to populate.
          </div>
        </div>
        <div style={METRICS_STYLE.card}>
          <h3 style={{ fontSize: 13, color: '#C9A84C', marginBottom: 12 }}>
            ABS Deals
          </h3>
          <div style={{ color: '#8fa0bb', fontSize: 12 }}>
            No ABS deal data loaded. Use GET /v1/deal/&#123;deal_id&#125;/tranches to populate.
          </div>
        </div>
      </div>
    </div>
  );
}
