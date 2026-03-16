"""Postgres persistence layer for EWS alerts."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional

import sqlalchemy as sa

from nexus.ews.trigger_engine import Alert


class AlertStore:
    """Postgres CRUD for ews_alerts table."""

    def __init__(self, engine: sa.Engine):
        self._engine = engine

    def _deduplication_hash(self, alert: Alert) -> str:
        """SHA-256 hash for 24-hour deduplication."""
        # Same trigger for same entity within same day = duplicate
        day_bucket = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")
        key = f"{alert.nei}:{alert.trigger_type}:{day_bucket}"
        return hashlib.sha256(key.encode()).hexdigest()

    async def is_duplicate(self, alert: Alert) -> bool:
        """Return True if same trigger already fired for this entity today."""
        dedup_hash = self._deduplication_hash(alert)
        with self._engine.connect() as conn:
            row = conn.execute(
                sa.text(
                    "SELECT 1 FROM ews_alerts WHERE deduplication_hash = :hash LIMIT 1"
                ),
                {"hash": dedup_hash},
            ).first()
        return row is not None

    async def save(self, alert: Alert) -> str:
        """Persist alert to ews_alerts table. Returns alert_id."""
        import uuid
        alert_id = str(uuid.uuid4())
        dedup_hash = self._deduplication_hash(alert)
        with self._engine.begin() as conn:
            conn.execute(
                sa.text("""
                    INSERT INTO ews_alerts (
                        alert_id, entity_name, trigger_type, severity,
                        description, signal_value, threshold_value,
                        recommended_action, historical_lead_time_days,
                        triggered_at, deduplication_hash
                    ) VALUES (
                        :alert_id, :entity_name, :trigger_type, :severity,
                        :description, :signal_value, :threshold_value,
                        :recommended_action, :historical_lead_time_days,
                        :triggered_at, :dedup_hash
                    )
                    ON CONFLICT (deduplication_hash) DO NOTHING
                """),
                {
                    "alert_id": alert_id,
                    "entity_name": alert.entity_name,
                    "trigger_type": alert.trigger_type,
                    "severity": alert.severity,
                    "description": alert.description,
                    "signal_value": alert.signal_value,
                    "threshold_value": alert.threshold_value,
                    "recommended_action": alert.recommended_action,
                    "historical_lead_time_days": alert.historical_lead_time_days,
                    "triggered_at": alert.triggered_at,
                    "dedup_hash": dedup_hash,
                },
            )
        return alert_id

    def get_recent(
        self,
        since_hours: int = 24,
        severity: Optional[str] = None,
        unacknowledged_only: bool = False,
        limit: int = 100,
    ) -> list[dict]:
        """Fetch recent alerts with optional filters."""
        cutoff = datetime.now(tz=timezone.utc) - timedelta(hours=since_hours)
        query = "SELECT * FROM ews_alerts WHERE triggered_at >= :cutoff"
        params: dict = {"cutoff": cutoff.isoformat()}
        if severity:
            query += " AND severity = :severity"
            params["severity"] = severity
        if unacknowledged_only:
            query += " AND acknowledged = FALSE"
        query += " ORDER BY triggered_at DESC LIMIT :limit"
        params["limit"] = limit

        with self._engine.connect() as conn:
            rows = conn.execute(sa.text(query), params).fetchall()
            keys = conn.execute(sa.text(query + " LIMIT 0"), params).keys()
            return [dict(zip(keys, row)) for row in rows]
