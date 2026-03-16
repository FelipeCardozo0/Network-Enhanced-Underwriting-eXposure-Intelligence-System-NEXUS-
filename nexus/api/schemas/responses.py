"""Pydantic v2 response schemas for the NEXUS Credit Intelligence API."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel


class AlertResponse(BaseModel):
    alert_id: str
    nei: str
    entity_name: str
    trigger_type: str
    severity: Literal["WATCH", "HEIGHTENED", "IMMEDIATE"]
    description: str
    signal_value: float
    threshold_value: float
    historical_lead_time_days: Optional[int] = None
    recommended_action: str
    triggered_at: str
    acknowledged: bool
    acknowledged_by: Optional[str] = None


class ObligorScoreResponse(BaseModel):
    request_id: str
    nei: str
    source_id: str
    jurisdiction: str
    pd_estimate: float
    pd_band: Literal["VERY_LOW", "LOW", "MODERATE", "HIGH", "VERY_HIGH"]
    pd_confidence_low: float
    pd_confidence_high: float
    lgd_estimate: float
    ead_brl_or_usd: float
    expected_loss: float
    expected_loss_pct: float
    cprs: float
    cprs_band: Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]
    sentiment_score_90d: float
    top_risk_factors: list[dict]
    recommended_decision: Literal["APPROVE", "APPROVE_WITH_CONDITIONS", "REFER", "DECLINE"]
    recommended_spread_bps: float
    recommended_spread_string: str
    feature_freshness: dict
    scored_at: str
    model_version: str


class FullAssessmentResponse(BaseModel):
    score: ObligorScoreResponse
    assessment_id: str
    memo_status: Literal["GENERATING", "READY", "NOT_REQUESTED", "FAILED"]
    memo_url: Optional[str] = None
    shap_breakdown: dict
    adverse_action_notice: dict
    fidc_specific: Optional[dict] = None
    abs_specific: Optional[dict] = None


class PoolMetricsResponse(BaseModel):
    cnpj_fundo: str
    fund_name: str
    as_of_date: str
    pl_total_brl: float
    subordination_ratio: float
    inadimplencia_90d_current: float
    inadimplencia_forecast: list[dict]
    excess_spread_annualized: float
    concentration_hhi: float
    concentration_band: str
    active_alerts: list[AlertResponse]
    waterfall_simulation: Optional[dict] = None
    trigger_status: dict


class ABSDealResponse(BaseModel):
    deal_id: str
    asset_class: str
    total_pool_balance_usd: float
    tranche_ratings: list[dict]
    deal_metrics: dict
    prepayment_assumptions: dict
    shadow_rated_at: str


class GraphTraversalResponse(BaseModel):
    nei: str
    cprs: float
    cprs_band: str
    signal_count: int
    signals: list[dict]
    computed_at: str


class MemoStatusResponse(BaseModel):
    assessment_id: str
    memo_status: Literal["GENERATING", "READY", "NOT_REQUESTED", "FAILED"]
    memo_url: Optional[str] = None
    sections: Optional[dict] = None
    generated_at: Optional[str] = None
    word_count: Optional[int] = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unhealthy"]
    version: str
    services: dict[str, str]
    uptime_seconds: float
