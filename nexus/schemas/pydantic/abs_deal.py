"""Pydantic v2 ABS deal models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class ABSDealSnapshot(BaseModel):
    deal_id: str
    issuer_name: str
    issuer_cik: str = ""
    asset_class: str
    tranche_count: Optional[int] = None
    total_issuance_usd: Optional[float] = None
    close_date: Optional[date] = None
    pool_size_usd: Optional[float] = None
    wac: Optional[float] = None
    wal: Optional[float] = None
    enhancement_pct: Optional[float] = None
    accession_number: Optional[str] = None
    source: str
    jurisdiction: str
    ingested_at: datetime
