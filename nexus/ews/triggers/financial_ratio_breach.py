"""Trigger 8: DSCR < 1.0 or current ratio < 0.8."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert


class FinancialRatioBreachTrigger:
    trigger_type = "FINANCIAL_RATIO_BREACH"
    severity = "HEIGHTENED"
    historical_lead_time_days = 30

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        fin = data.get("financial_features", {})
        dscr = fin.get("dscr")
        current_ratio = fin.get("current_ratio")

        if dscr is not None and dscr < 1.0:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity="IMMEDIATE" if dscr < 0.75 else "HEIGHTENED",
                description=(
                    f"DSCR of {dscr:.2f}x is below 1.0x — the entity cannot cover "
                    f"debt service from operating cash flow."
                ),
                signal_value=dscr,
                threshold_value=1.0,
                recommended_action=(
                    "Request updated financial statements. "
                    "Assess refinancing risk and covenant headroom. "
                    "Consider accelerating repayment schedule."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )

        if current_ratio is not None and current_ratio < 0.8:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity="HEIGHTENED",
                description=(
                    f"Current ratio of {current_ratio:.2f}x is below 0.8x — "
                    "potential short-term liquidity stress."
                ),
                signal_value=current_ratio,
                threshold_value=0.8,
                recommended_action=(
                    "Review working capital position and upcoming debt maturities. "
                    "Obtain cash flow forecast from management."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )
        return None
