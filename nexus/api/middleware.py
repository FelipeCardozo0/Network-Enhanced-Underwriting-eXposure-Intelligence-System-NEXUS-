"""
NEXUS API Middleware stack:
- APIKeyAuthMiddleware: SHA-256 key validation
- RateLimitMiddleware: Redis sliding window rate limiting
- RequestLoggingMiddleware: Structured JSON request logs
- TimingMiddleware: X-Response-Time-Ms header
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from typing import Callable

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

log = structlog.get_logger()

# Paths exempt from API key authentication
_EXEMPT_PATHS = {"/health", "/readiness", "/docs", "/redoc", "/openapi.json"}

RATE_TIERS = {
    "standard":     {"requests_per_minute": 60,   "burst": 10},
    "professional": {"requests_per_minute": 300,  "burst": 50},
    "enterprise":   {"requests_per_minute": 3000, "burst": 200},
}


class TimingMiddleware(BaseHTTPMiddleware):
    """Adds X-Response-Time-Ms header to every response."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.monotonic()
        response = await call_next(request)
        duration_ms = round((time.monotonic() - start) * 1000, 1)
        response.headers["X-Response-Time-Ms"] = str(duration_ms)
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Structured JSON log per request.
    Never logs request bodies (may contain sensitive financial data).
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.monotonic()

        response = await call_next(request)

        duration_ms = round((time.monotonic() - start) * 1000, 1)
        client_id = getattr(request.state, "client_id", "anonymous")

        log.info(
            "request",
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
            method=request.method,
            path=request.url.path,
            client_id=client_id,
            duration_ms=duration_ms,
            status_code=response.status_code,
            request_id=request_id,
        )
        response.headers["X-Request-ID"] = request_id
        return response


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """
    Validates X-API-Key header against SHA-256 hashes in Postgres api_keys table.
    Never stores or logs raw API keys.
    """

    def __init__(self, app, db_url: str | None = None):
        super().__init__(app)
        self._db_url = db_url or os.environ.get(
            "DATABASE_URL", "postgresql://nexus:changeme@localhost:5432/nexus"
        )
        # In-memory cache for validated keys: {key_hash → {client_id, rate_tier}}
        self._key_cache: dict[str, dict] = {}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path

        # Exempt paths
        if any(path.startswith(p) for p in _EXEMPT_PATHS):
            return await call_next(request)

        api_key = request.headers.get("X-API-Key", "")
        if not api_key:
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid or missing API key"},
            )

        key_hash = hashlib.sha256(api_key.encode()).hexdigest()

        # Check in-memory cache first
        if key_hash in self._key_cache:
            key_data = self._key_cache[key_hash]
        else:
            key_data = await self._validate_key(key_hash)
            if key_data:
                self._key_cache[key_hash] = key_data

        if not key_data:
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid or missing API key"},
            )

        request.state.client_id = key_data["client_id"]
        request.state.rate_tier = key_data.get("rate_limit_tier", "standard")
        return await call_next(request)

    async def _validate_key(self, key_hash: str) -> dict | None:
        """Look up key hash in Postgres. Returns key data or None."""
        try:
            import sqlalchemy as sa
            engine = sa.create_engine(self._db_url)
            with engine.connect() as conn:
                row = conn.execute(
                    sa.text(
                        "SELECT client_id, rate_limit_tier FROM api_keys "
                        "WHERE key_hash = :hash AND is_active = TRUE"
                    ),
                    {"hash": key_hash},
                ).first()
                if row:
                    # Update last_used_at asynchronously
                    conn.execute(
                        sa.text("UPDATE api_keys SET last_used_at = NOW() WHERE key_hash = :hash"),
                        {"hash": key_hash},
                    )
                    conn.commit()
                    return {"client_id": row[0], "rate_limit_tier": row[1]}
        except Exception as exc:
            log.warning("api_key_validation_error", error=str(exc))
            # In dev mode without DB, accept a test key
            if os.environ.get("NEXUS_DEV_MODE") == "1" and key_hash:
                return {"client_id": "dev_client", "rate_limit_tier": "enterprise"}
        return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding window rate limiting using Redis.
    Key: ratelimit:{client_id}:{minute_bucket}
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        if any(path.startswith(p) for p in _EXEMPT_PATHS):
            return await call_next(request)

        client_id = getattr(request.state, "client_id", "anonymous")
        rate_tier = getattr(request.state, "rate_tier", "standard")
        tier_config = RATE_TIERS.get(rate_tier, RATE_TIERS["standard"])
        rpm_limit = tier_config["requests_per_minute"]

        try:
            redis = await self._get_redis()
            if redis is not None:
                bucket = int(time.time()) // 60
                key = f"ratelimit:{client_id}:{bucket}"
                count = await redis.incr(key)
                if count == 1:
                    await redis.expire(key, 120)  # TTL: 2 minutes

                if count > rpm_limit:
                    return JSONResponse(
                        status_code=429,
                        content={"error": "Rate limit exceeded"},
                        headers={"Retry-After": "60"},
                    )
        except Exception:
            pass  # Fail open if Redis is unavailable

        return await call_next(request)

    async def _get_redis(self):
        try:
            import redis.asyncio as aioredis
            redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
            return await aioredis.from_url(redis_url, decode_responses=True).__aenter__()
        except Exception:
            return None
