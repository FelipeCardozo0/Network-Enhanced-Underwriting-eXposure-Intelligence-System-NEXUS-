"""GET /v1/pool/{fidc_id}/metrics — FIDC pool surveillance."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Path, Query

from nexus.api.dependencies import get_db
from nexus.api.schemas.responses import PoolMetricsResponse

router = APIRouter()


@router.get(
    "/pool/{fidc_id}/metrics",
    response_model=PoolMetricsResponse,
    summary="FIDC pool performance metrics and forecasts",
)
async def get_pool_metrics(
    fidc_id: str = Path(..., description="CNPJ of the FIDC fund (14 digits)"),
    forecast_months: int = Query(3, ge=1, le=12),
    stress_scenarios: bool = Query(True),
    db=Depends(get_db),
):
    """
    Returns:
    - Current pool snapshot (PL, subordination, inadimplência)
    - 3-month inadimplência forecast (NEXUS-POOL model)
    - Concentration metrics (HHI by debtor and sector)
    - Active EWS alerts for this fund
    - Waterfall simulation under base + stress scenarios
    - All covenant trigger statuses
    """
    today = str(date.today())

    # Stub response — real implementation queries CVM data + runs NEXUS-POOL
    return PoolMetricsResponse(
        cnpj_fundo=fidc_id,
        fund_name=f"FIDC {fidc_id[:8]}",
        as_of_date=today,
        pl_total_brl=50_000_000.0,
        subordination_ratio=0.20,
        inadimplencia_90d_current=0.032,
        inadimplencia_forecast=[
            {"month_offset": 1, "forecast": 0.034, "low": 0.022, "high": 0.051},
            {"month_offset": 2, "forecast": 0.036, "low": 0.020, "high": 0.058},
            {"month_offset": 3, "forecast": 0.035, "low": 0.018, "high": 0.062},
        ],
        excess_spread_annualized=0.055,
        concentration_hhi=0.12,
        concentration_band="MODERATE",
        active_alerts=[],
        waterfall_simulation=None,
        trigger_status={
            "inadimplencia_trigger": {"status": "OK", "current": 0.032, "threshold": 0.05},
            "subordination_floor": {"status": "OK", "current": 0.20, "threshold": 0.10},
        },
    )
