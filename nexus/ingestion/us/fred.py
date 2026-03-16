"""FREDIngester — St. Louis Fed FRED macro time-series data."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

_BASE_URL = (
    "https://api.stlouisfed.org/fred/series/observations"
    "?series_id={id}&api_key={key}&file_type=json"
    "&observation_start={start}&observation_end={end}"
)

FRED_SERIES: dict[str, str] = {
    "sofr_daily":            "SOFR",
    "fed_funds_rate":        "DFF",
    "us_unemployment":       "UNRATE",
    "cpi_all_urban":         "CPIAUCSL",
    "pce_deflator":          "PCEPI",
    "real_gdp_growth":       "A191RL1Q225SBEA",
    "ism_manufacturing":     "MANEMP",
    "consumer_credit_total": "TOTALSL",
    "auto_loan_rate_new":    "TERMCBCCALLNS",
    "credit_card_rate":      "TERMCBCCALLNS",
    "30y_mortgage_rate":     "MORTGAGE30US",
    "hy_spread_ice_bofa":    "BAMLH0A0HYM2",
    "ig_spread_ice_bofa":    "BAMLC0A0CM",
    "vix_index":             "VIXCLS",
    "sp500_index":           "SP500",
}


class FREDIngester(BaseIngester):
    source_name = "fred_macro"
    jurisdiction = "US"
    update_frequency = "daily"

    def __init__(self, api_key: str,
                 kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._api_key = api_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        series_id = FRED_SERIES.get(entity_id)
        if series_id is None:
            raise IngestError(f"Unknown FRED series: {entity_id}")

        lookback_years = kwargs.get("lookback_years", 5)
        delta_days = kwargs.get("delta_days")
        end_date = datetime.now(tz=timezone.utc)
        start_date = (
            end_date - timedelta(days=delta_days)
            if delta_days
            else end_date - timedelta(days=lookback_years * 365)
        )

        url = _BASE_URL.format(
            id=series_id, key=self._api_key,
            start=start_date.strftime("%Y-%m-%d"),
            end=end_date.strftime("%Y-%m-%d"),
        )
        client = await self._get_client()
        resp = await client.get(url)
        if resp.status_code == 400:
            return {"series_name": entity_id, "series_id": series_id, "observations": []}
        resp.raise_for_status()
        data = resp.json()
        return {"series_name": entity_id, "series_id": series_id,
                "observations": data.get("observations", [])}

    def normalize(self, raw: dict) -> list[dict]:
        now = datetime.now(tz=timezone.utc).isoformat()
        records = []
        for obs in raw.get("observations", []):
            value_str = obs.get("value", ".")
            try:
                value = float(value_str) if value_str != "." else None
            except (ValueError, TypeError):
                value = None
            records.append({
                "series_name": raw["series_name"], "series_id": raw["series_id"],
                "date": obs.get("date"), "value": value,
                "source": self.source_name, "jurisdiction": self.jurisdiction,
                "ingested_at": now,
            })
        return records

    async def fetch_all_series(self, lookback_years: int = 5) -> dict[str, list[dict]]:
        async def _fetch(name: str) -> tuple[str, list[dict]]:
            raw = await self.fetch(name, lookback_years=lookback_years)
            return name, self.normalize(raw)

        tasks = [asyncio.create_task(_fetch(name)) for name in FRED_SERIES]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        output = {}
        for res in results:
            if isinstance(res, Exception):
                self.log.error("fred_series_error", error=str(res))
            else:
                name, records = res
                output[name] = records
        return output

    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        for name in entity_ids:
            raw = await self.fetch(name, **kwargs)
            for record in self.normalize(raw):
                yield record

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
