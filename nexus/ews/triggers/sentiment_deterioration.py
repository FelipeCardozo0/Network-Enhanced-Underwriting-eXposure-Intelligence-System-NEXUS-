"""Trigger 5: 90-day sentiment moving average crosses -0.3."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

SENTIMENT_THRESHOLD = -0.3


class SentimentDeteriorationTrigger:
    trigger_type = "SENTIMENT_DETERIORATION"
    severity = "WATCH"
    historical_lead_time_days = 75

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        score = data.get("sentiment_features", {}).get("gdelt_tone_90d")
        if score is None:
            return None
        if score < SENTIMENT_THRESHOLD:
            severity = "HEIGHTENED" if score < -0.5 else "WATCH"
            return Alert(
                nei=nei,
                entity_name=data.get("entity_name", nei),
                trigger_type=self.trigger_type,
                severity=severity,
                description=(
                    f"90-day news sentiment score of {score:.2f} is below "
                    f"threshold of {SENTIMENT_THRESHOLD:.2f}. "
                    "Negative media trend detected."
                ),
                signal_value=score,
                threshold_value=SENTIMENT_THRESHOLD,
                recommended_action=(
                    "Review recent news coverage using GDELT and Valor Econômico. "
                    "Identify if negative sentiment is idiosyncratic or sector-wide. "
                    "Request updated management commentary."
                ),
                historical_lead_time_days=self.historical_lead_time_days,
            )
        return None
