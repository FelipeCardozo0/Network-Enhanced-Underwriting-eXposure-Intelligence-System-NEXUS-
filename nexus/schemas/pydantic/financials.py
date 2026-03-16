"""Pydantic v2 financial statement models."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class FinancialFact(BaseModel):
    entity_id: str
    entity_name: str = ""
    concept: str
    unit: str = "USD"
    value: Optional[float] = None
    period_start: Optional[str] = None
    period_end: str
    form: str = ""
    filed: Optional[str] = None
    accession: Optional[str] = None
    source: str
    jurisdiction: str
    ingested_at: datetime


class FinancialSummary(BaseModel):
    entity_id: str
    entity_name: str = ""
    revenues_ttm: Optional[float] = None
    net_income_ttm: Optional[float] = None
    total_assets: Optional[float] = None
    total_liabilities: Optional[float] = None
    long_term_debt: Optional[float] = None
    operating_income_ttm: Optional[float] = None
    cash: Optional[float] = None
    stockholders_equity: Optional[float] = None
    employees: Optional[int] = None
    source: str
    jurisdiction: str
    ingested_at: datetime
