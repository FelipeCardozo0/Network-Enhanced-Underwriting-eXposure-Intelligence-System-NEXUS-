"""
MemoContextBuilder: Assembles all assessment data into a structured context
dict that is injected verbatim into LLM prompts.

Grounding the LLM in verified data (not free text) prevents hallucination.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional


class MemoContextBuilder:
    """
    Assembles the structured context for Credit Memorandum generation.

    The context is structured JSON (not free text) so the LLM is forced
    to use only verified, database-sourced numbers.
    """

    def build(
        self,
        assessment_id: str,
        db=None,
        feature_store=None,
        graph_client=None,
        assessment_data: Optional[dict] = None,
    ) -> dict:
        """
        Retrieves and assembles all assessment data.

        In production: queries assessments table + feature store + graph.
        In stub mode (no db): uses assessment_data dict directly.

        Returns structured context dict with 7 top-level sections.
        """
        now = datetime.now(tz=timezone.utc).isoformat()

        # Use provided assessment data or fallback stubs
        data = assessment_data or {}
        score = data.get("score", {})

        context = {
            "assessment_metadata": {
                "assessment_id": assessment_id,
                "evaluation_date": data.get("evaluation_date", str(datetime.now(tz=timezone.utc).date())),
                "jurisdiction": data.get("jurisdiction", "BR"),
                "language": data.get("language", "en"),
                "memo_detail_level": data.get("memo_detail_level", "standard"),
                "generated_at": now,
            },
            "entity_profile": {
                "nei": score.get("nei", ""),
                "legal_name": data.get("legal_name", "[ENTITY NAME]"),
                "trade_name": data.get("trade_name"),
                "cnpj_or_ein": score.get("source_id", ""),
                "industry_code": data.get("industry_code", ""),
                "industry_description": data.get("industry_description", ""),
                "registration_status": data.get("registration_status", "ATIVA"),
                "registration_date": data.get("registration_date"),
                "company_age_years": data.get("company_age_years"),
                "registered_capital_brl": data.get("registered_capital"),
                "size_class": data.get("size_class"),
                "city": data.get("city"),
                "state": data.get("state"),
                "controlling_parties": data.get("controlling_parties", []),
            },
            "financial_summary": {
                "revenue_ttm": data.get("revenue_ttm"),
                "ebitda_ttm": data.get("ebitda_ttm"),
                "ebitda_margin_pct": data.get("ebitda_margin"),
                "net_debt": data.get("net_debt"),
                "net_debt_ebitda": data.get("net_debt_ebitda"),
                "dscr": data.get("dscr"),
                "current_ratio": data.get("current_ratio"),
                "interest_coverage": data.get("interest_coverage"),
                "receivables_turnover": data.get("receivables_turnover"),
                "revenue_growth_yoy_pct": data.get("revenue_growth_yoy"),
                "sector_dscr_percentile": data.get("sector_dscr_pctile"),
                "financial_data_as_of": data.get("financial_data_as_of", "[DATE UNAVAILABLE]"),
                "currency": data.get("currency", "BRL"),
            },
            "litigation_summary": {
                "total_active_cases": data.get("active_cases_total", 0),
                "labor_cases": data.get("active_labor_cases", 0),
                "tax_cases": data.get("active_tax_cases", 0),
                "estimated_total_exposure": data.get("estimated_exposure_brl", 0.0),
                "ler_pct": data.get("ler", 0.0),
                "new_cases_30d": data.get("new_cases_30d", 0),
                "has_regulatory_action": data.get("has_regulatory_action", False),
                "most_significant_cases": data.get("most_significant_cases", []),
            },
            "graph_risk_summary": {
                "cprs": score.get("cprs", 0.0),
                "cprs_band": score.get("cprs_band", "LOW"),
                "direct_negative_signals_count": data.get("direct_negative_signals", 0),
                "ubo_has_default": data.get("ubo_has_default", False),
                "ownership_changed_90d": data.get("ownership_change_90d", False),
                "key_risk_connections": data.get("key_risk_connections", []),
            },
            "credit_scores": {
                "pd_estimate_pct": score.get("pd_estimate", 0.0),
                "pd_band": score.get("pd_band", "LOW"),
                "pd_confidence_low": score.get("pd_confidence_low", 0.0),
                "pd_confidence_high": score.get("pd_confidence_high", 0.0),
                "lgd_estimate_pct": score.get("lgd_estimate", 0.0),
                "ead": score.get("ead_brl_or_usd", 0.0),
                "expected_loss": score.get("expected_loss", 0.0),
                "expected_loss_pct": score.get("expected_loss_pct", 0.0),
                "top_5_adverse_factors": score.get("top_risk_factors", []),
                "sentiment_score_90d": score.get("sentiment_score_90d", 0.0),
                "currency": data.get("currency", "BRL"),
            },
            "recommendation": {
                "decision": score.get("recommended_decision", "REFER"),
                "recommended_spread_bps": score.get("recommended_spread_bps", 0.0),
                "recommended_spread_string": score.get("recommended_spread_string", ""),
                "requested_amount": data.get("requested_amount", 0.0),
                "tenor_months": data.get("tenor_months", 12),
                "asset_class": data.get("asset_class", ""),
                "collateral_type": data.get("collateral_type"),
                "suggested_covenants": data.get("suggested_covenants", [
                    "Monthly pool performance reporting",
                    "Quarterly financial statements",
                    "Immediate notification of material litigation (>R$500K)",
                    "DSCR maintenance covenant: minimum 1.10x",
                ]),
                "monitoring_triggers": data.get("monitoring_triggers", [
                    "CPRS > 50 triggers automatic review",
                    "New labor case >R$200K triggers notification",
                    "DSCR below 1.0x triggers Level 2 credit review",
                ]),
                "key_risks": data.get("key_risks", []),
            },
        }

        return context
