"""
APScheduler configuration for the NEXUS Early Warning System.

Schedule:
- IMMEDIATE triggers: every 4 hours
- WATCH triggers: daily at 6 AM UTC
- Full portfolio sweep: daily at 7 AM UTC
"""

from __future__ import annotations

import logging
import os

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    _APScheduler_AVAILABLE = True
except ImportError:
    _APScheduler_AVAILABLE = False

log = logging.getLogger(__name__)


def create_ews_scheduler(trigger_engine) -> object:
    """
    Create and configure the APScheduler for EWS.

    trigger_engine: EWSTriggerEngine instance
    Returns: AsyncIOScheduler (or None if APScheduler not installed)
    """
    if not _APScheduler_AVAILABLE:
        log.warning("apscheduler not installed — EWS scheduler will not run")
        return None

    scheduler = AsyncIOScheduler()

    # IMMEDIATE triggers: every 4 hours
    async def run_immediate_sweep():
        log.info("EWS immediate sweep starting")
        neis = await _get_coverage_universe_neis()
        await trigger_engine.evaluate_portfolio(neis)
        log.info(f"EWS immediate sweep complete: {len(neis)} entities evaluated")

    scheduler.add_job(
        run_immediate_sweep,
        trigger=IntervalTrigger(hours=4),
        id="ews_immediate_sweep",
        replace_existing=True,
        max_instances=1,
    )

    # Daily full portfolio sweep: 7 AM UTC
    async def run_daily_sweep():
        log.info("EWS daily sweep starting")
        neis = await _get_coverage_universe_neis()
        alerts = await trigger_engine.evaluate_portfolio(neis)
        total_alerts = sum(len(v) for v in alerts.values())
        log.info(f"EWS daily sweep complete: {len(neis)} entities, {total_alerts} alerts")

    scheduler.add_job(
        run_daily_sweep,
        trigger=CronTrigger(hour=7, minute=0),
        id="ews_daily_sweep",
        replace_existing=True,
        max_instances=1,
    )

    return scheduler


async def _get_coverage_universe_neis() -> list[str]:
    """Fetch all NEIs in the active coverage universe from Postgres."""
    try:
        import sqlalchemy as sa
        db_url = os.environ.get("DATABASE_URL", "postgresql://nexus:changeme@localhost:5432/nexus")
        engine = sa.create_engine(db_url)
        with engine.connect() as conn:
            rows = conn.execute(
                sa.text("SELECT nei::text FROM entity_registry WHERE is_individual = FALSE LIMIT 10000")
            ).fetchall()
        return [str(r[0]) for r in rows]
    except Exception as exc:
        log.warning(f"Could not fetch coverage universe: {exc}")
        return []
