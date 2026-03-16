import React from 'react';
import {
  ComposedChart, Bar, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer, ReferenceLine,
} from 'recharts';
import { WaterfallMonthResult } from '../../api/types';

interface WaterfallChartProps {
  data: WaterfallMonthResult[];
}

const COLORS = {
  expenses:         '#636366',
  seniorInterest:   '#0A1628',
  seniorPrincipal:  '#2563AB',
  subDistribution:  '#C9A84C',
  excessSpread:     '#1A6B3A',
  inadimplencia:    '#C0392B',
};

export function WaterfallChart({ data }: WaterfallChartProps) {
  const triggerMonths = data.filter(d => d.trigger_breached).map(d => d.month);

  return (
    <div style={{ background: '#1a2035', borderRadius: 8, padding: '16px' }}>
      <h3 style={{ color: '#C9A84C', fontSize: 13, marginBottom: 12 }}>
        Monthly Waterfall Cash Flows
      </h3>
      <ResponsiveContainer width="100%" height={320}>
        <ComposedChart data={data} margin={{ top: 4, right: 40, left: 8, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2d3a5a" />
          <XAxis
            dataKey="month"
            tick={{ fontSize: 10, fill: '#8fa0bb' }}
            label={{ value: 'Month', position: 'insideBottom', offset: -2, fill: '#8fa0bb', fontSize: 10 }}
          />
          <YAxis
            yAxisId="left"
            tickFormatter={(v) => `R$${(v / 1e6).toFixed(1)}M`}
            tick={{ fontSize: 10, fill: '#8fa0bb' }}
          />
          <YAxis
            yAxisId="right"
            orientation="right"
            tickFormatter={(v) => `${(v * 100).toFixed(1)}%`}
            tick={{ fontSize: 10, fill: '#8fa0bb' }}
          />
          <Tooltip
            contentStyle={{ background: '#1a2035', border: '1px solid #2d3a5a', borderRadius: 6, fontSize: 11 }}
            labelStyle={{ color: '#C9A84C' }}
          />
          <Legend
            wrapperStyle={{ fontSize: 11, color: '#8fa0bb' }}
            iconType="square"
          />

          {triggerMonths.map(m => (
            <ReferenceLine
              key={m} yAxisId="left" x={m}
              stroke="#C0392B" strokeDasharray="4 2"
              label={{ value: '⚠', position: 'top', fill: '#C0392B', fontSize: 12 }}
            />
          ))}

          <Bar yAxisId="left" dataKey="expense_deductions_brl"    name="Expenses"          stackId="a" fill={COLORS.expenses} />
          <Bar yAxisId="left" dataKey="senior_interest_paid_brl"  name="Senior Interest"   stackId="a" fill={COLORS.seniorInterest} />
          <Bar yAxisId="left" dataKey="senior_principal_paid_brl" name="Senior Principal"  stackId="a" fill={COLORS.seniorPrincipal} />
          <Bar yAxisId="left" dataKey="sub_distribution_brl"      name="Sub Distribution" stackId="a" fill={COLORS.subDistribution} />
          <Bar yAxisId="left" dataKey="excess_spread_brl"         name="Excess Spread"     stackId="a" fill={COLORS.excessSpread} />

          <Line
            yAxisId="right"
            type="monotone"
            dataKey="inadimplencia_90d_pct"
            name="Inadimplência 90d"
            stroke={COLORS.inadimplencia}
            strokeWidth={2.5}
            dot={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
      {triggerMonths.length > 0 && (
        <div style={{ color: '#C0392B', fontSize: 11, marginTop: 8 }}>
          ⚠ Covenant trigger breached at month(s): {triggerMonths.join(', ')}
        </div>
      )}
    </div>
  );
}
