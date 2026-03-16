// TypeScript interfaces matching NEXUS API schemas

export type PDband = 'VERY_LOW' | 'LOW' | 'MODERATE' | 'HIGH' | 'VERY_HIGH';
export type CPRSband = 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
export type Decision = 'APPROVE' | 'APPROVE_WITH_CONDITIONS' | 'REFER' | 'DECLINE';
export type AlertSeverity = 'WATCH' | 'HEIGHTENED' | 'IMMEDIATE';
export type MemoStatus = 'GENERATING' | 'READY' | 'NOT_REQUESTED' | 'FAILED';

export interface ObligorScoreResponse {
  request_id: string;
  nei: string;
  source_id: string;
  jurisdiction: string;
  pd_estimate: number;
  pd_band: PDband;
  pd_confidence_low: number;
  pd_confidence_high: number;
  lgd_estimate: number;
  ead_brl_or_usd: number;
  expected_loss: number;
  expected_loss_pct: number;
  cprs: number;
  cprs_band: CPRSband;
  sentiment_score_90d: number;
  top_risk_factors: RiskFactor[];
  recommended_decision: Decision;
  recommended_spread_bps: number;
  recommended_spread_string: string;
  feature_freshness: Record<string, string>;
  scored_at: string;
  model_version: string;
}

export interface RiskFactor {
  feature: string;
  plain_language: string;
  shap: number;
  feature_value: number | string;
  pd_contribution_bps: number;
}

export interface SHAPWaterfallEntry extends RiskFactor {
  running_total: number;
}

export interface FullAssessmentResponse {
  score: ObligorScoreResponse;
  assessment_id: string;
  memo_status: MemoStatus;
  memo_url?: string;
  shap_breakdown: {
    base_value: number;
    predicted_value: number;
    top_positive_features: RiskFactor[];
    top_negative_features: RiskFactor[];
    waterfall_data: RiskFactor[];
  };
  adverse_action_notice: AdverseActionNotice;
  fidc_specific?: FIDCMetrics;
  abs_specific?: ABSMetrics;
}

export interface AdverseActionNotice {
  decision: Decision;
  top_adverse_factors: RiskFactor[];
  notice_text: string;
  regulatory_reference: string;
  generated_at: string;
}

export interface AlertResponse {
  alert_id: string;
  nei: string;
  entity_name: string;
  trigger_type: string;
  severity: AlertSeverity;
  description: string;
  signal_value: number;
  threshold_value: number;
  historical_lead_time_days?: number;
  recommended_action: string;
  triggered_at: string;
  acknowledged: boolean;
  acknowledged_by?: string;
}

export interface PoolMetricsResponse {
  cnpj_fundo: string;
  fund_name: string;
  as_of_date: string;
  pl_total_brl: number;
  subordination_ratio: number;
  inadimplencia_90d_current: number;
  inadimplencia_forecast: InadimplenciaForecast[];
  excess_spread_annualized: number;
  concentration_hhi: number;
  concentration_band: string;
  active_alerts: AlertResponse[];
  waterfall_simulation?: WaterfallMonthResult[];
  trigger_status: Record<string, TriggerStatus>;
}

export interface InadimplenciaForecast {
  month_offset: number;
  forecast: number;
  low: number;
  high: number;
}

export interface WaterfallMonthResult {
  month: number;
  gross_collections_brl: number;
  expense_deductions_brl: number;
  senior_interest_paid_brl: number;
  senior_principal_paid_brl: number;
  sub_distribution_brl: number;
  excess_spread_brl: number;
  inadimplencia_90d_pct: number;
  trigger_breached: boolean;
  distribution_mode: string;
}

export interface TriggerStatus {
  status: 'OK' | 'BREACHED' | 'WARNING';
  current: number;
  threshold: number;
}

export interface FIDCMetrics {
  cnpj_fundo: string;
  subordination_ratio: number;
  inadimplencia_90d: number;
  excess_spread_annualized: number;
  waterfall_results?: WaterfallMonthResult[];
}

export interface ABSMetrics {
  deal_id: string;
  asset_class: string;
  tranche_ratings: TrancheRating[];
  break_even_cnl: number;
  base_cnl: number;
}

export interface TrancheRating {
  tranche_name: string;
  shadow_rating: string;
  max_surviving_stress: string;
  credit_enhancement_pct: number;
  model_notes: string;
}

export interface GraphNode {
  id: string;
  label: string;
  type: 'COMPANY' | 'INDIVIDUAL' | 'LITIGATION' | 'FIDC_FUND';
  cprs?: number;
  negative_signals?: number;
}

export interface GraphEdge {
  source: string;
  target: string;
  type: string;
  properties?: Record<string, unknown>;
}
