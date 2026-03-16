"""Trigger 15: Key executive departure or significant headcount reduction detected."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

HEADCOUNT_DECLINE_THRESHOLD = 0.15  # 15% headcount drop


class KeyPersonDepartureTrigger:
    trigger_type = "KEY_PERSON_DEPARTURE"
    severity = "WATCH"
    historical_lead_time_days = 120

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        hr = data.get("hr_signals", {})
        headcount_change = hr.get("headcount_change_pct", 0.0)
        key_exec_departed = hr.get("key_executive_departed", False)

        if key_exec_departed:
            exec_name = hr.get("departed_executive", "key executive")
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity="HEIGHTENED",
                description=(
                    f"Departure of {exec_name} detected via LinkedIn/news signals. "
                    "Key person risk event — management continuity risk elevated."
                ),
                signal_value=1.0,
                threshold_value=1.0,
                recommended_action=(
                    "Request management confirmation and succession plan. "
                    "Assess key person risk covenant applicability. "
                    "Schedule management call within 10 business days."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )

        if headcount_change <= -HEADCOUNT_DECLINE_THRESHOLD:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity="WATCH",
                description=(
                    f"Estimated headcount declined {abs(headcount_change):.0%} based on "
                    "LinkedIn/job posting signals. May indicate financial stress or restructuring."
                ),
                signal_value=headcount_change,
                threshold_value=-HEADCOUNT_DECLINE_THRESHOLD,
                recommended_action=(
                    "Request management commentary on workforce changes. "
                    "Assess whether headcount reduction reflects cost-cutting or business contraction."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )
        return None
