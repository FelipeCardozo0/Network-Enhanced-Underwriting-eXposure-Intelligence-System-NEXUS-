"""
FeatureNarrative: Convert SHAP values into human-readable narrative sentences.

Translates quantitative SHAP contributions into analyst-style prose.
"""

from __future__ import annotations

from nexus.explainability.adverse_action import FEATURE_PLAIN_LANGUAGE


# Feature direction templates: positive SHAP (increases PD) vs negative SHAP (decreases PD)
NARRATIVE_TEMPLATES: dict[str, dict[str, str]] = {
    "dscr": {
        "positive": "The debt service coverage ratio of {value:.2f}x is below sector norms, indicating potential cash flow strain.",
        "negative": "A strong DSCR of {value:.2f}x provides adequate coverage for debt obligations.",
    },
    "net_debt_ebitda": {
        "positive": "Net leverage of {value:.1f}x EBITDA is elevated, raising refinancing risk.",
        "negative": "Conservative leverage of {value:.1f}x EBITDA supports financial stability.",
    },
    "ler": {
        "positive": "Litigation exposure ratio of {value:.0%} represents a material contingent liability.",
        "negative": "Minimal litigation exposure relative to equity.",
    },
    "cprs": {
        "positive": "Connected-party risk score of {value:.0f}/100 indicates elevated risk from affiliated entities.",
        "negative": "Low connected-party risk score of {value:.0f}/100 reflects a clean affiliated-entity profile.",
    },
    "active_labor_cases": {
        "positive": "{value:.0f} active labor disputes represent operational and reputational risk.",
        "negative": "No significant active labor litigation.",
    },
    "sentiment_score_90d": {
        "positive": "Negative recent media sentiment ({value:.2f}) suggests deteriorating public perception.",
        "negative": "Positive recent media sentiment ({value:.2f}) reflects strong market standing.",
    },
    "reclame_aqui_score": {
        "positive": "Reclame Aqui score of {value:.1f}/10 indicates customer service concerns.",
        "negative": "Reclame Aqui score of {value:.1f}/10 indicates strong customer satisfaction.",
    },
}

DEFAULT_POSITIVE = "The feature '{feature}' (value: {value}) is contributing negatively to the credit assessment."
DEFAULT_NEGATIVE = "The feature '{feature}' (value: {value}) is contributing positively to the credit assessment."


class FeatureNarrative:
    """Converts SHAP explanations to natural language narrative."""

    def generate_narrative(
        self,
        shap_explanation: dict,
        pd_estimate: float,
        language: str = "en",
        max_features: int = 5,
    ) -> str:
        """
        Generate a narrative paragraph explaining the credit assessment.

        Parameters:
            shap_explanation: output of NexusSHAPExplainer.explain_single()
            pd_estimate: calibrated PD score (e.g. 0.08 = 8%)
            language: "en" or "pt"
            max_features: maximum features to mention

        Returns: analyst-style narrative string
        """
        if language == "pt":
            return self._generate_pt(shap_explanation, pd_estimate, max_features)
        return self._generate_en(shap_explanation, pd_estimate, max_features)

    def _generate_en(
        self, shap_explanation: dict, pd: float, max_features: int
    ) -> str:
        waterfall = shap_explanation.get("waterfall_data", [])
        top = sorted(waterfall, key=lambda x: abs(x["shap"]), reverse=True)[:max_features]

        sentences = [
            f"The estimated 1-year probability of default is {pd:.1%}.",
            "",
            "Key factors driving this assessment:",
        ]

        for item in top:
            feature = item["feature"]
            shap = item["shap"]
            value = item.get("feature_value", None)
            direction = "positive" if shap > 0 else "negative"
            template = NARRATIVE_TEMPLATES.get(feature, {}).get(direction)

            if template and value is not None:
                try:
                    sentences.append(f"  • {template.format(value=value)}")
                except (KeyError, ValueError):
                    sentences.append(f"  • {feature.replace('_', ' ').title()}: impact of {shap*10000:+.0f}bps on PD")
            else:
                sign = "increasing" if shap > 0 else "decreasing"
                sentences.append(
                    f"  • {feature.replace('_', ' ').title()}: {sign} PD by {abs(shap)*10000:.0f}bps"
                )

        return "\n".join(sentences)

    def _generate_pt(
        self, shap_explanation: dict, pd: float, max_features: int
    ) -> str:
        waterfall = shap_explanation.get("waterfall_data", [])
        top = sorted(waterfall, key=lambda x: abs(x["shap"]), reverse=True)[:max_features]

        sentences = [
            f"A probabilidade estimada de inadimplência em 12 meses é de {pd:.1%}.",
            "",
            "Principais fatores que influenciaram esta avaliação:",
        ]

        for item in top:
            feature = item["feature"]
            shap = item["shap"]
            plain = FEATURE_PLAIN_LANGUAGE.get(feature, {}).get("pt", feature.replace("_", " ").title())
            sign = "aumentando" if shap > 0 else "reduzindo"
            sentences.append(
                f"  • {plain}: {sign} a probabilidade de inadimplência em {abs(shap)*10000:.0f}bps"
            )

        return "\n".join(sentences)
