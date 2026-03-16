"""Pydantic v2 litigation models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class LitigationParty(BaseModel):
    name: str
    cpf_cnpj: str = ""
    type: str


class LitigationEvent(BaseModel):
    process_number: str
    tribunal: str
    class_code: str = ""
    subject_codes: list[str] = []
    filing_date: Optional[date] = None
    last_movement_date: Optional[date] = None
    estimated_value_brl: Optional[float] = None
    parties: list[LitigationParty] = []
    court: str = ""
    status: str
    is_labor: bool = False
    is_tax: bool = False
    is_commercial: bool = False
    source: str
    jurisdiction: str
    ingested_at: datetime


class LitigationSummary(BaseModel):
    cnpj: str
    total_active_cases: int = 0
    labor_cases_active: int = 0
    tax_cases_active: int = 0
    commercial_cases_active: int = 0
    estimated_total_exposure_brl: float = 0.0
    computed_at: datetime
