"""Trigger 2: Excess spread < 1% or 30% MoM decline."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert


class ExcessSpreadCompressionTrigger:
    trigger_type = "EXCESS_SPREAD_COMPRESSION"
    severity = "WATCH"
    historical_lead_time_days = 60

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        for pool in data.get("fidc_pools", []):
            spread = pool.get("excess_spread_annualized")
            spread_prev = pool.get("excess_spread_prev_month")
            if spread is None:
                continue
            threshold = 0.01  # 1% annual
            if spread < threshold:
                return Alert(
                    nei=nei,
                    entity_name=data.get("entity_name", nei),
                    trigger_type=self.trigger_type,
                    severity="HEIGHTENED" if spread < 0 else "WATCH",
                    description=(
                        f"Pool {pool.get('cnpj_fundo', 'N/A')}: excess spread at "
                        f"{spread:.2%} annualized — below 1.0% warning threshold."
                    ),
                    signal_value=spread,
                    threshold_value=threshold,
                    recommended_action=(
                        "Review pool yield assumptions and fee structure. "
                        "Falling excess spread is often the earliest indicator of pool stress."
                    ),
                    historical_lead_time_days=self.historical_lead_time_days,
                )
            if spread_prev and spread_prev > 0:
                mom_change = (spread - spread_prev) / spread_prev
                if mom_change < -0.30:
                    return Alert(
                        nei=nei,
                        entity_name=data.get("entity_name", nei),
                        trigger_type=self.trigger_type,
                        severity="WATCH",
                        description=(
                            f"Pool excess spread declined {abs(mom_change):.0%} MoM "
                            f"(from {spread_prev:.2%} to {spread:.2%} annualized)."
                        ),
                        signal_value=mom_change,
                        threshold_value=-0.30,
                        recommended_action="Monitor pool performance; request updated originator report.",
                        historical_lead_time_days=self.historical_lead_time_days,
                    )
        return None
