"""
NEXUS Credit Intelligence API — FastAPI application entrypoint.
"""

from __future__ import annotations

import time

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from nexus.api.middleware import (
    APIKeyAuthMiddleware,
    RateLimitMiddleware,
    RequestLoggingMiddleware,
    TimingMiddleware,
)
from nexus.api.routers import assess, deal, graph, health, memo, monitor, pool, score

_start_time = time.time()


def create_app() -> FastAPI:
    app = FastAPI(
        title="NEXUS Credit Intelligence API",
        version="1.0.0",
        description=(
            "Institutional-grade AI-powered credit underwriting for "
            "FIDC (Brazil) and ABS (US)"
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_tags=[
            {"name": "Underwriting",  "description": "Credit assessment and scoring"},
            {"name": "Surveillance",  "description": "Pool and deal monitoring"},
            {"name": "Graph",         "description": "Connected-party risk graph traversal"},
            {"name": "Monitoring",    "description": "Early Warning System alerts"},
            {"name": "Memoranda",     "description": "Credit memorandum retrieval"},
            {"name": "Health",        "description": "System health and readiness"},
        ],
    )

    # ── Middleware (outermost applied last) ───────────────────────────────────
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["https://app.nexus.io", "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["*"],
    )
    app.add_middleware(TimingMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(APIKeyAuthMiddleware)

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(health.router, tags=["Health"])
    app.include_router(assess.router, prefix="/v1", tags=["Underwriting"])
    app.include_router(score.router,  prefix="/v1", tags=["Underwriting"])
    app.include_router(pool.router,   prefix="/v1", tags=["Surveillance"])
    app.include_router(deal.router,   prefix="/v1", tags=["Surveillance"])
    app.include_router(graph.router,  prefix="/v1", tags=["Graph"])
    app.include_router(monitor.router,prefix="/v1", tags=["Monitoring"])
    app.include_router(memo.router,   prefix="/v1", tags=["Memoranda"])

    @app.on_event("startup")
    async def startup():
        log = structlog.get_logger()
        log.info("nexus_api_starting", version="1.0.0")

    @app.on_event("shutdown")
    async def shutdown():
        structlog.get_logger().info("nexus_api_shutting_down")

    return app


app = create_app()
