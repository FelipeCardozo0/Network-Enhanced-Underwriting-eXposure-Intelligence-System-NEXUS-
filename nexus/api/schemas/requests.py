"""Pydantic v2 request schemas for the NEXUS Credit Intelligence API."""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ObligorAssessmentRequest(BaseModel):
    """Full credit underwriting request for a single obligor."""

    source_id: str = Field(..., description="CNPJ (14 digits, BR) or EIN (US)")
    source_id_type: Literal["CNPJ", "EIN"]
    jurisdiction: Literal["BR", "US"]

    requested_amount: float = Field(..., gt=0, description="Credit amount in local currency")
    currency: Literal["BRL", "USD"]
    tenor_months: int = Field(..., ge=1, le=360)
    asset_class: str = Field(..., description="e.g. DUPLICATA, AUTO_LOAN, CCB, CREDIT_CARD")
    collateral_type: Optional[str] = None
    collateral_estimated_value: Optional[float] = None

    evaluation_date: Optional[date] = None
    language: Literal["en", "pt"] = "en"
    generate_memo: bool = True
    memo_detail_level: Literal["summary", "standard", "detailed"] = "standard"

    @field_validator("source_id")
    @classmethod
    def validate_source_id(cls, v: str, info) -> str:
        id_type = info.data.get("source_id_type")
        digits = "".join(c for c in v if c.isdigit())
        if id_type == "CNPJ":
            if len(digits) != 14:
                raise ValueError("CNPJ must contain exactly 14 digits")
        elif id_type == "EIN":
            if len(digits) != 9:
                raise ValueError("EIN must contain exactly 9 digits")
        return digits


class ObligorScoreRequest(BaseModel):
    """Lightweight real-time scoring request (no memo, uses cached features)."""
    source_id: str
    source_id_type: Literal["CNPJ", "EIN"]
    jurisdiction: Literal["BR", "US"]
    use_cached_features: bool = True


class GraphTraversalRequest(BaseModel):
    nei: str = Field(..., description="NEXUS Entity ID (UUID)")
    max_hops: int = Field(3, ge=1, le=5)
    include_positive_nodes: bool = False
    signal_types: Optional[list[str]] = None


class PoolMetricsRequest(BaseModel):
    fidc_id: str
    forecast_months: int = Field(3, ge=1, le=12)
    stress_scenarios: bool = True


class ABSDealRequest(BaseModel):
    deal_id: str
    prepayment_model: Literal["CPR", "PSA", "DYNAMIC"] = "DYNAMIC"
    base_cpr: Optional[float] = None
    psa_speed: Optional[float] = None
    base_cnl: Optional[float] = None


class AlertAcknowledgeRequest(BaseModel):
    analyst_id: str
    note: Optional[str] = None
