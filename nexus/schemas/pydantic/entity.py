"""Pydantic v2 canonical entity models."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SourceIdType(str, Enum):
    CNPJ = "CNPJ"
    EIN = "EIN"
    CPF = "CPF"
    SSN = "SSN"
    OTHER = "OTHER"


class ControllingParty(BaseModel):
    party_id: str
    party_id_type: str
    party_name: str
    ownership_pct: Optional[float] = None
    role: str
    entry_date: Optional[date] = None


class Address(BaseModel):
    logradouro: Optional[str] = None
    numero: Optional[str] = None
    complemento: Optional[str] = None
    bairro: Optional[str] = None
    municipio: Optional[str] = None
    uf: Optional[str] = None
    cep: Optional[str] = None
    pais: Optional[str] = None


class CanonicalEntity(BaseModel):
    nexus_entity_id: Optional[UUID] = None
    source_id: str
    source_id_type: SourceIdType
    legal_name: str
    trade_name: Optional[str] = None
    industry_code: str = ""
    industry_code_system: str = ""
    legal_form: str = ""
    registration_status: str = ""
    registration_date: Optional[date] = None
    registered_capital: Optional[float] = None
    size_class: Optional[str] = None
    country: str
    state: Optional[str] = None
    city: Optional[str] = None
    controlling_parties: list[ControllingParty] = Field(default_factory=list)
    source: str
    jurisdiction: str
    ingested_at: datetime
