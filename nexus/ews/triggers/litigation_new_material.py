"""Trigger 3: New CNJ/PACER case filed with estimated value > R$500K."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

MATERIAL_THRESHOLD_BRL = 500_000.0


class LitigationNewMaterialTrigger:
    trigger_type = "LITIGATION_NEW_MATERIAL"
    severity = "IMMEDIATE"
    historical_lead_time_days = 30

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        new_cases = data.get("litigation_features", {}).get("new_cases_30d", 0)
        max_case_value = data.get("litigation_features", {}).get("max_single_case_value_brl", 0.0)
        if new_cases > 0 and max_case_value >= MATERIAL_THRESHOLD_BRL:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=self.severity,
                description=(
                    f"{new_cases} new case(s) filed in last 30 days. "
                    f"Largest case estimated at {max_case_value:,.0f} BRL — "
                    f"exceeds materiality threshold of {MATERIAL_THRESHOLD_BRL:,.0f} BRL."
                ),
                signal_value=max_case_value,
                threshold_value=MATERIAL_THRESHOLD_BRL,
                recommended_action=(
                    "Obtain full case details from CNJ DataJud. "
                    "Assess impact on Litigation Exposure Ratio. "
                    "Escalate to credit committee if LER breach likely."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )
        return None
