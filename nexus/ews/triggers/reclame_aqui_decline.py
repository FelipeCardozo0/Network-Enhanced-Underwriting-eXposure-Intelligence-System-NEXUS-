"""Trigger 7: Reclame Aqui score drops >15 percentile in 90 days."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

DECLINE_THRESHOLD = 1.5  # 1.5 point drop on 10-point scale ≈ 15 percentile


class ReclameAquiDeclineTrigger:
    trigger_type = "RECLAME_AQUI_DECLINE"
    severity = "WATCH"
    historical_lead_time_days = 90

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        current_score = data.get("sentiment_features", {}).get("reclame_aqui_score")
        prev_score = data.get("sentiment_features", {}).get("reclame_aqui_score_90d_ago")
        if current_score is None or prev_score is None:
            return None
        decline = prev_score - current_score
        if decline >= DECLINE_THRESHOLD:
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=self.severity,
                description=(
                    f"Reclame Aqui score declined {decline:.1f} points in 90 days "
                    f"(from {prev_score:.1f} to {current_score:.1f}/10). "
                    "Customer satisfaction deteriorating."
                ),
                signal_value=current_score,
                threshold_value=prev_score - DECLINE_THRESHOLD,
                recommended_action=(
                    "Review complaint category trends on Reclame Aqui. "
                    "For originators: assess impact on receivables collection quality."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )
        return None
