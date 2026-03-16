"""
AdverseActionGenerator: ECOA/CVM-compliant adverse action notices from SHAP explanations.

Regulatory requirements:
- US (ECOA / Reg B): Must state decision and list specific reasons
- BR (CVM/LGPD Art. 20): Must disclose criteria for automated decisions

Notice must:
1. State the credit decision
2. List up to 5 specific adverse factors in plain language
3. Be in the applicant's language
4. Reference applicable regulation
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

FEATURE_PLAIN_LANGUAGE: dict[str, dict[str, str]] = {
    "dscr": {
        "en": "Debt service coverage ratio",
        "pt": "Índice de cobertura do serviço da dívida",
    },
    "net_debt_ebitda": {
        "en": "Financial leverage (Net Debt / EBITDA)",
        "pt": "Alavancagem financeira (Dívida Líquida / EBITDA)",
    },
    "ler": {
        "en": "Outstanding litigation exposure relative to equity",
        "pt": "Exposição a litígios em relação ao patrimônio líquido",
    },
    "cprs": {
        "en": "Risk from connected parties and affiliated entities",
        "pt": "Risco de partes relacionadas e entidades coligadas",
    },
    "active_labor_cases": {
        "en": "Number of active labor disputes",
        "pt": "Número de processos trabalhistas ativos",
    },
    "active_tax_cases": {
        "en": "Number of active tax litigation cases",
        "pt": "Número de processos tributários ativos",
    },
    "sentiment_score_90d": {
        "en": "Recent news and media coverage sentiment",
        "pt": "Sentimento recente na cobertura de mídia e notícias",
    },
    "reclame_aqui_score": {
        "en": "Customer complaint resolution history",
        "pt": "Histórico de resolução de reclamações de clientes",
    },
    "ubo_has_default": {
        "en": "Controlling shareholder default history",
        "pt": "Histórico de inadimplência do sócio controlador",
    },
    "data_vintage_days": {
        "en": "Age of most recent financial data provided",
        "pt": "Desatualização das demonstrações financeiras fornecidas",
    },
    "ownership_change_90d": {
        "en": "Recent corporate ownership changes",
        "pt": "Alteração societária recente",
    },
    "current_ratio": {
        "en": "Short-term liquidity (current ratio)",
        "pt": "Liquidez corrente",
    },
    "revenue_growth_yoy": {
        "en": "Year-over-year revenue trajectory",
        "pt": "Trajetória de receita no comparativo anual",
    },
    "sector_default_rate_bcb": {
        "en": "Sector-wide credit deterioration",
        "pt": "Deterioração de crédito no setor de atuação",
    },
    "has_regulatory_action": {
        "en": "Active regulatory enforcement action",
        "pt": "Ação regulatória ativa (CVM/BACEN/CADE)",
    },
    "cases_trend_90d": {
        "en": "Increasing rate of new legal proceedings",
        "pt": "Aumento no ritmo de novos processos judiciais",
    },
}

DECISION_TEXTS = {
    "DECLINED": {
        "en": "Your credit application has been declined.",
        "pt": "Sua solicitação de crédito foi recusada.",
    },
    "REFERRED": {
        "en": "Your credit application requires additional review.",
        "pt": "Sua solicitação de crédito requer análise adicional.",
    },
    "APPROVED_WITH_CONDITIONS": {
        "en": "Your credit application has been approved with conditions.",
        "pt": "Sua solicitação de crédito foi aprovada com condicionantes.",
    },
}

REGULATORY_REFS = {
    "US": "Equal Credit Opportunity Act (Regulation B, 12 C.F.R. Part 1002)",
    "BR": "CVM Resolução 175 (2022) / LGPD Art. 20 — transparência em decisões automatizadas",
}


class AdverseActionGenerator:
    """Generates ECOA/CVM-compliant adverse action notices."""

    def generate(
        self,
        shap_explanation: dict,
        decision: Literal["DECLINED", "REFERRED", "APPROVED_WITH_CONDITIONS"],
        jurisdiction: Literal["BR", "US"],
        language: Literal["en", "pt"] = "en",
    ) -> dict:
        """
        Parameters:
            shap_explanation: output of NexusSHAPExplainer.explain_single()
            decision: credit decision
            jurisdiction: "BR" or "US"
            language: "en" or "pt"

        Returns adverse action notice dict.
        """
        now = datetime.now(tz=timezone.utc).isoformat()

        # Get top 5 adverse factors (positive SHAP = increases PD = adverse)
        pos_features = shap_explanation.get("top_positive_features", [])
        top_adverse = sorted(pos_features, key=lambda x: x["shap"], reverse=True)[:5]

        plain_factors = []
        for i, factor in enumerate(top_adverse, 1):
            feature_name = factor["feature"]
            shap_val = factor["shap"]
            feat_val = factor.get("feature_value")

            plain = FEATURE_PLAIN_LANGUAGE.get(feature_name, {})
            plain_name = plain.get(language, feature_name.replace("_", " ").title())
            direction = self._get_direction_phrase(feature_name, feat_val, shap_val, language)

            plain_factors.append({
                "rank": i,
                "factor_code": feature_name,
                "plain_language": plain_name,
                "direction": direction,
                "pd_contribution_bps": round(shap_val * 10000, 1),
            })

        notice_text = self._render_notice(decision, plain_factors, jurisdiction, language, now)

        return {
            "decision": decision,
            "top_adverse_factors": plain_factors,
            "notice_text": notice_text,
            "regulatory_reference": REGULATORY_REFS.get(jurisdiction, ""),
            "generated_at": now,
            "language": language,
            "jurisdiction": jurisdiction,
        }

    def _get_direction_phrase(
        self,
        feature: str,
        value: float | None,
        shap: float,
        language: str,
    ) -> str:
        """Generate directional phrase: 'below sector median' or 'elevated relative to equity'."""
        if language == "pt":
            if feature in ("active_labor_cases", "active_tax_cases", "new_cases_30d"):
                return "acima do nível aceitável"
            if feature in ("dscr", "current_ratio", "interest_coverage"):
                return "abaixo da mediana do setor"
            if feature in ("net_debt_ebitda",):
                return "elevado em relação aos pares do setor"
            if feature in ("ubo_has_default", "has_regulatory_action", "ownership_change_90d"):
                return "identificado na análise"
            return "impacto negativo identificado"
        else:
            if feature in ("active_labor_cases", "active_tax_cases", "new_cases_30d"):
                return "above acceptable threshold"
            if feature in ("dscr", "current_ratio", "interest_coverage"):
                return "below sector median"
            if feature in ("net_debt_ebitda",):
                return "elevated relative to sector peers"
            if feature in ("ubo_has_default", "has_regulatory_action", "ownership_change_90d"):
                return "identified during review"
            return "negative impact identified"

    def _render_notice(
        self,
        decision: str,
        factors: list[dict],
        jurisdiction: str,
        language: str,
        generated_at: str,
    ) -> str:
        """Render complete adverse action notice text."""
        lines = []
        decision_text = DECISION_TEXTS.get(decision, {}).get(language, decision)
        lines.append(decision_text)
        lines.append("")

        if language == "pt":
            if factors:
                lines.append("As principais razões para esta decisão são:")
                for f in factors:
                    lines.append(f"  {f['rank']}. {f['plain_language']}: {f['direction']}")
            lines.append("")
            lines.append(f"Base regulatória: {REGULATORY_REFS.get(jurisdiction, '')}")
            lines.append(f"Gerado em: {generated_at}")
            lines.append("")
            lines.append(
                "Você tem o direito de solicitar a revisão desta decisão e obter "
                "explicações adicionais sobre os critérios utilizados."
            )
        else:
            if factors:
                lines.append("The principal reasons for this decision are:")
                for f in factors:
                    lines.append(f"  {f['rank']}. {f['plain_language']}: {f['direction']}")
            lines.append("")
            lines.append(f"Regulatory basis: {REGULATORY_REFS.get(jurisdiction, '')}")
            lines.append(f"Generated at: {generated_at}")
            lines.append("")
            lines.append(
                "You have the right to request a review of this decision and to obtain "
                "additional information about the specific reasons for it."
            )

        return "\n".join(lines)
