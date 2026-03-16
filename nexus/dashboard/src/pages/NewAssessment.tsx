import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { assessObligor } from '../api/assess';
import { FullAssessmentResponse } from '../api/types';
import { ScoreGauge } from '../components/CreditScore/ScoreGauge';
import { SHAPWaterfall } from '../components/CreditScore/SHAPWaterfall';

const INPUT_STYLE = {
  background: '#0f1117', border: '1px solid #2d3a5a', borderRadius: 6,
  color: '#e8ecf0', padding: '8px 12px', fontSize: 13, width: '100%',
  outline: 'none',
};

const LABEL_STYLE = { fontSize: 11, color: '#8fa0bb', marginBottom: 4, display: 'block' as const, textTransform: 'uppercase' as const, letterSpacing: 0.5 };

export default function NewAssessment() {
  const [form, setForm] = useState({
    source_id: '',
    source_id_type: 'CNPJ' as 'CNPJ' | 'EIN',
    jurisdiction: 'BR' as 'BR' | 'US',
    requested_amount: '',
    currency: 'BRL' as 'BRL' | 'USD',
    tenor_months: '12',
    asset_class: 'DUPLICATA',
    language: 'en' as 'en' | 'pt',
    generate_memo: true,
  });
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<FullAssessmentResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true); setError(null); setResult(null);
    try {
      const response = await assessObligor({
        ...form,
        requested_amount: Number(form.requested_amount),
        tenor_months: Number(form.tenor_months),
      });
      setResult(response);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Assessment failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ background: '#0f1117', minHeight: '100vh', padding: '24px 32px', color: '#e8ecf0' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 28 }}>
        <Link to="/" style={{ color: '#8fa0bb', textDecoration: 'none', fontSize: 12 }}>← Dashboard</Link>
        <h1 style={{ fontSize: 18, fontWeight: 700, color: '#C9A84C' }}>New Credit Assessment</h1>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '400px 1fr', gap: 24 }}>
        {/* Form */}
        <form onSubmit={handleSubmit} style={{ background: '#1a2035', borderRadius: 8, padding: '20px 24px', height: 'fit-content' }}>
          <div style={{ marginBottom: 16 }}>
            <label style={LABEL_STYLE}>Source ID (CNPJ / EIN)</label>
            <input style={INPUT_STYLE} value={form.source_id}
              onChange={e => setForm(f => ({ ...f, source_id: e.target.value }))}
              placeholder="12345678000199" required />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
            <div>
              <label style={LABEL_STYLE}>ID Type</label>
              <select style={INPUT_STYLE} value={form.source_id_type}
                onChange={e => setForm(f => ({ ...f, source_id_type: e.target.value as 'CNPJ' | 'EIN' }))}>
                <option value="CNPJ">CNPJ</option>
                <option value="EIN">EIN</option>
              </select>
            </div>
            <div>
              <label style={LABEL_STYLE}>Jurisdiction</label>
              <select style={INPUT_STYLE} value={form.jurisdiction}
                onChange={e => setForm(f => ({ ...f, jurisdiction: e.target.value as 'BR' | 'US' }))}>
                <option value="BR">Brazil</option>
                <option value="US">United States</option>
              </select>
            </div>
          </div>

          <div style={{ marginBottom: 16 }}>
            <label style={LABEL_STYLE}>Requested Amount ({form.currency})</label>
            <input type="number" style={INPUT_STYLE} value={form.requested_amount}
              onChange={e => setForm(f => ({ ...f, requested_amount: e.target.value }))}
              placeholder="5000000" required />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
            <div>
              <label style={LABEL_STYLE}>Tenor (months)</label>
              <input type="number" style={INPUT_STYLE} value={form.tenor_months}
                onChange={e => setForm(f => ({ ...f, tenor_months: e.target.value }))} />
            </div>
            <div>
              <label style={LABEL_STYLE}>Asset Class</label>
              <select style={INPUT_STYLE} value={form.asset_class}
                onChange={e => setForm(f => ({ ...f, asset_class: e.target.value }))}>
                <option>DUPLICATA</option>
                <option>CCB</option>
                <option>CREDITO_CONSIGNADO</option>
                <option>AUTO_LOAN</option>
                <option>CREDIT_CARD</option>
              </select>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 20 }}>
            <div>
              <label style={LABEL_STYLE}>Report Language</label>
              <select style={INPUT_STYLE} value={form.language}
                onChange={e => setForm(f => ({ ...f, language: e.target.value as 'en' | 'pt' }))}>
                <option value="en">English</option>
                <option value="pt">Português</option>
              </select>
            </div>
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: 8, paddingBottom: 2 }}>
              <input type="checkbox" checked={form.generate_memo} id="genMemo"
                onChange={e => setForm(f => ({ ...f, generate_memo: e.target.checked }))} />
              <label htmlFor="genMemo" style={{ ...LABEL_STYLE, marginBottom: 0, cursor: 'pointer' }}>
                Generate Credit Memo
              </label>
            </div>
          </div>

          <button type="submit" disabled={loading} style={{
            width: '100%', background: loading ? '#2d3a5a' : '#C9A84C', color: loading ? '#8fa0bb' : '#0f1117',
            border: 'none', borderRadius: 6, padding: '10px 0', fontWeight: 700, fontSize: 14,
            cursor: loading ? 'not-allowed' : 'pointer',
          }}>
            {loading ? 'Assessing...' : 'Run Assessment'}
          </button>
        </form>

        {/* Results */}
        <div>
          {error && (
            <div style={{ background: '#2a1515', border: '1px solid #C0392B', borderRadius: 8, padding: '16px 20px', color: '#C0392B', marginBottom: 16 }}>
              {error}
            </div>
          )}
          {result && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <ScoreGauge
                pd={result.score.pd_estimate}
                pdBand={result.score.pd_band}
                decision={result.score.recommended_decision}
                spreadBps={result.score.recommended_spread_bps}
              />
              {result.shap_breakdown?.waterfall_data?.length > 0 && (
                <SHAPWaterfall
                  baseValue={result.shap_breakdown.base_value}
                  pdEstimate={result.score.pd_estimate}
                  features={result.shap_breakdown.waterfall_data.map((f, i) => ({
                    ...f,
                    running_total: result.score.pd_estimate,
                  }))}
                />
              )}
              {result.memo_status === 'GENERATING' && (
                <div style={{ background: '#1a2035', borderRadius: 8, padding: '14px 20px', fontSize: 12, color: '#C9A84C' }}>
                  📄 Credit Memorandum generating... Poll GET /v1/memo/{result.assessment_id} for status.
                </div>
              )}
            </div>
          )}
          {!result && !loading && !error && (
            <div style={{ background: '#1a2035', borderRadius: 8, padding: '40px', textAlign: 'center', color: '#8fa0bb', fontSize: 13 }}>
              Submit a CNPJ/EIN to run a credit assessment.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
