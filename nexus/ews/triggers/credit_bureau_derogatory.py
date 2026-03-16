"""Trigger 14: New Serasa/credit bureau derogatory event detected."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert


class CreditBureauDerogatory:
    trigger_type = "CREDIT_BUREAU_DEROGATORY"
    severity = "IMMEDIATE"
    historical_lead_time_days = 7

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        serasa = data.get("serasa_features", {})
        new_derogatory = serasa.get("new_derogatory_since_last_check", False)
        derogatory_count = serasa.get("protests_count", 0) + serasa.get("overdue_debts_count", 0)
        if new_derogatory:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=self.severity,
                description=(
                    f"New Serasa derogatory event detected. "
                    f"Current total: {derogatory_count} active negative item(s). "
                    "Immediate review of credit exposure required."
                ),
                signal_value=float(derogatory_count),
                threshold_value=0.0,
                recommended_action=(
                    "Obtain full Serasa report immediately. "
                    "Assess whether derogatory is related to this facility or other creditors. "
                    "Consider covenant cure period initiation."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )
        return None
