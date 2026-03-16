import React from 'react';
import { AlertResponse, AlertSeverity } from '../../api/types';

interface AlertCardProps {
  alert: AlertResponse;
  onAcknowledge?: (alertId: string) => void;
}

const SEVERITY_STYLES: Record<AlertSeverity, { border: string; bg: string; label: string }> = {
  IMMEDIATE:  { border: '#C0392B', bg: '#2a1515', label: 'IMMEDIATE' },
  HEIGHTENED: { border: '#F39C12', bg: '#2a2015', label: 'HEIGHTENED' },
  WATCH:      { border: '#3498DB', bg: '#151e2a', label: 'WATCH' },
};

export function AlertCard({ alert, onAcknowledge }: AlertCardProps) {
  const style = SEVERITY_STYLES[alert.severity];
  const date = new Date(alert.triggered_at).toLocaleString();

  return (
    <div style={{
      border: `1px solid ${style.border}`,
      background: style.bg,
      borderRadius: 6,
      padding: '12px 14px',
      marginBottom: 8,
      opacity: alert.acknowledged ? 0.6 : 1,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
        <span style={{
          background: style.border, color: 'white', borderRadius: 4,
          padding: '2px 8px', fontSize: 10, fontWeight: 700, letterSpacing: 1,
        }}>
          {style.label}
        </span>
        <span style={{ color: '#8fa0bb', fontSize: 10 }}>{date}</span>
      </div>

      <div style={{ fontWeight: 600, color: '#e8ecf0', fontSize: 13, marginBottom: 4 }}>
        {alert.entity_name}
      </div>
      <div style={{ color: '#C9A84C', fontSize: 11, marginBottom: 6 }}>
        {alert.trigger_type.replace(/_/g, ' ')}
      </div>
      <div style={{ color: '#c8d4e8', fontSize: 12, lineHeight: 1.5, marginBottom: 8 }}>
        {alert.description}
      </div>
      <div style={{ color: '#8fa0bb', fontSize: 11, fontStyle: 'italic' }}>
        → {alert.recommended_action}
      </div>

      {!alert.acknowledged && onAcknowledge && (
        <button
          onClick={() => onAcknowledge(alert.alert_id)}
          style={{
            marginTop: 10, background: 'transparent', border: `1px solid ${style.border}`,
            color: style.border, borderRadius: 4, padding: '4px 12px', cursor: 'pointer',
            fontSize: 11,
          }}
        >
          Acknowledge
        </button>
      )}
      {alert.acknowledged && (
        <div style={{ marginTop: 6, color: '#8fa0bb', fontSize: 10 }}>
          ✓ Acknowledged{alert.acknowledged_by ? ` by ${alert.acknowledged_by}` : ''}
        </div>
      )}
    </div>
  );
}
