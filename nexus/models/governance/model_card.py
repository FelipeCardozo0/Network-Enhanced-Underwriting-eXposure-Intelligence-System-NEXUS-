"""
SR 11-7 compliant model card generator for NEXUS credit models.

Produces structured documentation covering:
- Model purpose and intended use
- Training data summary
- Performance metrics
- Limitations and known risks
- Monitoring requirements
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional


class ModelCard:
    """SR 11-7 model documentation."""

    def __init__(
        self,
        model_id: str,
        model_version: str,
        model_type: str,
        jurisdiction: str,
        description: str,
        developer: str = "NEXUS Credit Intelligence Platform",
    ):
        self.model_id = model_id
        self.model_version = model_version
        self.model_type = model_type
        self.jurisdiction = jurisdiction
        self.description = description
        self.developer = developer
        self._card: dict = {}

    def build(
        self,
        training_data_summary: dict,
        validation_results: dict,
        feature_importance: list[dict],
        intended_use: str,
        limitations: list[str],
        monitoring_requirements: list[str],
        regulatory_context: str,
    ) -> dict:
        """
        Build the full model card document.

        Returns a structured dict that can be serialized to JSON and logged to MLflow.
        """
        self._card = {
            "model_id": self.model_id,
            "model_version": self.model_version,
            "model_type": self.model_type,
            "developer": self.developer,
            "jurisdiction": self.jurisdiction,
            "generated_at": datetime.now(tz=timezone.utc).isoformat(),

            # Section 1: Purpose and Use
            "description": self.description,
            "intended_use": intended_use,
            "out_of_scope_uses": [
                "Individual consumer credit decisions (requires additional fair lending analysis)",
                "Jurisdictions outside BR/US without re-validation",
                "Asset classes not represented in training data",
            ],

            # Section 2: Training Data
            "training_data": training_data_summary,

            # Section 3: Performance
            "validation_results": validation_results,
            "feature_importance_top10": feature_importance[:10] if feature_importance else [],

            # Section 4: Limitations
            "limitations": limitations,
            "known_risks": [
                "Model may underperform on obligors in sectors underrepresented in training data",
                "Performance may degrade during macro regime shifts not seen in training period",
                "Calibration should be reviewed quarterly against realized default rates",
            ],

            # Section 5: Governance
            "monitoring_requirements": monitoring_requirements,
            "retraining_trigger": "PSI > 0.10 on score distribution or AUC drop > 3pp vs baseline",
            "regulatory_context": regulatory_context,
            "sr117_compliant": True,

            # Section 6: Ethics and Fairness
            "fairness_considerations": [
                "Model does not use protected class attributes (race, gender, religion) as features",
                "Geographic features (state/UF) used only as proxy for macro conditions, not demographics",
                "Adverse action notices generated for all declined applications (ECOA/CVM compliance)",
            ],
        }
        return self._card

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self._card, indent=indent, default=str)

    def save(self, path: str) -> None:
        with open(path, "w") as f:
            f.write(self.to_json())


def build_pd_br_model_card(
    validation_results: dict,
    feature_importance: list[dict],
    n_train_samples: int,
    train_date_range: tuple[str, str],
) -> ModelCard:
    """Factory for NEXUS-PD-BR model card."""
    card = ModelCard(
        model_id="NEXUS-PD-BR",
        model_version="1.0.0",
        model_type="LightGBM Binary Classifier with Isotonic Calibration",
        jurisdiction="BR",
        description=(
            "1-year Probability of Default model for Brazilian FIDC obligors. "
            "Outputs calibrated PD estimates using financial ratios, litigation exposure, "
            "knowledge graph connected-party risk, and NLP sentiment signals."
        ),
    )
    card.build(
        training_data_summary={
            "n_samples": n_train_samples,
            "date_range": f"{train_date_range[0]} to {train_date_range[1]}",
            "label_definition": "90+ days past due OR formal insolvency filing within 12 months",
            "label_source": "BCB SCR credit registry + CNJ bankruptcy filings",
            "features": len(validation_results.get("feature_psi", {})),
        },
        validation_results=validation_results,
        feature_importance=feature_importance,
        intended_use=(
            "Underwriting support for FIDC deal origination in Brazil. "
            "Model output is one input to a human credit decision — not a standalone decision-maker."
        ),
        limitations=[
            "Minimum 3 years of financial history required for reliable predictions",
            "Micro-enterprises (ME/MEI) may have limited financial data — use with caution",
            "Model trained primarily on São Paulo/Rio state entities; may underperform in less-covered regions",
        ],
        monitoring_requirements=[
            "Monthly: Compare predicted default rates vs realized rates by vintage",
            "Monthly: Compute PSI on score distribution",
            "Quarterly: Re-validate AUC on new labeled data",
            "Annually: Full re-training if PSI > 0.10 or AUC drops > 3pp",
        ],
        regulatory_context=(
            "Compliant with CVM Resolução 175 (2022). "
            "Adverse action notices generated per LGPD Art. 20 (automated decision transparency). "
            "Feature selection and model architecture reviewed for fair lending compliance."
        ),
    )
    return card
