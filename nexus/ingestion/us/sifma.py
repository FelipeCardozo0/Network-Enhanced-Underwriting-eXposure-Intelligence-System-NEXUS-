"""SIFMAIngester — ABS market statistics from SIFMA."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester

_SIFMA_STATS_URL = "https://www.sifma.org/resources/research/us-abs-issuance-and-outstanding/"


class SIFMAIngester(BaseIngester):
    source_name = "sifma"
    jurisdiction = "US"
    update_frequency = "monthly"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        client = await self._get_client()
        resp = await client.get(_SIFMA_STATS_URL, headers={"User-Agent": "nexus-research/0.1"})
        return {"entity_id": entity_id, "status": resp.status_code, "url": _SIFMA_STATS_URL}

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        return {
            "period": raw.get("entity_id", ""), "source_url": raw.get("url", ""), "data": {},
            "source": self.source_name, "jurisdiction": self.jurisdiction, "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for eid in entity_ids:
            raw = await self.fetch(eid, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
