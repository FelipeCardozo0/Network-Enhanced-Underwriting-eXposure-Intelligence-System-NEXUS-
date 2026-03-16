"""SerasaIngester — Serasa Experian credit bureau API (Brazil)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

_TOKEN_URL = "https://api.serasaexperian.com.br/security/oauth/v3/token"
_REPORT_URL = "https://api.serasaexperian.com.br/background-check/v1/companies/{cnpj}"


class SerasaIngester(BaseIngester):
    source_name = "serasa"
    jurisdiction = "BR"
    update_frequency = "weekly"

    def __init__(self, client_id: str, client_secret: str,
                 kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._client_id = client_id
        self._client_secret = client_secret
        self._access_token: str | None = None
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def _authenticate(self) -> str:
        client = await self._get_client()
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
        )
        resp.raise_for_status()
        self._access_token = resp.json()["access_token"]
        return self._access_token

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        if not self._access_token:
            await self._authenticate()
        client = await self._get_client()
        resp = await client.get(
            _REPORT_URL.format(cnpj=entity_id),
            headers={"Authorization": f"Bearer {self._access_token}"},
        )
        if resp.status_code == 401:
            await self._authenticate()
            resp = await client.get(
                _REPORT_URL.format(cnpj=entity_id),
                headers={"Authorization": f"Bearer {self._access_token}"},
            )
        if resp.status_code == 404:
            return {"_not_found": True, "cnpj": entity_id}
        resp.raise_for_status()
        return resp.json()

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        if raw.get("_not_found"):
            return {
                "cnpj": raw["cnpj"],
                "score": None,
                "has_derogatory": False,
                "protests_count": 0,
                "overdue_debts_count": 0,
                "source": self.source_name,
                "jurisdiction": self.jurisdiction,
                "ingested_at": now,
            }
        score_raw = raw.get("score", {})
        return {
            "cnpj": raw.get("cnpj", ""),
            "score": score_raw.get("score") if isinstance(score_raw, dict) else score_raw,
            "has_derogatory": bool(raw.get("negativacoes") or raw.get("derogatories")),
            "protests_count": len(raw.get("protestos", raw.get("protests", []))),
            "overdue_debts_count": len(raw.get("debitosPendentes", raw.get("overdue", []))),
            "source": self.source_name,
            "jurisdiction": self.jurisdiction,
            "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for cnpj in entity_ids:
            raw = await self.fetch(cnpj, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
