"""
NEXUS Early Warning System — Trigger Engine.

Evaluates all 15 EWS triggers for every entity in the coverage universe.
Runs on APScheduler: every 4 hours for IMMEDIATE triggers, daily for WATCH.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Protocol, runtime_checkable


@dataclass
class Alert:
    nei: str
    entity_name: str
    trigger_type: str
    severity: str       # "WATCH" | "HEIGHTENED" | "IMMEDIATE"
    description: str
    signal_value: float
    threshold_value: float
    recommended_action: str
    historical_lead_time_days: Optional[int] = None
    triggered_at: str = field(
        default_factory=lambda: datetime.now(tz=timezone.utc).isoformat()
    )


@runtime_checkable
class Trigger(Protocol):
    trigger_type: str
    severity: str
    async def evaluate(self, nei: str, data: dict) -> Optional[Alert]: ...


class EWSTriggerEngine:
    """
    Evaluates all 15 EWS triggers for every entity in the coverage universe.
    """

    def __init__(
        self,
        triggers: list,
        alert_store=None,
        alert_router=None,
    ):
        self.triggers = triggers
        self.store = alert_store
        self.router = alert_router

    async def _fetch_entity_data(self, nei: str) -> dict:
        """Fetch all data needed for trigger evaluation for a given NEI."""
        # In production: query feature store, Postgres, Neo4j
        # Stub implementation returns empty data structure
        return {
            "nei": nei,
            "entity_name": f"Entity {nei[:8]}",
            "fidc_pools": [],
            "financial_features": {},
            "litigation_features": {},
            "graph_features": {},
            "sentiment_features": {},
        }

    async def evaluate_entity(self, nei: str) -> list[Alert]:
        """Run all 15 triggers for a single entity concurrently."""
        data = await self._fetch_entity_data(nei)
        tasks = [t.evaluate(nei, data) for t in self.triggers]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        alerts = [r for r in results if isinstance(r, Alert)]
        return alerts

    async def evaluate_portfolio(self, neis: list[str]) -> dict[str, list[Alert]]:
        """Evaluate all entities. Max 50 concurrent entity evaluations."""
        sem = asyncio.Semaphore(50)

        async def bounded_eval(nei: str):
            async with sem:
                return nei, await self.evaluate_entity(nei)

        results = await asyncio.gather(
            *[bounded_eval(nei) for nei in neis], return_exceptions=True
        )
        portfolio_alerts: dict[str, list[Alert]] = {}

        for result in results:
            if isinstance(result, Exception):
                continue
            nei, alerts = result
            if alerts:
                portfolio_alerts[nei] = alerts
                for alert in alerts:
                    if self.store and not await self._is_duplicate(alert):
                        await self._save_alert(alert)
                        if self.router:
                            await self.router.route(alert)

        return portfolio_alerts

    async def _is_duplicate(self, alert: Alert) -> bool:
        if self.store:
            try:
                return await self.store.is_duplicate(alert)
            except Exception:
                pass
        return False

    async def _save_alert(self, alert: Alert) -> None:
        if self.store:
            try:
                await self.store.save(alert)
            except Exception:
                pass
