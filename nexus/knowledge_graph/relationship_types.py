"""Neo4j relationship type definitions for NEXUS Knowledge Graph."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class ControlsRel:
    ownership_pct: Optional[float] = None
    role: str = ""
    since_date: Optional[str] = None
    is_ubo: bool = False
    TYPE = "CONTROLS"


@dataclass
class SuppliesRel:
    estimated_annual_volume_brl: Optional[float] = None
    relationship_since: Optional[str] = None
    TYPE = "SUPPLIES"


@dataclass
class LitigatesRel:
    role: str = "DEFENDANT"
    case_value: Optional[float] = None
    TYPE = "LITIGATES"


@dataclass
class ManagesRel:
    title: str = ""
    since_date: Optional[str] = None
    is_current: bool = True
    TYPE = "MANAGES"


@dataclass
class SecuresRel:
    collateral_type: str = ""
    lien_priority: Optional[int] = None
    lien_amount: Optional[float] = None
    TYPE = "SECURES"


@dataclass
class OriginatesRel:
    first_origination_date: Optional[str] = None
    total_originated_brl: Optional[float] = None
    TYPE = "ORIGINATES"


@dataclass
class IssuedByRel:
    close_date: Optional[str] = None
    rating_at_issuance: Optional[str] = None
    TYPE = "ISSUED_BY"
