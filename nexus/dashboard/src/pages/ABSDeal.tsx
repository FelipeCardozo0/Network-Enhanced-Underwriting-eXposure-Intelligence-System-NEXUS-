import React from 'react';
import { Link } from 'react-router-dom';

export default function ABSDeal() {
  return (
    <div style={{ background: '#0f1117', minHeight: '100vh', padding: '24px 32px', color: '#e8ecf0' }}>
      <Link to="/" style={{ color: '#8fa0bb', textDecoration: 'none', fontSize: 12 }}>← Dashboard</Link>
      <h1 style={{ fontSize: 18, color: '#C9A84C', marginTop: 8 }}>ABS Deal Analysis</h1>
      <p style={{ color: '#8fa0bb', marginTop: 12, fontSize: 13 }}>
        Query GET /v1/deal/&#123;deal_id&#125;/tranches to load shadow ratings and stress scenarios.
      </p>
    </div>
  );
}
