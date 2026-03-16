"""
ReceitaFederalIngester — CNPJ lookup via publica.cnpj.ws.

Public API, no key required. Rate limit: 3 requests/second.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

_CNPJ_RE = re.compile(r"\D")
_BASE_URL = "https://publica.cnpj.ws/cnpj/{cnpj}"


def normalize_cnpj(raw: str) -> str:
    """Strip non-digits and zero-pad to 14 digits."""
    digits = _CNPJ_RE.sub("", str(raw))
    if len(digits) > 14:
        raise ValueError(f"CNPJ too long after stripping: {raw!r}")
    return digits.zfill(14)


class ReceitaFederalIngester(BaseIngester):
    source_name = "receita_federal"
    jurisdiction = "BR"
    update_frequency = "monthly"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._semaphore = asyncio.Semaphore(3)  # max 3 concurrent → 3 req/s
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=30.0,
                headers={"Accept": "application/json"},
            )
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        """Fetch raw CNPJ data. entity_id may be formatted or unformatted."""
        cnpj = normalize_cnpj(entity_id)
        client = await self._get_client()
        url = _BASE_URL.format(cnpj=cnpj)

        async with self._semaphore:
            try:
                response = await client.get(url)
            except httpx.RequestError as exc:
                raise IngestError(f"HTTP error fetching CNPJ {cnpj}: {exc}") from exc

        if response.status_code == 404:
            return {"_not_found": True, "_cnpj": cnpj}
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 10))
            self.log.warning("rate_limited", cnpj=cnpj, retry_after=retry_after)
            await asyncio.sleep(retry_after)
            raise IngestError(f"Rate limited on CNPJ {cnpj}")

        response.raise_for_status()
        return response.json()

    def normalize(self, raw: dict) -> dict:
        """Map raw publica.cnpj.ws response to entity_event canonical schema."""
        now = datetime.now(tz=timezone.utc)

        if raw.get("_not_found"):
            return {
                "nexus_entity_id": None,
                "cnpj": raw["_cnpj"],
                "razao_social": "",
                "nome_fantasia": None,
                "cnae_principal": "",
                "cnaes_secundarios": [],
                "natureza_juridica": "",
                "situacao_cadastral": "NOT_FOUND",
                "data_situacao_cadastral": None,
                "data_abertura": None,
                "capital_social": None,
                "porte": None,
                "socios": [],
                "endereco": {},
                "telefones": [],
                "email": None,
                "source": self.source_name,
                "jurisdiction": self.jurisdiction,
                "ingested_at": now.isoformat(),
            }

        # Extract primary CNAE
        cnae_principal = ""
        if raw.get("cnae_fiscal"):
            cnae_principal = str(raw["cnae_fiscal"]).zfill(7)

        # Extract secondary CNAEs
        cnaes_secundarios = []
        for item in raw.get("cnae_fiscal_secundario", []):
            code = item.get("codigo") or item.get("cnae")
            if code:
                cnaes_secundarios.append(str(code).zfill(7))

        # Normalize socios / QSA
        socios = []
        for s in raw.get("qsa", []):
            socios.append({
                "cpf_cnpj_socio": s.get("cnpj_cpf_do_socio", ""),
                "nome_socio": s.get("nome_socio", ""),
                "qualificacao": (s.get("qualificacao_socio") or {}).get("descricao", "")
                    if isinstance(s.get("qualificacao_socio"), dict)
                    else s.get("qualificacao_socio", ""),
                "data_entrada": s.get("data_entrada_sociedade"),
                "faixa_etaria": (s.get("faixa_etaria") or {}).get("descricao")
                    if isinstance(s.get("faixa_etaria"), dict)
                    else s.get("faixa_etaria"),
            })

        # Normalize address
        endereco_raw = raw.get("estabelecimento", raw)
        cidade = endereco_raw.get("cidade") or {}
        estado = endereco_raw.get("estado") or {}
        pais = endereco_raw.get("pais") or {}
        endereco = {
            "logradouro": endereco_raw.get("logradouro", ""),
            "numero": endereco_raw.get("numero", ""),
            "complemento": endereco_raw.get("complemento", ""),
            "bairro": endereco_raw.get("bairro", ""),
            "municipio": cidade.get("nome", "") if isinstance(cidade, dict) else endereco_raw.get("municipio", ""),
            "uf": estado.get("sigla", "") if isinstance(estado, dict) else endereco_raw.get("uf", ""),
            "cep": endereco_raw.get("cep", ""),
            "pais": pais.get("nome", "Brasil") if isinstance(pais, dict) else "Brasil",
        }

        # Normalize phones
        telefones = []
        for ddd_key, tel_key in [("ddd_telefone_1", "telefone_1"), ("ddd_telefone_2", "telefone_2")]:
            ddd = raw.get(ddd_key)
            tel = raw.get(tel_key)
            if ddd and tel:
                telefones.append(f"({ddd}) {tel}")

        situacao = raw.get("descricao_situacao_cadastral") or raw.get("situacao_cadastral", "")
        porte_map = {"00": "NAO_INFORMADO", "01": "ME", "03": "EPP", "05": "DEMAIS"}
        porte_code = str(raw.get("porte", "00"))

        natureza = raw.get("natureza_juridica") or {}
        natureza_code = natureza.get("codigo", "") if isinstance(natureza, dict) else str(natureza)

        return {
            "nexus_entity_id": None,
            "cnpj": normalize_cnpj(
                raw.get("cnpj")
                or (raw.get("estabelecimento") or {}).get("cnpj", "")
                or raw.get("_cnpj", "")
            ),
            "razao_social": raw.get("razao_social", ""),
            "nome_fantasia": raw.get("nome_fantasia")
                or (raw.get("estabelecimento") or {}).get("nome_fantasia"),
            "cnae_principal": cnae_principal,
            "cnaes_secundarios": cnaes_secundarios,
            "natureza_juridica": natureza_code,
            "situacao_cadastral": situacao.upper().replace(" ", "_") if situacao else "DESCONHECIDA",
            "data_situacao_cadastral": raw.get("data_situacao_cadastral"),
            "data_abertura": raw.get("data_inicio_atividade"),
            "capital_social": float(raw["capital_social"]) if raw.get("capital_social") else None,
            "porte": porte_map.get(porte_code, "DEMAIS"),
            "socios": socios,
            "endereco": endereco,
            "telefones": telefones,
            "email": raw.get("email"),
            "source": self.source_name,
            "jurisdiction": self.jurisdiction,
            "ingested_at": now.isoformat(),
        }

    async def fetch_bulk(
        self, entity_ids: list[str], **kwargs
    ) -> AsyncGenerator[dict, None]:
        """Async generator: fetch and normalize CNPJs with semaphore rate limiting."""

        async def _fetch_one(cnpj_raw: str) -> dict:
            try:
                raw = await self.fetch(cnpj_raw)
                return self.normalize(raw)
            except Exception as exc:
                self.log.error("bulk_fetch_error", cnpj=cnpj_raw, error=str(exc))
                cnpj = normalize_cnpj(cnpj_raw)
                return {
                    "nexus_entity_id": None,
                    "cnpj": cnpj,
                    "razao_social": "",
                    "nome_fantasia": None,
                    "cnae_principal": "",
                    "cnaes_secundarios": [],
                    "natureza_juridica": "",
                    "situacao_cadastral": "ERROR",
                    "data_situacao_cadastral": None,
                    "data_abertura": None,
                    "capital_social": None,
                    "porte": None,
                    "socios": [],
                    "endereco": {},
                    "telefones": [],
                    "email": None,
                    "source": self.source_name,
                    "jurisdiction": self.jurisdiction,
                    "ingested_at": datetime.now(tz=timezone.utc).isoformat(),
                }

        tasks = [asyncio.create_task(_fetch_one(eid)) for eid in entity_ids]
        for coro in asyncio.as_completed(tasks):
            result = await coro
            yield result

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
