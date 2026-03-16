"""BCBOpenFinanceIngester — Banco Central Open Finance API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

_BASE_URL = "https://openfinance.bcb.gov.br/api/v1"


class BCBOpenFinanceIngester(BaseIngester):
    source_name = "bcb_openfinance"
    jurisdiction = "BR"
    update_frequency = "daily"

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

    async def _get_token(self) -> str:
        client = await self._get_client()
        resp = await client.post(
            f"{_BASE_URL}/oauth/token",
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
        token = self._access_token or await self._get_token()
        client = await self._get_client()
        resp = await client.get(
            f"{_BASE_URL}/institution/{entity_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code == 401:
            await self._get_token()
            resp = await client.get(
                f"{_BASE_URL}/institution/{entity_id}",
                headers={"Authorization": f"Bearer {self._access_token}"},
            )
        resp.raise_for_status()
        return resp.json()

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        return {
            "entity_id": raw.get("ispb", raw.get("cnpj", "")),
            "institution_name": raw.get("shortName", raw.get("longName", "")),
            "type": raw.get("type", ""),
            "status": raw.get("status", ""),
            "source": self.source_name,
            "jurisdiction": self.jurisdiction,
            "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for eid in entity_ids:
            raw = await self.fetch(eid, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
