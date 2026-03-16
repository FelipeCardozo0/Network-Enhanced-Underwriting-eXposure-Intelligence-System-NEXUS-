"""
POST /v1/score/obligor — Real-time credit score (sub-2-second).

Uses cached features. Does not trigger memo generation.
p50 latency: <200ms (cached). p99: <2000ms (cache miss).
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends

from nexus.api.cache.redis_client import get_cached, set_cached, score_cache_key
from nexus.api.dependencies import get_feature_store, get_models
from nexus.api.schemas.requests import ObligorScoreRequest
from nexus.api.schemas.responses import ObligorScoreResponse

router = APIRouter()

MODEL_VERSION = "NEXUS-PD-BR-1.0.0"

def _pd_band(pd: float) -> str:
    if pd < 0.02:   return "VERY_LOW"
    if pd < 0.05:   return "LOW"
    if pd < 0.10:   return "MODERATE"
    if pd < 0.20:   return "HIGH"
    return "VERY_HIGH"


@router.post(
    "/score/obligor",
    response_model=ObligorScoreResponse,
    summary="Real-time credit score (sub-2-second)",
    description=(
        "Returns credit score using cached features. "
        "Does not generate a Credit Memorandum. "
        "p50 latency: <200ms (cache hit). p99: <2000ms (cache miss)."
    ),
)
async def score_obligor(
    request: ObligorScoreRequest,
    models=Depends(get_models),
    feature_store=Depends(get_feature_store),
):
    today = str(date.today())
    nei = f"00000000-0000-0000-0000-{request.source_id[:12].zfill(12)}"

    # ── Redis cache check ─────────────────────────────────────────────────────
    cache_key = score_cache_key(nei, MODEL_VERSION, today)
    if request.use_cached_features:
        cached = await get_cached(cache_key)
        if cached:
            return ObligorScoreResponse(**cached)

    # ── Score computation (stub — real implementation wires feature store) ────
    now = datetime.now(tz=timezone.utc).isoformat()
    pd_estimate = 0.045
    lgd_estimate = 0.35
    spread_bps = 350.0

    response = ObligorScoreResponse(
        request_id=str(uuid.uuid4()),
        nei=nei,
        source_id=request.source_id,
        jurisdiction=request.jurisdiction,
        pd_estimate=pd_estimate,
        pd_band=_pd_band(pd_estimate),
        pd_confidence_low=max(0.0, pd_estimate * 0.7),
        pd_confidence_high=min(1.0, pd_estimate * 1.3),
        lgd_estimate=lgd_estimate,
        ead_brl_or_usd=0.0,
        expected_loss=0.0,
        expected_loss_pct=pd_estimate * lgd_estimate,
        cprs=28.5,
        cprs_band="MODERATE",
        sentiment_score_90d=0.12,
        top_risk_factors=[],
        recommended_decision="APPROVE",
        recommended_spread_bps=spread_bps,
        recommended_spread_string=f"CDI + {spread_bps/100:.2f}%",
        feature_freshness={"financial_features": today},
        scored_at=now,
        model_version=MODEL_VERSION,
    )

    # ── Cache result ──────────────────────────────────────────────────────────
    await set_cached(cache_key, response.model_dump(), ttl=14400)
    return response
