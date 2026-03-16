"""
CNJDatajudIngester — Federal and state court litigation data.

API: api-publica.datajud.cnj.jus.br (ElasticSearch-style POST)
Auth: APIKey header
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

TRIBUNALS = [
    "tjsp", "tjrj", "tjmg", "tjba", "tjrs",
    "tjpr", "trf1", "trf2", "trf3", "trf4", "tst",
]

_BASE_URL = "https://api-publica.datajud.cnj.jus.br/api_publica_{tribunal}/_search"

_LABOR_KEYWORDS = {"reclamatória trabalhista", "trabalhista", "clt", "dissídio"}
_TAX_KEYWORDS = {"execução fiscal", "tributário", "ação fiscal", "fazenda pública"}
_COMMERCIAL_KEYWORDS = {"recuperação judicial", "falência", "concordata", "duplicata"}


def _is_labor(class_code: str, subjects: list[str]) -> bool:
    text = (class_code + " " + " ".join(subjects)).lower()
    return any(k in text for k in _LABOR_KEYWORDS)


def _is_tax(class_code: str, subjects: list[str]) -> bool:
    text = (class_code + " " + " ".join(subjects)).lower()
    return any(k in text for k in _TAX_KEYWORDS)


def _is_commercial(class_code: str, subjects: list[str]) -> bool:
    text = (class_code + " " + " ".join(subjects)).lower()
    return any(k in text for k in _COMMERCIAL_KEYWORDS)


class CNJDatajudIngester(BaseIngester):
    source_name = "cnj_datajud"
    jurisdiction = "BR"
    update_frequency = "daily"

    def __init__(self, api_key: str, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._api_key = api_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=60.0,
                headers={
                    "Authorization": f"APIKey {self._api_key}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    def _build_query(self, cnpj: str) -> dict:
        return {
            "query": {
                "bool": {
                    "should": [
                        {"match": {"numeroProcesso": cnpj}},
                        {"match": {"partes.cpfCnpj": cnpj}},
                    ],
                    "minimum_should_match": 1,
                }
            },
            "size": 100,
            "_source": [
                "numeroProcesso", "tribunal", "classe", "assunto",
                "dataAjuizamento", "ultimoMovimento", "valor",
                "partes", "orgaoJulgador", "situacao",
            ],
        }

    async def _fetch_tribunal(self, cnpj: str, tribunal: str) -> list[dict]:
        client = await self._get_client()
        url = _BASE_URL.format(tribunal=tribunal)
        try:
            response = await client.post(url, json=self._build_query(cnpj))
            if response.status_code == 404:
                return []
            if response.status_code == 429:
                await asyncio.sleep(10)
                raise IngestError(f"Rate limited on tribunal {tribunal}")
            response.raise_for_status()
            data = response.json()
            return data.get("hits", {}).get("hits", [])
        except httpx.RequestError as exc:
            self.log.warning("tribunal_fetch_error", tribunal=tribunal, cnpj=cnpj, error=str(exc))
            return []

    async def fetch(self, entity_id: str, tribunal: str = "all", **kwargs) -> dict:
        """Fetch litigation data. If tribunal='all', fans out to all 11 endpoints."""
        if tribunal == "all":
            tasks = [self._fetch_tribunal(entity_id, t) for t in TRIBUNALS]
            results = await asyncio.gather(*tasks)
            all_hits = [hit for hits in results for hit in hits]
        else:
            all_hits = await self._fetch_tribunal(entity_id, tribunal)

        return {"cnpj": entity_id, "hits": all_hits}

    def normalize(self, raw: dict) -> dict:
        """Map raw ElasticSearch hits to litigation_event canonical schema."""
        now = datetime.now(tz=timezone.utc)
        cases = []
        for hit in raw.get("hits", []):
            src = hit.get("_source", {})

            class_code = ""
            if isinstance(src.get("classe"), dict):
                class_code = src["classe"].get("nome", "")
            elif isinstance(src.get("classe"), str):
                class_code = src["classe"]

            subjects = []
            for s in src.get("assunto", []):
                if isinstance(s, dict):
                    subjects.append(s.get("nome", ""))
                elif isinstance(s, str):
                    subjects.append(s)

            parties = []
            for p in src.get("partes", []):
                parties.append({
                    "name": p.get("nome", ""),
                    "cpf_cnpj": p.get("cpfCnpj", ""),
                    "type": p.get("polo", "UNKNOWN").upper(),
                })

            status_raw = ""
            if isinstance(src.get("situacao"), dict):
                status_raw = src["situacao"].get("nome", "")
            elif isinstance(src.get("situacao"), str):
                status_raw = src["situacao"]

            status_map = {
                "em tramitação": "EM_ANDAMENTO",
                "arquivado": "ARQUIVADO",
                "extinto": "EXTINTO",
                "julgado": "JULGADO",
            }
            status = status_map.get(status_raw.lower(), "EM_ANDAMENTO")

            try:
                value = float(src.get("valor") or 0) or None
            except (TypeError, ValueError):
                value = None

            orgao = src.get("orgaoJulgador") or {}
            court = orgao.get("nome", "") if isinstance(orgao, dict) else str(orgao)

            ult_mov = src.get("ultimoMovimento") or {}
            last_movement = ult_mov.get("dataHora") if isinstance(ult_mov, dict) else ult_mov

            cases.append({
                "process_number": src.get("numeroProcesso", ""),
                "tribunal": src.get("tribunal", ""),
                "class_code": class_code,
                "subject_codes": subjects,
                "filing_date": src.get("dataAjuizamento"),
                "last_movement_date": last_movement,
                "estimated_value_brl": value,
                "parties": parties,
                "court": court,
                "status": status,
                "is_labor": _is_labor(class_code, subjects),
                "is_tax": _is_tax(class_code, subjects),
                "is_commercial": _is_commercial(class_code, subjects),
                "jurisdiction": self.jurisdiction,
                "source": self.source_name,
                "ingested_at": now.isoformat(),
            })

        return {
            "cnpj": raw["cnpj"],
            "cases": cases,
            "litigation_summary": self._compute_summary(raw["cnpj"], cases),
        }

    def _compute_summary(self, cnpj: str, cases: list[dict]) -> dict:
        active = [c for c in cases if c["status"] == "EM_ANDAMENTO"]
        labor = [c for c in active if c["is_labor"]]
        tax = [c for c in active if c["is_tax"]]

        values = [c["estimated_value_brl"] for c in active if c["estimated_value_brl"]]
        median_value = sorted(values)[len(values) // 2] if values else 0.0

        total_exposure = sum(
            c["estimated_value_brl"] if c["estimated_value_brl"] else median_value
            for c in active
        )

        return {
            "cnpj": cnpj,
            "total_active_cases": len(active),
            "labor_cases_active": len(labor),
            "tax_cases_active": len(tax),
            "estimated_total_exposure_brl": total_exposure,
        }

    async def fetch_bulk(
        self, entity_ids: list[str], **kwargs
    ) -> AsyncGenerator[dict, None]:
        for cnpj in entity_ids:
            raw = await self.fetch(cnpj)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
