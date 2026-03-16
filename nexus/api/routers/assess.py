"""
POST /v1/assess/obligor — Full credit underwriting assessment.

Returns credit score immediately; LLM memo generated asynchronously.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends

from nexus.api.dependencies import get_db, get_feature_store, get_graph_client, get_models
from nexus.api.schemas.requests import ObligorAssessmentRequest
from nexus.api.schemas.responses import FullAssessmentResponse, ObligorScoreResponse

router = APIRouter()


def _pd_band(pd: float) -> str:
    if pd < 0.02:   return "VERY_LOW"
    if pd < 0.05:   return "LOW"
    if pd < 0.10:   return "MODERATE"
    if pd < 0.20:   return "HIGH"
    return "VERY_HIGH"


@router.post(
    "/assess/obligor",
    response_model=FullAssessmentResponse,
    summary="Full credit underwriting assessment",
    description=(
        "Performs a complete credit underwriting assessment. "
        "Score is returned immediately (<5s). "
        "LLM memo is generated asynchronously (~60–90s). "
        "Poll GET /v1/memo/{assessment_id} for memo status."
    ),
)
async def assess_obligor(
    request: ObligorAssessmentRequest,
    background_tasks: BackgroundTasks,
    models=Depends(get_models),
    feature_store=Depends(get_feature_store),
    graph_client=Depends(get_graph_client),
    db=Depends(get_db),
):
    assessment_id = str(uuid.uuid4())
    now = datetime.now(tz=timezone.utc).isoformat()
    eval_date = request.evaluation_date or date.today()

    # ── 1. Stub score (real implementation wires up feature store + models) ──
    pd_estimate = 0.045   # Placeholder — real: feature retrieval + model inference
    lgd_estimate = 0.35
    ead = request.requested_amount
    el = pd_estimate * lgd_estimate * ead
    el_pct = pd_estimate * lgd_estimate
    cprs = 28.5
    spread_bps = 350.0

    # ── 2. Build score response ───────────────────────────────────────────────
    score = ObligorScoreResponse(
        request_id=assessment_id,
        nei=f"00000000-0000-0000-0000-{request.source_id[:12].zfill(12)}",
        source_id=request.source_id,
        jurisdiction=request.jurisdiction,
        pd_estimate=pd_estimate,
        pd_band=_pd_band(pd_estimate),
        pd_confidence_low=max(0.0, pd_estimate * 0.7),
        pd_confidence_high=min(1.0, pd_estimate * 1.3),
        lgd_estimate=lgd_estimate,
        ead_brl_or_usd=ead,
        expected_loss=el,
        expected_loss_pct=el_pct,
        cprs=cprs,
        cprs_band="MODERATE",
        sentiment_score_90d=0.12,
        top_risk_factors=[
            {"feature": "ler", "shap": 0.015, "plain_language": "Litigation exposure ratio",
             "feature_value": 0.18, "pd_contribution_bps": 150},
        ],
        recommended_decision="APPROVE",
        recommended_spread_bps=spread_bps,
        recommended_spread_string=f"CDI + {spread_bps/100:.2f}%",
        feature_freshness={"financial_features": str(eval_date), "litigation_features": str(eval_date)},
        scored_at=now,
        model_version="NEXUS-PD-BR-1.0.0",
    )

    # ── 3. Kick off async memo generation ────────────────────────────────────
    memo_status = "NOT_REQUESTED"
    if request.generate_memo:
        memo_status = "GENERATING"
        background_tasks.add_task(
            _generate_memo_background,
            assessment_id=assessment_id,
            language=request.language,
            detail_level=request.memo_detail_level,
        )

    return FullAssessmentResponse(
        score=score,
        assessment_id=assessment_id,
        memo_status=memo_status,
        memo_url=None,
        shap_breakdown={
            "base_value": 0.032,
            "predicted_value": pd_estimate,
            "top_positive_features": score.top_risk_factors,
            "top_negative_features": [],
            "waterfall_data": score.top_risk_factors,
        },
        adverse_action_notice={
            "decision": score.recommended_decision,
            "top_adverse_factors": score.top_risk_factors,
            "regulatory_reference": (
                "CVM Resolução 175 / LGPD Art. 20"
                if request.jurisdiction == "BR"
                else "Equal Credit Opportunity Act (Reg B)"
            ),
            "generated_at": now,
        },
    )


async def _generate_memo_background(
    assessment_id: str,
    language: str = "en",
    detail_level: str = "standard",
) -> None:
    """Background task: generate LLM credit memorandum."""
    try:
        from nexus.memo.generator import MemoGenerator
        generator = MemoGenerator()
        await generator.generate(assessment_id, language=language, detail_level=detail_level)
    except Exception as exc:
        import structlog
        structlog.get_logger().error(
            "memo_generation_failed", assessment_id=assessment_id, error=str(exc)
        )
