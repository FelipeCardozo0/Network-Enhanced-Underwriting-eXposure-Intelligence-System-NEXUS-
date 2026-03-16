"""Redis cache client for NEXUS real-time scoring."""

from __future__ import annotations

import json
import os
from typing import Any, Optional

try:
    import redis.asyncio as aioredis
    _REDIS_AVAILABLE = True
except ImportError:
    _REDIS_AVAILABLE = False

_DEFAULT_TTL_SECONDS = 14400   # 4 hours

_pool = None


async def get_pool():
    global _pool
    if not _REDIS_AVAILABLE:
        return None
    if _pool is None:
        redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        _pool = aioredis.ConnectionPool.from_url(redis_url, decode_responses=True)
    return _pool


async def get_client():
    pool = await get_pool()
    if pool is None:
        return None
    return aioredis.Redis(connection_pool=pool)


async def get_cached(key: str) -> Optional[dict]:
    """Retrieve a cached value by key. Returns None on cache miss or Redis unavailable."""
    try:
        client = await get_client()
        if client is None:
            return None
        value = await client.get(key)
        if value is None:
            return None
        return json.loads(value)
    except Exception:
        return None


async def set_cached(key: str, value: Any, ttl: int = _DEFAULT_TTL_SECONDS) -> bool:
    """Store a value in Redis cache. Returns True on success."""
    try:
        client = await get_client()
        if client is None:
            return False
        await client.set(key, json.dumps(value, default=str), ex=ttl)
        return True
    except Exception:
        return False


async def invalidate(key: str) -> bool:
    """Delete a cached key."""
    try:
        client = await get_client()
        if client is None:
            return False
        await client.delete(key)
        return True
    except Exception:
        return False


def score_cache_key(nei: str, model_version: str, date: str) -> str:
    return f"nexus:score:{nei}:{model_version}:{date}"


def features_cache_key(nei: str, date: str) -> str:
    return f"nexus:features:{nei}:{date}"
