"""BCBMacroIngester — Banco Central do Brasil SGS macro time-series."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator

import httpx

from nexus.ingestion.base import BaseIngester, IngestError

_BASE_URL = (
    "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
    "?formato=json&dataInicial={start}&dataFinal={end}"
)

BCB_SERIES: dict[str, int] = {
    "selic_daily":               11,
    "cdi_daily":                 12,
    "ipca_monthly":              433,
    "igpm_monthly":              189,
    "usd_brl_ptax":              1,
    "eur_brl_ptax":              21619,
    "credit_default_rate_pf":    21082,
    "credit_default_rate_pj":    21083,
    "credit_default_rate_total": 21084,
    "broad_credit_pf":           20539,
    "broad_credit_pj":           20541,
    "unemployment_pnad":         24369,
    "industrial_production":     21859,
}


class BCBMacroIngester(BaseIngester):
    source_name = "bcb_macro"
    jurisdiction = "BR"
    update_frequency = "daily"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        super().__init__(kafka_producer, delta_writer, schema_validator)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def fetch(self, entity_id: str, **kwargs) -> dict:
        """entity_id is the series name key (e.g. 'selic_daily')."""
        lookback_days = kwargs.get("lookback_days", 252)
        series_code = BCB_SERIES.get(entity_id)
        if series_code is None:
            raise IngestError(f"Unknown BCB series: {entity_id}")

        end_date = datetime.now(tz=timezone.utc)
        start_date = end_date - timedelta(days=lookback_days)
        url = _BASE_URL.format(
            code=series_code,
            start=start_date.strftime("%d/%m/%Y"),
            end=end_date.strftime("%d/%m/%Y"),
        )

        client = await self._get_client()
        try:
            response = await client.get(url)
            response.raise_for_status()
            return {"series_name": entity_id, "series_code": series_code, "data": response.json()}
        except httpx.RequestError as exc:
            raise IngestError(f"BCB fetch failed for {entity_id}: {exc}") from exc

    def normalize(self, raw: dict) -> list[dict]:
        now = datetime.now(tz=timezone.utc).isoformat()
        records = []
        for obs in raw.get("data", []):
            try:
                value = float(str(obs["valor"]).replace(",", ".")) if obs.get("valor") else None
            except (ValueError, AttributeError):
                value = None
            records.append({
                "series_name": raw["series_name"],
                "series_code": raw["series_code"],
                "date": obs.get("data"),
                "value": value,
                "source": self.source_name,
                "jurisdiction": self.jurisdiction,
                "ingested_at": now,
            })
        return records

    async def fetch_all_series(self, lookback_days: int = 252) -> dict[str, list[dict]]:
        async def _fetch_series(name: str) -> tuple[str, list[dict]]:
            raw = await self.fetch(name, lookback_days=lookback_days)
            return name, self.normalize(raw)

        tasks = [asyncio.create_task(_fetch_series(name)) for name in BCB_SERIES]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        output = {}
        for res in results:
            if isinstance(res, Exception):
                self.log.error("series_fetch_error", error=str(res))
            else:
                name, records = res
                output[name] = records
        return output

    async def fetch_bulk(
        self, entity_ids: list[str], **kwargs
    ) -> AsyncGenerator[dict, None]:
        for name in entity_ids:
            raw = await self.fetch(name, **kwargs)
            for record in self.normalize(raw):
                yield record

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
