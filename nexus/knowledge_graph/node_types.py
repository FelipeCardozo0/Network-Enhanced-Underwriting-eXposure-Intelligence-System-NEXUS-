"""Neo4j node label definitions for NEXUS Knowledge Graph."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class CompanyNode:
    nei: str
    cnpj: Optional[str] = None
    ein: Optional[str] = None
    name: str = ""
    jurisdiction: str = ""
    industry_code: str = ""
    status: str = ""
    registered_capital: Optional[float] = None
    size_class: Optional[str] = None

    LABEL = "COMPANY"
    MERGE_KEY = "nei"


@dataclass
class IndividualNode:
    """LGPD compliance: NEVER store raw CPF. Store only hashed identifiers."""
    cpf_hash: str
    name_hash: str = ""
    jurisdiction: str = ""

    LABEL = "INDIVIDUAL"
    MERGE_KEY = "cpf_hash"


@dataclass
class LitigationNode:
    process_number: str
    tribunal: str = ""
    class_code: str = ""
    filing_date: Optional[str] = None
    estimated_value: Optional[float] = None
    status: str = ""
    is_labor: bool = False
    is_tax: bool = False
    jurisdiction: str = ""

    LABEL = "LITIGATION"
    MERGE_KEY = "process_number"


@dataclass
class CollateralNode:
    id: str
    type: str = ""
    description: str = ""
    estimated_value: Optional[float] = None
    encumbrance_count: int = 0
    jurisdiction: str = ""

    LABEL = "COLLATERAL"
    MERGE_KEY = "id"


@dataclass
class FIDCFundNode:
    cnpj_fundo: str
    name: str = ""
    status: str = "ATIVO"
    pl_total: Optional[float] = None
    subordination_ratio: Optional[float] = None
    inadimplencia_90d: Optional[float] = None

    LABEL = "FIDC_FUND"
    MERGE_KEY = "cnpj_fundo"


@dataclass
class ABSDealNode:
    deal_id: str
    issuer_name: str = ""
    asset_class: str = ""
    tranche_count: Optional[int] = None
    total_issuance_usd: Optional[float] = None
    close_date: Optional[str] = None

    LABEL = "ABS_DEAL"
    MERGE_KEY = "deal_id"
