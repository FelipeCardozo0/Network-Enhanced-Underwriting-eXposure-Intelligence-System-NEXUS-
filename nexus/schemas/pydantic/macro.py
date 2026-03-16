"""Pydantic v2 macro-economic models."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class MacroSnapshot(BaseModel):
    series_name: str
    series_code: Optional[str] = None
    date: str
    value: Optional[float] = None
    source: str
    jurisdiction: str
    ingested_at: datetime
