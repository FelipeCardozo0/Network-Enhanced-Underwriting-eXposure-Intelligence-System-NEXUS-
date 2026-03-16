import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getPoolMetrics } from '../api/pool';
import { PoolMetricsResponse } from '../api/types';
import { WaterfallChart } from '../components/Pool/WaterfallChart';
import { AlertCard } from '../components/Alerts/AlertCard';

export default function FIDCPool() {
  const { fidcId } = useParams<{ fidcId: string }>();
  const [pool, setPool] = useState<PoolMetricsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!fidcId) return;
    getPoolMetrics(fidcId)
      .then(setPool)
      .catch(err => setError(err.message))
      .finally(() => setLoading(false));
  }, [fidcId]);

  if (loading) return <div style={{ padding: 40, color: '#8fa0bb' }}>Loading pool data...</div>;
  if (error) return <div style={{ padding: 40, color: '#C0392B' }}>Error: {error}</div>;
  if (!pool) return null;

  return (
    <div style={{ background: '#0f1117', minHeight: '100vh', padding: '24px 32px', color: '#e8ecf0' }}>
      <div style={{ marginBottom: 24 }}>
        <Link to="/" style={{ color: '#8fa0bb', textDecoration: 'none', fontSize: 12 }}>← Dashboard</Link>
        <h1 style={{ fontSize: 18, fontWeight: 700, color: '#C9A84C', marginTop: 4 }}>
          {pool.fund_name}
        </h1>
        <div style={{ color: '#8fa0bb', fontSize: 12 }}>CNPJ: {pool.cnpj_fundo} | As of {pool.as_of_date}</div>
      </div>

      {/* Key metrics */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 12, marginBottom: 20 }}>
        {[
          { label: 'PL Total', value: `R$ ${(pool.pl_total_brl / 1e6).toFixed(1)}M` },
          { label: 'Subordination', value: `${(pool.subordination_ratio * 100).toFixed(1)}%`, color: pool.subordination_ratio < 0.10 ? '#C0392B' : '#1A6B3A' },
          { label: 'Inadimpl. 90d', value: `${(pool.inadimplencia_90d_current * 100).toFixed(2)}%`, color: pool.inadimplencia_90d_current > 0.05 ? '#F39C12' : '#1A6B3A' },
          { label: 'Excess Spread', value: `${(pool.excess_spread_annualized * 100).toFixed(2)}%`, color: pool.excess_spread_annualized < 0.01 ? '#C0392B' : '#1A6B3A' },
          { label: 'HHI Conc.', value: pool.concentration_hhi.toFixed(3) },
        ].map((m, i) => (
          <div key={i} style={{ background: '#1a2035', borderRadius: 8, padding: '12px 16px', border: '1px solid #2d3a5a' }}>
            <div style={{ fontSize: 20, fontWeight: 700, color: (m as any).color || '#C9A84C' }}>{m.value}</div>
            <div style={{ fontSize: 10, color: '#8fa0bb', marginTop: 2, textTransform: 'uppercase', letterSpacing: 0.5 }}>{m.label}</div>
          </div>
        ))}
      </div>

      {/* Waterfall chart */}
      {pool.waterfall_simulation && pool.waterfall_simulation.length > 0 && (
        <div style={{ marginBottom: 20 }}>
          <WaterfallChart data={pool.waterfall_simulation} />
        </div>
      )}

      {/* Inadimplência forecast */}
      {pool.inadimplencia_forecast.length > 0 && (
        <div style={{ background: '#1a2035', borderRadius: 8, padding: '16px', marginBottom: 20 }}>
          <h3 style={{ fontSize: 13, color: '#C9A84C', marginBottom: 12 }}>Inadimplência Forecast (3 months)</h3>
          <div style={{ display: 'flex', gap: 16 }}>
            {pool.inadimplencia_forecast.map(f => (
              <div key={f.month_offset} style={{ textAlign: 'center', flex: 1, background: '#0f1117', borderRadius: 6, padding: '12px 8px' }}>
                <div style={{ fontSize: 18, fontWeight: 700, color: f.forecast > 0.05 ? '#F39C12' : '#1A6B3A' }}>
                  {(f.forecast * 100).toFixed(2)}%
                </div>
                <div style={{ fontSize: 10, color: '#8fa0bb', marginTop: 2 }}>Month +{f.month_offset}</div>
                <div style={{ fontSize: 10, color: '#636366', marginTop: 4 }}>
                  [{(f.low * 100).toFixed(1)}% – {(f.high * 100).toFixed(1)}%]
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Active alerts */}
      {pool.active_alerts.length > 0 && (
        <div>
          <h3 style={{ fontSize: 13, color: '#C9A84C', marginBottom: 12 }}>Active Alerts</h3>
          {pool.active_alerts.map(alert => <AlertCard key={alert.alert_id} alert={alert} />)}
        </div>
      )}
    </div>
  );
}
