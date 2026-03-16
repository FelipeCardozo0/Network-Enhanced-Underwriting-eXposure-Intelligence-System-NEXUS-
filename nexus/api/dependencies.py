"""Dependency injection providers for FastAPI endpoints."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import AsyncGenerator

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

try:
    import redis.asyncio as aioredis
    _REDIS_AVAILABLE = True
except ImportError:
    _REDIS_AVAILABLE = False


# ── Database ─────────────────────────────────────────────────────────────────

_engine = None
_session_factory = None


def _get_engine():
    global _engine
    if _engine is None:
        db_url = os.environ.get(
            "DATABASE_URL",
            "postgresql+asyncpg://nexus:changeme@localhost:5432/nexus",
        )
        _engine = create_async_engine(db_url, pool_size=10, max_overflow=20)
    return _engine


def _get_session_factory():
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=_get_engine(), class_=AsyncSession, expire_on_commit=False
        )
    return _session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with _get_session_factory()() as session:
        yield session


# ── Redis ─────────────────────────────────────────────────────────────────────

_redis_pool = None


async def get_redis():
    global _redis_pool
    if not _REDIS_AVAILABLE:
        return None
    if _redis_pool is None:
        redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
        _redis_pool = aioredis.from_url(redis_url, decode_responses=True)
    return _redis_pool


# ── Model container ───────────────────────────────────────────────────────────

class ModelContainer:
    """Lazy-loading container for all NEXUS ML models."""

    def __init__(self):
        self._pd_br = None
        self._pd_us = None
        self._lgd_br = None
        self._lgd_us = None
        self.pd_br_version = "1.0.0"

    def get_pd_model(self, jurisdiction: str):
        if jurisdiction == "BR":
            if self._pd_br is None:
                try:
                    from nexus.models.pd.train_br import PDModelBR
                    self._pd_br = PDModelBR.__new__(PDModelBR)
                    self._pd_br.model = None
                    self._pd_br.calibrator = None
                    self._pd_br.feature_names = []
                    self._pd_br.cv_metrics = {}
                    self._pd_br.best_params = {}
                except Exception:
                    pass
            return self._pd_br
        return self._pd_us

    def get_lgd_model(self, jurisdiction: str):
        if jurisdiction == "BR":
            if self._lgd_br is None:
                try:
                    from nexus.models.lgd.train_br import LGDModelBR
                    self._lgd_br = LGDModelBR()
                except Exception:
                    pass
            return self._lgd_br
        return self._lgd_us


_model_container: ModelContainer | None = None


def get_models() -> ModelContainer:
    global _model_container
    if _model_container is None:
        _model_container = ModelContainer()
    return _model_container


# ── Feature store ─────────────────────────────────────────────────────────────

_feature_store = None


def get_feature_store():
    global _feature_store
    if _feature_store is None:
        try:
            from nexus.feature_store.retrieval import NexusFeatureRetrieval
            _feature_store = NexusFeatureRetrieval(store=None)
        except Exception:
            pass
    return _feature_store


# ── Graph client ──────────────────────────────────────────────────────────────

_graph_client = None


async def get_graph_client():
    global _graph_client
    if _graph_client is None:
        try:
            from nexus.knowledge_graph.graph_client import NEXUSGraphClient
            _graph_client = NEXUSGraphClient(
                uri=os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
                user=os.environ.get("NEO4J_USER", "neo4j"),
                password=os.environ.get("NEO4J_PASSWORD", "changeme"),
            )
        except Exception:
            pass
    return _graph_client
