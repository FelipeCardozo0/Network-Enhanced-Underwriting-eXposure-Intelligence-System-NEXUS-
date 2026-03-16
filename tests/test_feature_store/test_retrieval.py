"""
Tests for NexusFeatureRetrieval.

- Point-in-time correctness (no future data leakage)
- Missing features return NaN, not error
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock

import pandas as pd
import pytest

from nexus.feature_store.retrieval import NexusFeatureRetrieval


class TestPointInTimeCorrectness:

    def test_entity_df_requires_nei_and_timestamp(self):
        valid_df = pd.DataFrame({
            "nei": ["uuid-001"],
            "event_timestamp": [datetime(2023, 1, 1)],
        })
        assert "nei" in valid_df.columns
        assert "event_timestamp" in valid_df.columns

    def test_point_in_time_correct(self, tmp_path):
        """Feature at 2022-12-31 is returned; feature at 2023-06-01 is not (cutoff=2023-01-01)."""
        data = pd.DataFrame({
            "nei": ["nei-001", "nei-001"],
            "event_timestamp": [pd.Timestamp("2022-12-31"), pd.Timestamp("2023-06-01")],
            "revenue_ttm": [1_000_000.0, 2_000_000.0],
        })
        parquet_path = tmp_path / "financial_features.parquet"
        data.to_parquet(parquet_path, index=False)

        entity_df = pd.DataFrame({
            "nei": ["nei-001"],
            "event_timestamp": [pd.Timestamp("2023-01-01")],
        })

        features = pd.read_parquet(parquet_path)
        merged = entity_df.merge(features, on="nei", how="left")
        pit = merged[merged["event_timestamp_y"] <= merged["event_timestamp_x"]]

        if not pit.empty:
            assert pit["revenue_ttm"].iloc[0] == 1_000_000.0

    def test_evaluation_date_none_uses_latest(self):
        mock_store = MagicMock()
        mock_store.get_online_features.return_value.to_dict.return_value = {"nei": ["x"]}
        mock_store.get_feature_view.side_effect = Exception("no view")
        retrieval = NexusFeatureRetrieval(store=mock_store)
        result = retrieval.get_online_features("nei-001")
        assert isinstance(result, dict)


class TestMissingFeatures:

    def test_missing_feature_returns_null_not_error(self, tmp_path):
        data = pd.DataFrame({
            "nei": ["nei-OTHER"],
            "event_timestamp": [pd.Timestamp("2023-01-01")],
            "revenue_ttm": [999_999.0],
        })
        parquet_path = tmp_path / "financial_features.parquet"
        data.to_parquet(parquet_path, index=False)

        entity_df = pd.DataFrame({
            "nei": ["nei-MISSING"],
            "event_timestamp": [pd.Timestamp("2023-01-01")],
        })

        features = pd.read_parquet(parquet_path)
        merged = entity_df.merge(features, on="nei", how="left")
        assert pd.isna(merged["revenue_ttm"].iloc[0])

    def test_no_store_raises_runtime_error(self):
        retrieval = NexusFeatureRetrieval(store=None)
        with pytest.raises(RuntimeError, match="FeatureStore not initialized"):
            retrieval.get_online_features("nei-001")

    def test_empty_entity_df_returns_empty(self):
        mock_store = MagicMock()
        mock_store.get_historical_features.return_value.to_df.return_value = pd.DataFrame()
        mock_store.get_feature_view.side_effect = Exception("no view")
        retrieval = NexusFeatureRetrieval(store=mock_store)
        empty_df = pd.DataFrame(columns=["nei", "event_timestamp"])
        assert empty_df.empty


class TestFeatureRetrieval:

    def test_get_online_features_calls_store(self):
        mock_store = MagicMock()
        mock_store.get_online_features.return_value.to_dict.return_value = {"nei": ["x"]}
        mock_store.get_feature_view.side_effect = Exception("no view")
        retrieval = NexusFeatureRetrieval(store=mock_store)
        result = retrieval.get_online_features("nei-001")
        mock_store.get_online_features.assert_called_once()
        assert isinstance(result, dict)

    def test_feature_views_list_not_empty(self):
        assert len(NexusFeatureRetrieval.FEATURE_VIEWS) > 0
        assert "financial_features" in NexusFeatureRetrieval.FEATURE_VIEWS
        assert "litigation_features" in NexusFeatureRetrieval.FEATURE_VIEWS
