"""GooglePlacesIngester — Business operational status and reputation via Google Places API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester

_FIND_URL = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json"
_DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"


class GooglePlacesIngester(BaseIngester):
    source_name = "google_places"
    jurisdiction = "US"
    update_frequency = "weekly"

    def __init__(self, api_key: str,
                 kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._api_key = api_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def _find_place_id(self, company_name: str) -> str | None:
        client = await self._get_client()
        resp = await client.get(
            _FIND_URL,
            params={
                "input": company_name, "inputtype": "textquery",
                "fields": "place_id,name,business_status", "key": self._api_key,
            },
        )
        resp.raise_for_status()
        candidates = resp.json().get("candidates", [])
        return candidates[0].get("place_id") if candidates else None

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        client = await self._get_client()
        place_id = entity_id if entity_id.startswith("ChI") else await self._find_place_id(entity_id)
        if not place_id:
            return {"_not_found": True, "entity_id": entity_id}

        resp = await client.get(
            _DETAILS_URL,
            params={
                "place_id": place_id,
                "fields": "name,rating,user_ratings_total,business_status,formatted_address",
                "key": self._api_key,
            },
        )
        resp.raise_for_status()
        result = resp.json().get("result", {})
        result["place_id"] = place_id
        return result

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        if raw.get("_not_found"):
            return {
                "entity_id": raw["entity_id"], "place_id": None, "name": None,
                "rating": None, "review_count": None, "business_status": "NOT_FOUND",
                "is_operational": False, "source": self.source_name,
                "jurisdiction": self.jurisdiction, "ingested_at": now,
            }
        status = raw.get("business_status", "UNKNOWN")
        return {
            "entity_id": raw.get("place_id", ""), "place_id": raw.get("place_id"),
            "name": raw.get("name"), "rating": raw.get("rating"),
            "review_count": raw.get("user_ratings_total"),
            "business_status": status, "is_operational": status == "OPERATIONAL",
            "address": raw.get("formatted_address"),
            "source": self.source_name, "jurisdiction": self.jurisdiction, "ingested_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for eid in entity_ids:
            raw = await self.fetch(eid, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
