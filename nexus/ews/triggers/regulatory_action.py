"""Trigger 6: CVM/BACEN/SEC regulatory enforcement action detected."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert


class RegulatoryActionTrigger:
    trigger_type = "REGULATORY_ACTION"
    severity = "IMMEDIATE"
    historical_lead_time_days = 0

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        has_action = data.get("litigation_features", {}).get("has_regulatory_action", False)
        if has_action:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=self.severity,
                description=(
                    "Active regulatory enforcement action detected "
                    "(CVM, BACEN, CADE, or SEC). "
                    "Immediate credit committee review required."
                ),
                signal_value=1.0,
                threshold_value=1.0,
                recommended_action=(
                    "Immediately escalate to credit committee. "
                    "Obtain full regulatory filing from CVM FUNDOS.NET or SEC EDGAR. "
                    "Assess exposure under worst-case regulatory outcome. "
                    "Consider covenant acceleration triggers."
                ),
            )
        return None
