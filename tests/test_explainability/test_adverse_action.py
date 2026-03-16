"""
Tests for AdverseActionGenerator.

- Top 5 adverse factors listed when ≥5 features have nonzero SHAP
- All listed adverse factors have positive SHAP values
- Notice includes non-empty regulatory_reference
"""

from __future__ import annotations

import pytest

from nexus.explainability.adverse_action import AdverseActionGenerator


def _make_shap_explanation(n_positive: int = 8, n_negative: int = 4) -> dict:
    """Create a mock SHAP explanation with n_positive adverse and n_negative protective features."""
    feature_names = [
        "dscr", "net_debt_ebitda", "ler", "cprs", "active_labor_cases",
        "active_tax_cases", "sentiment_score_90d", "reclame_aqui_score",
        "ubo_has_default", "data_vintage_days", "ownership_change_90d",
        "current_ratio",
    ]
    shap_positive = [
        {"feature": feature_names[i], "shap": 0.05 * (i + 1), "feature_value": float(i)}
        for i in range(n_positive)
    ]
    shap_negative = [
        {"feature": feature_names[i + n_positive], "shap": -0.03 * (i + 1), "feature_value": float(i)}
        for i in range(n_negative)
    ]
    return {
        "base_value": 0.05,
        "predicted_value": 0.12,
        "top_positive_features": sorted(shap_positive, key=lambda x: x["shap"], reverse=True),
        "top_negative_features": sorted(shap_negative, key=lambda x: x["shap"]),
        "waterfall_data": shap_positive + shap_negative,
        "shap_values": {**{f["feature"]: f["shap"] for f in shap_positive},
                        **{f["feature"]: f["shap"] for f in shap_negative}},
    }


class TestAdverseActionGenerator:

    def setup_method(self):
        self.generator = AdverseActionGenerator()

    def test_top_5_factors_listed(self):
        """Notice always contains exactly 5 factors when ≥5 features have nonzero SHAP."""
        explanation = _make_shap_explanation(n_positive=8)
        result = self.generator.generate(
            shap_explanation=explanation,
            decision="DECLINED",
            jurisdiction="BR",
            language="en",
        )
        assert len(result["top_adverse_factors"]) == 5, (
            f"Expected 5 adverse factors, got {len(result['top_adverse_factors'])}"
        )

    def test_fewer_factors_when_limited_positive_shap(self):
        """If only 3 features have positive SHAP, only 3 factors should be listed."""
        explanation = _make_shap_explanation(n_positive=3)
        result = self.generator.generate(
            shap_explanation=explanation,
            decision="DECLINED",
            jurisdiction="US",
            language="en",
        )
        assert len(result["top_adverse_factors"]) == 3

    def test_adverse_factors_are_positive_shap(self):
        """All listed adverse factors must have positive SHAP values (increase PD)."""
        explanation = _make_shap_explanation(n_positive=6)
        result = self.generator.generate(
            shap_explanation=explanation,
            decision="DECLINED",
            jurisdiction="BR",
            language="pt",
        )
        for factor in result["top_adverse_factors"]:
            assert factor["pd_contribution_bps"] > 0, (
                f"Factor '{factor['factor_code']}' has non-positive PD contribution: "
                f"{factor['pd_contribution_bps']} bps"
            )

    def test_notice_includes_regulatory_reference(self):
        """Output dict must include non-empty regulatory_reference field."""
        explanation = _make_shap_explanation()
        for jurisdiction in ("BR", "US"):
            result = self.generator.generate(
                shap_explanation=explanation,
                decision="DECLINED",
                jurisdiction=jurisdiction,
                language="en",
            )
            assert result.get("regulatory_reference"), (
                f"Missing regulatory_reference for jurisdiction={jurisdiction}"
            )
            assert len(result["regulatory_reference"]) > 10, (
                f"regulatory_reference seems too short: {result['regulatory_reference']!r}"
            )

    def test_notice_text_not_empty(self):
        """notice_text must be a non-empty string."""
        explanation = _make_shap_explanation()
        result = self.generator.generate(
            shap_explanation=explanation,
            decision="DECLINED",
            jurisdiction="BR",
            language="en",
        )
        assert isinstance(result["notice_text"], str)
        assert len(result["notice_text"]) > 50, "Notice text too short"

    def test_portuguese_notice_generated(self):
        """Portuguese notices should differ from English ones."""
        explanation = _make_shap_explanation()
        result_en = self.generator.generate(explanation, "DECLINED", "BR", "en")
        result_pt = self.generator.generate(explanation, "DECLINED", "BR", "pt")
        assert result_en["notice_text"] != result_pt["notice_text"], (
            "English and Portuguese notices should be different"
        )
        # Portuguese notice should contain Portuguese keywords
        assert any(
            word in result_pt["notice_text"]
            for word in ["solicitação", "crédito", "recusada", "razões", "regulatória"]
        ), "Portuguese notice doesn't contain expected Portuguese keywords"

    def test_factors_ranked_by_pd_contribution(self):
        """Adverse factors should be sorted by descending PD contribution."""
        explanation = _make_shap_explanation(n_positive=8)
        result = self.generator.generate(explanation, "DECLINED", "BR", "en")
        contributions = [f["pd_contribution_bps"] for f in result["top_adverse_factors"]]
        for i in range(len(contributions) - 1):
            assert contributions[i] >= contributions[i + 1], (
                f"Factors should be sorted descending by PD contribution. "
                f"Position {i}: {contributions[i]:.1f} bps, Position {i+1}: {contributions[i+1]:.1f} bps"
            )

    def test_approved_with_conditions_decision(self):
        """APPROVED_WITH_CONDITIONS decision should be reflected in notice text."""
        explanation = _make_shap_explanation()
        result = self.generator.generate(
            explanation, "APPROVED_WITH_CONDITIONS", "US", "en"
        )
        assert result["decision"] == "APPROVED_WITH_CONDITIONS"
        assert "approved" in result["notice_text"].lower()

    def test_generated_at_field_present(self):
        """Output dict should include a generated_at ISO timestamp."""
        explanation = _make_shap_explanation()
        result = self.generator.generate(explanation, "DECLINED", "BR", "en")
        assert "generated_at" in result
        assert result["generated_at"]  # Non-empty
