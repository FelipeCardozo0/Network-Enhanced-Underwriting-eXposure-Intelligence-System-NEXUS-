"""Trigger 1: FIDC pool inadimplência spike above 1.5× the 90-day rolling average."""

from __future__ import annotations

from typing import Optional
from nexus.ews.trigger_engine import Alert


class InadimplenciaSpikeTrigger:
    trigger_type = "INADIMPLENCIA_SPIKE"
    severity = "HEIGHTENED"
    historical_lead_time_days = 45

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        for pool in data.get("fidc_pools", []):
            current = pool.get("inadimplencia_90d_current", 0.0)
            avg_90d = pool.get("inadimplencia_90d_avg_90d", current * 0.7)
            covenant = pool.get("inadimplencia_trigger_covenant", 0.10)

            if avg_90d == 0:
                continue

            threshold = min(avg_90d * 1.5, covenant * 0.80)
            if current > threshold:
                pct_above = (current - avg_90d) / avg_90d * 100
                severity = "IMMEDIATE" if current > covenant * 0.95 else "HEIGHTENED"
                return Alert(
                    nei=nei,
                    entity_name=data.get("entity_name", nei),
                    trigger_type=self.trigger_type,
                    severity=severity,
                    description=(
                        f"Pool {pool.get('cnpj_fundo', 'N/A')}: inadimplência at "
                        f"{current:.1%} — {pct_above:.0f}% above 90-day avg "
                        f"({avg_90d:.1%}). Covenant trigger at {covenant:.1%}."
                    ),
                    signal_value=current,
                    threshold_value=threshold,
                    recommended_action=(
                        "Initiate Level 2 review within 48 hours. "
                        "Inspect originator collection performance and pool composition. "
                        "Consider turbo amortization switch if trend continues."
                    ),
                    historical_lead_time_days=self.historical_lead_time_days,
                )
        return None
