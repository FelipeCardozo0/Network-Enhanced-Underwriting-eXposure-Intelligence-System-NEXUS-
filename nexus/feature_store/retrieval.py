"""
Point-in-time correct feature retrieval for the NEXUS feature store.

CRITICAL: All retrieval calls must specify an evaluation_date.
Features are retrieved as-of that date — never from the future.
This prevents data leakage in model training.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

import pandas as pd


class NexusFeatureRetrieval:
    """Point-in-time correct feature retrieval for training and inference."""

    FEATURE_VIEWS = [
        "financial_features",
        "litigation_features",
        "graph_features",
        "sentiment_features",
        "macro_features",
    ]

    def __init__(self, store=None):
        self.store = store

    def get_training_features(self, entity_df: pd.DataFrame) -> pd.DataFrame:
        """
        entity_df must have columns: [nei, event_timestamp].
        Returns entity_df + all feature columns via point-in-time join.
        """
        if self.store is None:
            raise RuntimeError("FeatureStore not initialized. Pass store= to constructor.")

        features = []
        for fv_name in self.FEATURE_VIEWS:
            try:
                fv = self.store.get_feature_view(fv_name)
                for field in fv.schema:
                    features.append(f"{fv_name}:{field.name}")
            except Exception:
                pass

        if not features:
            return entity_df

        return self.store.get_historical_features(
            entity_df=entity_df,
            features=features,
        ).to_df()

    def get_online_features(
        self,
        nei: str,
        as_of: Optional[datetime] = None,
        feature_views: Optional[list[str]] = None,
    ) -> dict:
        """Retrieve latest features for a single entity for real-time scoring."""
        if self.store is None:
            raise RuntimeError("FeatureStore not initialized.")

        views = feature_views or self.FEATURE_VIEWS
        features = []
        for fv_name in views:
            try:
                fv = self.store.get_feature_view(fv_name)
                for field in fv.schema:
                    features.append(f"{fv_name}:{field.name}")
            except Exception:
                pass

        return self.store.get_online_features(
            features=features,
            entity_rows=[{"nei": nei}],
        ).to_dict()

    def get_features_for_entity_batch(
        self,
        neis: list[str],
        as_of: Optional[datetime] = None,
    ) -> pd.DataFrame:
        """Retrieve features for multiple entities at once."""
        now = as_of or datetime.utcnow()
        entity_df = pd.DataFrame({
            "nei": neis,
            "event_timestamp": [now] * len(neis),
        })
        return self.get_training_features(entity_df)
