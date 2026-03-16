"""GDELTIngester — Global news event database for sentiment and news signals."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester

_GDELT_DOC_API = "https://api.gdeltproject.org/api/v2/doc/doc"


class GDELTIngester(BaseIngester):
    source_name = "gdelt_news"
    jurisdiction = "US"
    update_frequency = "daily"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        lookback_days = kwargs.get("lookback_days", 30)
        max_records = kwargs.get("max_records", 100)
        end_dt = datetime.now(tz=timezone.utc)
        start_dt = end_dt - timedelta(days=lookback_days)

        client = await self._get_client()
        resp = await client.get(
            _GDELT_DOC_API,
            params={
                "query": f'"{entity_id}" sourcelang:english OR sourcelang:portuguese',
                "mode": "artlist", "maxrecords": max_records,
                "startdatetime": start_dt.strftime("%Y%m%d%H%M%S"),
                "enddatetime": end_dt.strftime("%Y%m%d%H%M%S"),
                "format": "json",
            },
        )
        if resp.status_code == 400:
            return {"entity_id": entity_id, "articles": []}
        resp.raise_for_status()
        return {"entity_id": entity_id, "data": resp.json()}

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        articles = []
        for art in raw.get("data", {}).get("articles", []):
            articles.append({
                "title": art.get("title", ""), "url": art.get("url", ""),
                "seendate": art.get("seendate"), "domain": art.get("domain", ""),
                "language": art.get("language", ""),
                "sourcecountry": art.get("sourcecountry", ""),
                "tone": art.get("tone"),
            })

        tones = [a["tone"] for a in articles if a["tone"] is not None]
        avg_tone = sum(tones) / len(tones) if tones else None

        return {
            "entity_id": raw["entity_id"], "article_count": len(articles),
            "articles": articles, "avg_tone": avg_tone,
            "sentiment": (
                "NEGATIVE" if avg_tone is not None and avg_tone < -2
                else "POSITIVE" if avg_tone is not None and avg_tone > 2
                else "NEUTRAL"
            ),
            "source": self.source_name, "jurisdiction": self.jurisdiction, "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for eid in entity_ids:
            raw = await self.fetch(eid, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
