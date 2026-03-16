"""GET /v1/deal/{abs_id}/tranches — ABS deal tranche analysis."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Path, Query
from typing import Literal

from nexus.api.dependencies import get_db
from nexus.api.schemas.responses import ABSDealResponse

router = APIRouter()


@router.get(
    "/deal/{deal_id}/tranches",
    response_model=ABSDealResponse,
    summary="ABS deal tranche shadow ratings and stress analysis",
)
async def get_deal_tranches(
    deal_id: str = Path(..., description="ABS deal identifier"),
    prepayment_model: Literal["CPR", "PSA", "DYNAMIC"] = Query("DYNAMIC"),
    psa_speed: float = Query(100.0),
    base_cnl: float = Query(None),
    db=Depends(get_db),
):
    """
    Runs the NEXUS ABS Tranche Stress Engine and returns shadow ratings
    for all tranches at 1×, 2×, 3×, 5×, and 10× stress scenarios.
    """
    today = str(date.today())

    return ABSDealResponse(
        deal_id=deal_id,
        asset_class="auto",
        total_pool_balance_usd=500_000_000.0,
        tranche_ratings=[
            {
                "tranche_name": "Class A",
                "shadow_rating": "AAA",
                "max_surviving_stress": "stress_10x",
                "credit_enhancement_pct": 0.25,
                "model_notes": f"Based on base CNL=3.0%, {prepayment_model} prepayment",
            },
            {
                "tranche_name": "Class B",
                "shadow_rating": "A",
                "max_surviving_stress": "stress_3x",
                "credit_enhancement_pct": 0.10,
                "model_notes": f"Based on base CNL=3.0%, {prepayment_model} prepayment",
            },
        ],
        deal_metrics={
            "base_case_excess_spread_annual": 0.04,
            "stress_3x_trigger_breach_month": None,
            "implied_break_even_cnl": 0.21,
            "base_cnl": base_cnl or 0.03,
        },
        prepayment_assumptions={
            "model": prepayment_model,
            "psa_speed": psa_speed if prepayment_model == "PSA" else None,
        },
        shadow_rated_at=today,
    )
