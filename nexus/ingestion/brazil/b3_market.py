"""B3MarketIngester — B3 DI curve and FIDC secondary market data."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester

_B3_DI_URL = "https://www2.bmf.com.br/pages/portal/bmfbovespa/boletim1/TxRef1.asp"


class B3MarketIngester(BaseIngester):
    source_name = "b3_market"
    jurisdiction = "BR"
    update_frequency = "daily"

    def __init__(self, datafeed_key: str = "",
                 kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._datafeed_key = datafeed_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        client = await self._get_client()
        resp = await client.get(_B3_DI_URL)
        resp.raise_for_status()
        return {"entity_id": entity_id, "raw_text": resp.text}

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        return {
            "entity_id": raw.get("entity_id", ""),
            "curve_type": "DI",
            "data": raw.get("raw_text", "")[:500],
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
