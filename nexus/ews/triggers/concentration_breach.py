"""Trigger 11: Single-obligor concentration exceeds deal max or CVM limit."""

from __future__ import annotations
from typing import Optional
from nexus.ews.trigger_engine import Alert

CVM_SINGLE_OBLIGOR_MAX = 0.20  # 20% default CVM limit for non-padronizado


class ConcentrationBreachTrigger:
    trigger_type = "CONCENTRATION_BREACH"
    severity = "HEIGHTENED"
    historical_lead_time_days = None

    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]:
        for pool in data.get("fidc_pools", []):
            top5_concentration = pool.get("top5_debtor_concentration_pct", 0.0)
            max_single = pool.get("max_single_debtor_pct", 0.0)
            deal_limit = pool.get("single_debtor_limit", CVM_SINGLE_OBLIGOR_MAX)
            if max_single > deal_limit:
                return Alert(
                    nei=nei,
                    entity_name=data.get("entity_name", nei),
                    trigger_type=self.trigger_type,
                    severity=self.severity,
                    description=(
                        f"Pool {pool.get('cnpj_fundo', 'N/A')}: single-obligor concentration "
                        f"of {max_single:.1%} exceeds deal limit of {deal_limit:.1%}. "
                        f"Top-5 debtors represent {top5_concentration:.1%} of pool."
                    ),
                    signal_value=max_single,
                    threshold_value=deal_limit,
                    recommended_action=(
                        "Review pool diversification with originator. "
                        "Require concentration cure within 30 days. "
                        "Suspend new receivable purchases from breaching obligor."
                    ),
                )
        return None
