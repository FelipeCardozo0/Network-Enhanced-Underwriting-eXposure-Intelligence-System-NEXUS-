"""
ReclameAquiIngester — Consumer reputation scores via respectful scraping.

No public API. Uses httpx + BeautifulSoup.
Rate limit: 1 request / 2 seconds. Rotates User-Agent strings.
"""

from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

try:
    from bs4 import BeautifulSoup
    _BS4_AVAILABLE = True
except ImportError:
    _BS4_AVAILABLE = False

_SEARCH_URL = "https://iosearch.reclameaqui.com.br/raichu-io-site-search-api/query/companySearch?termo={name}"
_COMPANY_URL = "https://www.reclameaqui.com.br/empresa/{slug}/"

_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/123.0 Safari/537.36",
]


class ReclameAquiIngester(BaseIngester):
    source_name = "reclame_aqui"
    jurisdiction = "BR"
    update_frequency = "weekly"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._last_request_time: float = 0.0
        self._ua_index: int = 0
        self._client: httpx.AsyncClient | None = None

    def _next_user_agent(self) -> str:
        ua = _USER_AGENTS[self._ua_index % len(_USER_AGENTS)]
        self._ua_index += 1
        return ua

    async def _throttle(self):
        elapsed = time.monotonic() - self._last_request_time
        if elapsed < 2.0:
            await asyncio.sleep(2.0 - elapsed)
        self._last_request_time = time.monotonic()

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=30.0, follow_redirects=True,
                headers={"Accept-Language": "pt-BR,pt;q=0.9"},
            )
        return self._client

    async def resolve_slug(self, nome_fantasia: str) -> str | None:
        client = await self._get_client()
        await self._throttle()
        url = _SEARCH_URL.format(name=nome_fantasia.replace(" ", "+"))
        try:
            resp = await client.get(url, headers={"User-Agent": self._next_user_agent()})
            if resp.status_code != 200:
                return None
            data = resp.json()
            companies = data.get("hits", {}).get("hits", [])
            if companies:
                return companies[0].get("_source", {}).get("companyAlias")
        except Exception as exc:
            self.log.warning("slug_resolution_failed", name=nome_fantasia, error=str(exc))
        return None

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        """entity_id: slug (e.g. 'nubank')."""
        if not _BS4_AVAILABLE:
            raise IngestError("beautifulsoup4 is required for ReclameAquiIngester")

        client = await self._get_client()
        await self._throttle()
        url = _COMPANY_URL.format(slug=entity_id)
        resp = await client.get(url, headers={"User-Agent": self._next_user_agent()})
        if resp.status_code == 404:
            return {"_not_found": True, "slug": entity_id}
        resp.raise_for_status()
        return {"slug": entity_id, "html": resp.text}

    def normalize(self, raw: dict) -> dict:
        now = datetime.now(tz=timezone.utc).isoformat()
        if raw.get("_not_found"):
            return {
                "company_slug": raw["slug"], "overall_score": None,
                "response_rate_pct": None, "resolution_rate_pct": None,
                "total_complaints_12m": None, "complaints_last_30d": None,
                "complaints_trend_3m": "UNKNOWN", "would_buy_again_pct": None,
                "ra_rating": "NOT_FOUND", "score_12m_trend": None,
                "source": self.source_name, "jurisdiction": self.jurisdiction,
                "scraped_at": now,
            }

        soup = BeautifulSoup(raw["html"], "html.parser")

        def _extract_number(selector: str) -> float | None:
            el = soup.select_one(selector)
            if not el:
                return None
            match = re.search(r"[\d,\.]+", el.get_text().replace(",", "."))
            return float(match.group()) if match else None

        score = _extract_number('[data-testid="score-value"]') or _extract_number(".score")
        rating_el = soup.select_one('[data-testid="ra-badge"]') or soup.select_one(".ra-badge")
        ra_rating = rating_el.get_text(strip=True) if rating_el else "UNKNOWN"

        return {
            "company_slug": raw["slug"],
            "overall_score": score,
            "response_rate_pct": _extract_number('[data-testid="response-rate"]'),
            "resolution_rate_pct": _extract_number('[data-testid="resolution-rate"]'),
            "total_complaints_12m": None,
            "complaints_last_30d": None,
            "complaints_trend_3m": "STABLE",
            "would_buy_again_pct": _extract_number('[data-testid="again"]'),
            "ra_rating": ra_rating,
            "score_12m_trend": None,
            "source": self.source_name,
            "jurisdiction": self.jurisdiction,
            "scraped_at": now,
        }

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for slug in entity_ids:
            raw = await self.fetch(slug, **kwargs)
            yield self.normalize(raw)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
