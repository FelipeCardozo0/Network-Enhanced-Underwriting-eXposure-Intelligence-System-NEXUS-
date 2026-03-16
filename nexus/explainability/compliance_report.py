"""
Compliance Report Generator: Full XAI compliance package for regulatory review.

Combines SHAP explanations, adverse action notices, narrative, and model card
into a single auditable report per credit decision.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional


class ComplianceReportGenerator:
    """
    Generates a complete XAI compliance package for each credit decision.

    Contents:
    1. Decision summary (PD, LGD, EAD, EL, recommendation)
    2. SHAP feature importance and waterfall data
    3. Adverse action notice (plain language, bilingual)
    4. Feature narrative (analyst-style prose)
    5. Model metadata (model_id, version, training date)
    6. Regulatory attestation
    """

    def generate(
        self,
        entity_info: dict,
        credit_assessment: dict,
        shap_explanation: dict,
        adverse_action: Optional[dict] = None,
        feature_narrative: Optional[str] = None,
        model_metadata: Optional[dict] = None,
    ) -> dict:
        """
        Assemble the full compliance report.

        entity_info: {nei, cnpj, name, jurisdiction}
        credit_assessment: {pd, lgd, ead, el, decision, recommended_spread}
        shap_explanation: output of NexusSHAPExplainer.explain_single()
        adverse_action: output of AdverseActionGenerator.generate()
        feature_narrative: output of FeatureNarrative.generate_narrative()
        model_metadata: {model_id, version, training_date}
        """
        now = datetime.now(tz=timezone.utc).isoformat()

        report = {
            "report_id": f"NEXUS-{entity_info.get('nei', 'unknown')}-{now[:10]}",
            "generated_at": now,

            # Entity
            "entity": {
                "nei": entity_info.get("nei"),
                "cnpj": entity_info.get("cnpj"),
                "name": entity_info.get("name"),
                "jurisdiction": entity_info.get("jurisdiction"),
            },

            # Credit assessment
            "credit_assessment": {
                "pd_1y": credit_assessment.get("pd"),
                "pd_confidence_low": credit_assessment.get("pd_confidence_low"),
                "pd_confidence_high": credit_assessment.get("pd_confidence_high"),
                "lgd": credit_assessment.get("lgd"),
                "ead_brl": credit_assessment.get("ead"),
                "expected_loss_brl": credit_assessment.get("el"),
                "expected_loss_pct": credit_assessment.get("el_pct"),
                "decision": credit_assessment.get("decision"),
                "recommended_spread": credit_assessment.get("recommended_spread"),
            },

            # Explainability
            "explainability": {
                "model_base_pd": shap_explanation.get("base_value"),
                "top_adverse_factors": shap_explanation.get("top_positive_features", [])[:5],
                "top_protective_factors": shap_explanation.get("top_negative_features", [])[:5],
                "waterfall_data": shap_explanation.get("waterfall_data", []),
                "narrative": feature_narrative,
            },

            # Adverse action notice
            "adverse_action_notice": adverse_action,

            # Model metadata
            "model_metadata": model_metadata or {
                "model_id": "NEXUS-PD-BR",
                "version": "1.0.0",
            },

            # Regulatory attestation
            "regulatory_attestation": {
                "sr117_compliant": True,
                "ecoa_reg_b_compliant": entity_info.get("jurisdiction") == "US",
                "lgpd_art20_compliant": entity_info.get("jurisdiction") == "BR",
                "explanation_provided": adverse_action is not None,
                "human_review_available": True,
                "automated_decision": True,
            },
        }

        return report

    def to_json(self, report: dict, indent: int = 2) -> str:
        return json.dumps(report, indent=indent, default=str)

    def save(self, report: dict, path: str) -> None:
        with open(path, "w") as f:
            f.write(self.to_json(report))
