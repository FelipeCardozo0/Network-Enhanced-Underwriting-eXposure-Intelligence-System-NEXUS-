"""Trigger 10: Servicer roll rate increase > 50bps in 30 days."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

ROLL_RATE_THRESHOLD_BPS = 0.005  # 50 bps = 0.50%


class ServicerQualityDeclineTrigger:
    trigger_type = "SERVICER_QUALITY_DECLINE"
    severity = "HEIGHTENED"
    historical_lead_time_days = 45

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        for pool in data.get("fidc_pools", []):
            roll_rate_current = pool.get("roll_rate_30d_90d")
            roll_rate_prev = pool.get("roll_rate_prev_month_90d")
            if roll_rate_current is None or roll_rate_prev is None:
                continue
            increase = roll_rate_current - roll_rate_prev
            if increase > ROLL_RATE_THRESHOLD_BPS:
                return Alert(
                    nei=nei,
                    entity_name=data.get("entity_name", nei),
                    trigger_type=self.trigger_type,
                    severity=self.severity,
                    description=(
                        f"Pool {pool.get('cnpj_fundo', 'N/A')}: 30→90 day roll rate "
                        f"increased {increase*10000:.0f}bps in 30 days "
                        f"({roll_rate_prev:.2%} → {roll_rate_current:.2%}). "
                        "Servicer collection effectiveness may be declining."
                    ),
                    signal_value=increase,
                    threshold_value=ROLL_RATE_THRESHOLD_BPS,
                    recommended_action=(
                        "Request servicer performance report. "
                        "Assess whether roll rate increase is seasonal or structural. "
                        "Consider servicer audit or replacement clause review."
                    ),
                    historical_lead_time_days=self.historical_lead_time_days,
                )
        return None
