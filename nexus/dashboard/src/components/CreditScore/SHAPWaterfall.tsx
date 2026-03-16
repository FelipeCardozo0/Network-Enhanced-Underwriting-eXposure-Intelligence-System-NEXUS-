import React from 'react';
import {
  BarChart, Bar, Cell, XAxis, YAxis, Tooltip, ReferenceLine, ResponsiveContainer,
} from 'recharts';
import { SHAPWaterfallEntry } from '../../api/types';

interface SHAPWaterfallProps {
  baseValue: number;
  features: SHAPWaterfallEntry[];
  pdEstimate: number;
}

const POSITIVE_COLOR = '#C0392B';
const NEGATIVE_COLOR = '#1A6B3A';
const NEUTRAL_COLOR = '#7F8C8D';

const CustomTooltip = ({ active, payload }: any) => {
  if (!active || !payload?.[0]) return null;
  const d = payload[0].payload as SHAPWaterfallEntry;
  return (
    <div style={{
      background: '#1a2035', border: '1px solid #2d3a5a', borderRadius: 6,
      padding: '10px 14px', fontSize: 12, color: '#e8ecf0',
    }}>
      <div style={{ fontWeight: 'bold', marginBottom: 4 }}>{d.plain_language || d.feature}</div>
      <div>Contribution: <b style={{ color: d.shap > 0 ? POSITIVE_COLOR : NEGATIVE_COLOR }}>
        {d.shap > 0 ? '+' : ''}{(d.shap * 10000).toFixed(0)} bps
      </b></div>
      <div>Feature value: <b>{typeof d.feature_value === 'number' ? d.feature_value.toFixed(3) : d.feature_value}</b></div>
    </div>
  );
};

export function SHAPWaterfall({ baseValue, features, pdEstimate }: SHAPWaterfallProps) {
  const top10 = features.slice(0, 10);

  return (
    <div style={{ background: '#1a2035', borderRadius: 8, padding: '20px 16px' }}>
      <h3 style={{ color: '#C9A84C', fontSize: 14, marginBottom: 4 }}>Credit Score Attribution</h3>
      <p style={{ color: '#8fa0bb', fontSize: 12, marginBottom: 16 }}>
        How each factor contributes to the PD estimate of{' '}
        <b style={{ color: '#e8ecf0' }}>{(pdEstimate * 100).toFixed(1)}%</b>
      </p>
      <ResponsiveContainer width="100%" height={360}>
        <BarChart data={top10} layout="vertical" margin={{ left: 8, right: 40, top: 4, bottom: 4 }}>
          <XAxis
            type="number"
            domain={[-0.05, 0.15]}
            tickFormatter={(v) => `${(v * 100).toFixed(1)}%`}
            tick={{ fontSize: 10, fill: '#8fa0bb' }}
          />
          <YAxis
            type="category"
            dataKey="plain_language"
            width={170}
            tick={{ fontSize: 11, fill: '#c8d4e8' }}
          />
          <Tooltip content={<CustomTooltip />} />
          <ReferenceLine
            x={baseValue}
            stroke="#2B6CB0"
            strokeDasharray="4 2"
            label={{ value: 'Base', position: 'top', fontSize: 10, fill: '#8fa0bb' }}
          />
          <Bar dataKey="shap" radius={[0, 3, 3, 0]}>
            {top10.map((entry, index) => (
              <Cell
                key={index}
                fill={entry.shap > 0 ? POSITIVE_COLOR : entry.shap < 0 ? NEGATIVE_COLOR : NEUTRAL_COLOR}
                fillOpacity={0.85}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <div style={{ display: 'flex', gap: 20, marginTop: 12, fontSize: 11, color: '#8fa0bb' }}>
        <span>
          <span style={{ display: 'inline-block', width: 10, height: 10, background: POSITIVE_COLOR, borderRadius: 2, marginRight: 4 }} />
          Increases PD (risk)
        </span>
        <span>
          <span style={{ display: 'inline-block', width: 10, height: 10, background: NEGATIVE_COLOR, borderRadius: 2, marginRight: 4 }} />
          Decreases PD (protective)
        </span>
      </div>
    </div>
  );
}
