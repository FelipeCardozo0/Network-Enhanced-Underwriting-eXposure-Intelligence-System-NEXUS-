"""Pydantic v2 FIDC models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class FIDCPoolSnapshot(BaseModel):
    cnpj_fundo: str
    competencia: date
    pl_total: Optional[float] = None
    pl_cotas_senior: Optional[float] = None
    pl_cotas_subordinadas: Optional[float] = None
    subordination_ratio: Optional[float] = None
    carteira_valor: Optional[float] = None
    inadimplencia_90d: Optional[float] = None
    inadimplencia_360d: Optional[float] = None
    numero_cotistas_senior: Optional[int] = None
    numero_cotistas_sub: Optional[int] = None
    cota_senior_valor: Optional[float] = None
    cota_subordinada_valor: Optional[float] = None
    taxa_adm: Optional[float] = None
    retorno_senior_30d: Optional[float] = None
    retorno_senior_12m: Optional[float] = None
    excesso_de_spread: Optional[float] = None
    source: str
    jurisdiction: str
    ingested_at: datetime


class FIDCRegistry(BaseModel):
    cnpj_fundo: str
    nome_fundo: str
    administrador_cnpj: Optional[str] = None
    custodiante_cnpj: Optional[str] = None
    gestor_cnpj: Optional[str] = None
    data_constituicao: Optional[date] = None
    tipo: Optional[str] = None
    classe: Optional[str] = None
    status: str = "ATIVO"
