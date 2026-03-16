import React, { useEffect, useRef, useState } from 'react';
import { AlertResponse } from '../../api/types';
import { AlertCard } from './AlertCard';
import { WS_BASE } from '../../api/client';

interface AlertFeedProps {
  maxAlerts?: number;
}

export function AlertFeed({ maxAlerts = 50 }: AlertFeedProps) {
  const [alerts, setAlerts] = useState<AlertResponse[]>([]);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<number>();

  const connect = () => {
    try {
      const ws = new WebSocket(`${WS_BASE}/v1/monitor/alerts/stream`);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        clearTimeout(reconnectTimer.current);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === 'ALERT_TRIGGERED') {
            const newAlert = msg.data as AlertResponse;
            setAlerts(prev => [newAlert, ...prev].slice(0, maxAlerts));
            // Sound for IMMEDIATE
            if (newAlert.severity === 'IMMEDIATE') {
              try { new Audio('/sounds/alert.mp3').play(); } catch {}
            }
          }
        } catch {}
      };

      ws.onclose = () => {
        setConnected(false);
        reconnectTimer.current = window.setTimeout(connect, 5000);
      };

      ws.onerror = () => {
        ws.close();
      };
    } catch {
      reconnectTimer.current = window.setTimeout(connect, 5000);
    }
  };

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, []);

  const handleAcknowledge = (alertId: string) => {
    setAlerts(prev =>
      prev.map(a => a.alert_id === alertId ? { ...a, acknowledged: true } : a)
    );
  };

  const immediateCount = alerts.filter(a => a.severity === 'IMMEDIATE' && !a.acknowledged).length;

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <h3 style={{ color: '#e8ecf0', fontSize: 14, fontWeight: 600 }}>
          Live Alerts
          {immediateCount > 0 && (
            <span style={{
              marginLeft: 8, background: '#C0392B', color: 'white',
              borderRadius: 10, padding: '1px 8px', fontSize: 11,
            }}>
              {immediateCount} CRITICAL
            </span>
          )}
        </h3>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, color: '#8fa0bb' }}>
          <div style={{
            width: 8, height: 8, borderRadius: '50%',
            background: connected ? '#1A6B3A' : '#C0392B',
            boxShadow: connected ? '0 0 6px #1A6B3A' : 'none',
          }} />
          {connected ? 'Live' : 'Reconnecting...'}
        </div>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', paddingRight: 4 }}>
        {alerts.length === 0 ? (
          <div style={{ color: '#8fa0bb', fontSize: 12, textAlign: 'center', padding: '24px 0' }}>
            {connected ? 'No active alerts — portfolio is clean ✓' : 'Connecting to alert stream...'}
          </div>
        ) : (
          alerts.map(alert => (
            <AlertCard
              key={alert.alert_id}
              alert={alert}
              onAcknowledge={handleAcknowledge}
            />
          ))
        )}
      </div>
    </div>
  );
}
