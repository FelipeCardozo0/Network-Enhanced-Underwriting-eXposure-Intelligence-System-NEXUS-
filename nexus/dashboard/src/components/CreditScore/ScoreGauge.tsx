import React from 'react';
import { PDband, Decision } from '../../api/types';

interface ScoreGaugeProps {
  pd: number;
  pdBand: PDband;
  decision: Decision;
  spreadBps: number;
}

const BAND_COLORS: Record<PDband, string> = {
  VERY_LOW:  '#1A6B3A',
  LOW:       '#27AE60',
  MODERATE:  '#F39C12',
  HIGH:      '#E67E22',
  VERY_HIGH: '#C0392B',
};

const DECISION_STYLES: Record<Decision, { color: string; bg: string }> = {
  APPROVE:                 { color: '#1A6B3A', bg: '#E8F5E9' },
  APPROVE_WITH_CONDITIONS: { color: '#B7701A', bg: '#FFF8E1' },
  REFER:                   { color: '#2563AB', bg: '#E8F0FE' },
  DECLINE:                 { color: '#C0392B', bg: '#FDEDEC' },
};

export function ScoreGauge({ pd, pdBand, decision, spreadBps }: ScoreGaugeProps) {
  const color = BAND_COLORS[pdBand];
  const ds = DECISION_STYLES[decision];

  return (
    <div style={{
      background: '#1a2035', borderRadius: 10, padding: '24px 28px',
      display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20,
    }}>
      <div style={{ textAlign: 'center' }}>
        <div style={{ fontSize: 52, fontWeight: 700, color, lineHeight: 1 }}>
          {(pd * 100).toFixed(1)}%
        </div>
        <div style={{ color: '#8fa0bb', fontSize: 12, marginTop: 4 }}>1-Year PD Estimate</div>
        <div style={{
          display: 'inline-block', marginTop: 8, padding: '4px 12px',
          background: `${color}22`, color, borderRadius: 20,
          fontSize: 11, fontWeight: 600, letterSpacing: 1,
        }}>
          {pdBand.replace('_', ' ')}
        </div>
      </div>

      <div style={{ textAlign: 'center' }}>
        <div style={{
          fontSize: 22, fontWeight: 700, color: ds.color, lineHeight: 1,
          padding: '10px 16px', background: ds.bg, borderRadius: 8,
          display: 'inline-block',
        }}>
          {decision.replace(/_/g, ' ')}
        </div>
        <div style={{ color: '#8fa0bb', fontSize: 12, marginTop: 8 }}>Recommendation</div>
        {spreadBps > 0 && (
          <div style={{ color: '#C9A84C', fontSize: 14, fontWeight: 600, marginTop: 6 }}>
            CDI + {(spreadBps / 100).toFixed(2)}%
          </div>
        )}
      </div>
    </div>
  );
}
