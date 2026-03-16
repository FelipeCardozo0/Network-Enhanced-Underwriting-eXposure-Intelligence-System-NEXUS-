"""Trigger 9: Recuperação judicial or Chapter 11/7 filing detected."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert


class BankruptcyFilingTrigger:
    trigger_type = "BANKRUPTCY_FILING"
    severity = "IMMEDIATE"
    historical_lead_time_days = 0

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        # Check graph signals for bankruptcy
        graph = data.get("graph_features", {})
        status = data.get("registration_status", "")
        is_bankruptcy = (
            "FALENCIA" in str(status).upper()
            or "RECUPERACAO" in str(status).upper()
            or graph.get("bankruptcy_detected", False)
        )
        if is_bankruptcy:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=self.severity,
                description=(
                    "Recuperação judicial or insolvency filing detected in CNJ or "
                    "Receita Federal registry. Immediate enforcement action required."
                ),
                signal_value=1.0,
                threshold_value=1.0,
                recommended_action=(
                    "Immediately notify legal counsel and credit committee. "
                    "Assess secured collateral position and recovery prospects. "
                    "File proof of claim if applicable. "
                    "Engage recovery counsel."
                ),
            )
        return None
