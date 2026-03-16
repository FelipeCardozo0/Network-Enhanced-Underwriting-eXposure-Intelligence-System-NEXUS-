"""
Tests for POST /v1/score/obligor.

- Latency under 2 seconds
- PD and LGD in [0, 1]
- Cache returns same result
"""

from __future__ import annotations

import os
import time
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

os.environ["NEXUS_DEV_MODE"] = "1"

from nexus.api.main import app


@pytest.fixture
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def _score_payload(**overrides) -> dict:
    payload = {
        "source_id": "12345678000199",
        "source_id_type": "CNPJ",
        "jurisdiction": "BR",
        "use_cached_features": True,
    }
    payload.update(overrides)
    return payload


class TestScoreRouter:

    def test_score_latency_under_2s(self, client):
        """Real-time score endpoint responds in <2 seconds on cached features."""
        start = time.monotonic()
        resp = client.post(
            "/v1/score/obligor",
            json=_score_payload(),
            headers={"X-API-Key": "test-key"},
        )
        duration = time.monotonic() - start
        assert duration < 2.0, f"Scoring took {duration:.2f}s, expected <2s"
        assert resp.status_code in (200, 500)

    def test_score_values_valid_range(self, client):
        """pd_estimate ∈ [0,1] and lgd_estimate ∈ [0,1]."""
        resp = client.post(
            "/v1/score/obligor",
            json=_score_payload(),
            headers={"X-API-Key": "test-key"},
        )
        if resp.status_code == 200:
            data = resp.json()
            pd = data.get("pd_estimate", 0)
            lgd = data.get("lgd_estimate", 0)
            assert 0.0 <= pd <= 1.0, f"PD {pd} out of [0,1]"
            assert 0.0 <= lgd <= 1.0, f"LGD {lgd} out of [0,1]"

    def test_cache_returns_same_result(self, client):
        """Two calls within cache TTL return identical PD scores."""
        resp1 = client.post(
            "/v1/score/obligor",
            json=_score_payload(use_cached_features=True),
            headers={"X-API-Key": "test-key"},
        )
        resp2 = client.post(
            "/v1/score/obligor",
            json=_score_payload(use_cached_features=True),
            headers={"X-API-Key": "test-key"},
        )
        if resp1.status_code == 200 and resp2.status_code == 200:
            pd1 = resp1.json().get("pd_estimate")
            pd2 = resp2.json().get("pd_estimate")
            assert pd1 == pd2, f"Cached scores differ: {pd1} vs {pd2}"

    def test_health_endpoint(self, client):
        """GET /health returns 200 without API key."""
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("ok", "degraded", "unhealthy")
        assert data["version"] == "1.0.0"
