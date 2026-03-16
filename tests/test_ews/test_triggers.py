"""
Tests for EWS trigger classes.

- Inadimplência spike fires when current > 1.5× avg
- No alert when below threshold
- IMMEDIATE severity near covenant
- Duplicate alert suppression
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from nexus.ews.trigger_engine import Alert
from nexus.ews.triggers.inadimplencia_spike import InadimplenciaSpikeTrigger
from nexus.ews.triggers.excess_spread_compression import ExcessSpreadCompressionTrigger
from nexus.ews.triggers.regulatory_action import RegulatoryActionTrigger
from nexus.ews.triggers.bankruptcy_filing import BankruptcyFilingTrigger
from nexus.ews.triggers.financial_ratio_breach import FinancialRatioBreachTrigger
from nexus.ews.triggers.ownership_change import OwnershipChangeTrigger
from nexus.ews.triggers.sentiment_deterioration import SentimentDeteriorationTrigger


def _make_data(**overrides) -> dict:
    """Build minimal entity data dict for trigger evaluation."""
    data = {
        "nei": "test-nei-001",
        "entity_name": "TEST ENTITY LTDA",
        "fidc_pools": [],
        "financial_features": {},
        "litigation_features": {},
        "graph_features": {},
        "sentiment_features": {},
    }
    data.update(overrides)
    return data


def _pool(**overrides) -> dict:
    pool = {
        "cnpj_fundo": "12345678000199",
        "inadimplencia_90d_current": 0.03,
        "inadimplencia_90d_avg_90d": 0.025,
        "inadimplencia_trigger_covenant": 0.10,
        "excess_spread_annualized": 0.04,
    }
    pool.update(overrides)
    return pool


class TestInadimplenciaTrigger:

    @pytest.mark.asyncio
    async def test_inadimplencia_spike_fires(self):
        """current=0.09, avg_90d=0.04 → alert triggered (0.09 > 0.04 × 1.5 = 0.06)."""
        trigger = InadimplenciaSpikeTrigger()
        data = _make_data(fidc_pools=[_pool(
            inadimplencia_90d_current=0.09,
            inadimplencia_90d_avg_90d=0.04,
        )])
        alert = await trigger.evaluate("test-nei-001", data)
        assert alert is not None, "Expected alert to fire"
        assert alert.trigger_type == "INADIMPLENCIA_SPIKE"
        assert alert.signal_value == 0.09

    @pytest.mark.asyncio
    async def test_inadimplencia_below_threshold_no_alert(self):
        """current=0.05, avg_90d=0.04 → no alert (0.05 < 0.04 × 1.5 = 0.06)."""
        trigger = InadimplenciaSpikeTrigger()
        data = _make_data(fidc_pools=[_pool(
            inadimplencia_90d_current=0.05,
            inadimplencia_90d_avg_90d=0.04,
        )])
        alert = await trigger.evaluate("test-nei-001", data)
        assert alert is None, f"Expected no alert, got: {alert}"

    @pytest.mark.asyncio
    async def test_immediate_severity_near_covenant(self):
        """current=0.098, covenant=0.10 → severity should be IMMEDIATE."""
        trigger = InadimplenciaSpikeTrigger()
        data = _make_data(fidc_pools=[_pool(
            inadimplencia_90d_current=0.098,
            inadimplencia_90d_avg_90d=0.03,
            inadimplencia_trigger_covenant=0.10,
        )])
        alert = await trigger.evaluate("test-nei-001", data)
        assert alert is not None
        assert alert.severity == "IMMEDIATE", (
            f"Expected IMMEDIATE severity at {alert.signal_value:.1%} near covenant {0.10:.1%}, "
            f"got {alert.severity}"
        )

    @pytest.mark.asyncio
    async def test_no_pools_no_alert(self):
        """No pools → no alert."""
        trigger = InadimplenciaSpikeTrigger()
        data = _make_data(fidc_pools=[])
        alert = await trigger.evaluate("test-nei-001", data)
        assert alert is None


class TestExcessSpreadTrigger:

    @pytest.mark.asyncio
    async def test_low_excess_spread_fires(self):
        """Excess spread < 1% should trigger WATCH."""
        trigger = ExcessSpreadCompressionTrigger()
        data = _make_data(fidc_pools=[_pool(excess_spread_annualized=0.005)])
        alert = await trigger.evaluate("test-nei", data)
        assert alert is not None
        assert "WATCH" in alert.severity or "HEIGHTENED" in alert.severity

    @pytest.mark.asyncio
    async def test_adequate_spread_no_alert(self):
        """Excess spread of 3% should not trigger."""
        trigger = ExcessSpreadCompressionTrigger()
        data = _make_data(fidc_pools=[_pool(excess_spread_annualized=0.03)])
        alert = await trigger.evaluate("test-nei", data)
        assert alert is None


class TestRegulatoryActionTrigger:

    @pytest.mark.asyncio
    async def test_regulatory_action_fires(self):
        trigger = RegulatoryActionTrigger()
        data = _make_data(litigation_features={"has_regulatory_action": True})
        alert = await trigger.evaluate("test-nei", data)
        assert alert is not None
        assert alert.severity == "IMMEDIATE"

    @pytest.mark.asyncio
    async def test_no_action_no_alert(self):
        trigger = RegulatoryActionTrigger()
        data = _make_data(litigation_features={"has_regulatory_action": False})
        alert = await trigger.evaluate("test-nei", data)
        assert alert is None


class TestFinancialRatioTrigger:

    @pytest.mark.asyncio
    async def test_dscr_below_1_fires(self):
        trigger = FinancialRatioBreachTrigger()
        data = _make_data(financial_features={"dscr": 0.85, "current_ratio": 1.5})
        alert = await trigger.evaluate("test-nei", data)
        assert alert is not None
        assert "DSCR" in alert.description

    @pytest.mark.asyncio
    async def test_dscr_above_1_no_alert(self):
        trigger = FinancialRatioBreachTrigger()
        data = _make_data(financial_features={"dscr": 1.8, "current_ratio": 2.0})
        alert = await trigger.evaluate("test-nei", data)
        assert alert is None


class TestDuplicateAlertSuppression:

    @pytest.mark.asyncio
    async def test_duplicate_hash_logic(self):
        """
        Two alerts for the same (nei, trigger_type) on the same day
        should produce the same deduplication hash.
        """
        from nexus.ews.alert_store import AlertStore
        from unittest.mock import MagicMock
        import hashlib
        from datetime import datetime, timezone

        store = AlertStore.__new__(AlertStore)  # Don't initialize engine

        alert1 = Alert(
            nei="test-nei",
            entity_name="Test Entity",
            trigger_type="INADIMPLENCIA_SPIKE",
            severity="HEIGHTENED",
            description="Test",
            signal_value=0.09,
            threshold_value=0.06,
            recommended_action="Review",
        )
        alert2 = Alert(
            nei="test-nei",
            entity_name="Test Entity",
            trigger_type="INADIMPLENCIA_SPIKE",
            severity="HEIGHTENED",
            description="Different description",
            signal_value=0.11,  # Different value
            threshold_value=0.06,
            recommended_action="Review",
        )

        hash1 = store._deduplication_hash(alert1)
        hash2 = store._deduplication_hash(alert2)

        # Same (nei, trigger_type, day) → same hash
        assert hash1 == hash2, (
            f"Same-day same-trigger alerts should produce same dedup hash. "
            f"Got {hash1[:8]}... vs {hash2[:8]}..."
        )

    @pytest.mark.asyncio
    async def test_different_triggers_different_hash(self):
        """Different trigger types on same entity → different hash."""
        from nexus.ews.alert_store import AlertStore

        store = AlertStore.__new__(AlertStore)

        base = {"nei": "test-nei", "entity_name": "Test", "severity": "WATCH",
                "description": "Test", "signal_value": 0.1, "threshold_value": 0.05,
                "recommended_action": "Review"}

        alert_lit = Alert(**{**base, "trigger_type": "LITIGATION_NEW_MATERIAL"})
        alert_own = Alert(**{**base, "trigger_type": "OWNERSHIP_CHANGE"})

        hash_lit = store._deduplication_hash(alert_lit)
        hash_own = store._deduplication_hash(alert_own)

        assert hash_lit != hash_own, "Different trigger types should produce different dedup hashes"
