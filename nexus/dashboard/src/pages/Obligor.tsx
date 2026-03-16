import React from 'react';
import { Link } from 'react-router-dom';

export default function Obligor() {
  return (
    <div style={{ background: '#0f1117', minHeight: '100vh', padding: '24px 32px', color: '#e8ecf0' }}>
      <Link to="/" style={{ color: '#8fa0bb', textDecoration: 'none', fontSize: 12 }}>← Dashboard</Link>
      <h1 style={{ fontSize: 18, color: '#C9A84C', marginTop: 8 }}>Obligor Deep-Dive</h1>
      <p style={{ color: '#8fa0bb', marginTop: 12, fontSize: 13 }}>
        Score an obligor via POST /v1/assess/obligor and navigate here from the assessment result.
      </p>
    </div>
  );
}
