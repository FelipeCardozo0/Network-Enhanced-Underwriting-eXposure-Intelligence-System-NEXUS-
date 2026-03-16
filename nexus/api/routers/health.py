"""Health and readiness check endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter
from nexus.api.schemas.responses import HealthResponse

router = APIRouter()
_start_time = time.time()


@router.get("/health", response_model=HealthResponse, include_in_schema=False)
async def health():
    return HealthResponse(
        status="ok",
        version="1.0.0",
        services={"api": "ok"},
        uptime_seconds=round(time.time() - _start_time, 1),
    )


@router.get("/readiness", include_in_schema=False)
async def readiness():
    """Check all critical dependencies are reachable."""
    checks: dict[str, str] = {}

    try:
        import sqlalchemy as sa
        import os
        db_url = os.environ.get("DATABASE_URL", "postgresql://nexus:changeme@localhost:5432/nexus")
        eng = sa.create_engine(db_url, connect_args={"connect_timeout": 3})
        with eng.connect() as conn:
            conn.execute(sa.text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as exc:
        checks["postgres"] = f"error: {exc}"

    try:
        import redis
        import os
        r = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                                  socket_connect_timeout=3)
        r.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"

    checks["neo4j"] = "unchecked"

    all_ok = all(v == "ok" for v in checks.values() if v != "unchecked")
    status = "ok" if all_ok else "degraded"
    return {"status": status, "checks": checks, "version": "1.0.0"}
