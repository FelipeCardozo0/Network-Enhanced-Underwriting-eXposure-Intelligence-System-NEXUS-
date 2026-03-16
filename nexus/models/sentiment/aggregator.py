"""
SentimentAggregator: Aggregates document-level NEXUS-SENT scores into a single
entity-level sentiment feature for the PD model.

Aggregation strategy:
- Recency weight: w(t) = exp(-λ × days_ago), λ = 0.02
- Source credibility weight (see SOURCE_WEIGHTS)
- Entity relevance weight: exact name match = 1.0, sector mention = 0.3
- Final = weighted average of (score × recency_w × source_w × relevance_w)

Output: sentiment_score_90d ∈ [-1, +1]
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional


SOURCE_WEIGHTS: dict[str, float] = {
    "bloomberg":        1.0,
    "reuters":          1.0,
    "valor_economico":  0.9,
    "folha":            0.7,
    "infoMoney":        0.7,
    "twitter_x":        0.4,
    "press_release":    0.3,
    "gdelt":            0.5,
    "google_news":      0.6,
    "sec_edgar":        0.8,
    "synthetic":        0.1,
}

_LAMBDA = 0.02   # Recency decay constant


class SentimentAggregator:
    """
    Aggregates document-level sentiment scores into an entity-level score.
    """

    def aggregate(
        self,
        documents: list[dict],
        entity_nei: str,
        as_of_date: str,
        window_days: int = 90,
    ) -> float:
        """
        Parameters:
            documents: list of {text, source, published_at (ISO str),
                               sentiment_score, entity_mentions (list of str)}
            entity_nei: the NEXUS entity ID we are scoring
            as_of_date: ISO date string — evaluation date for PiT correctness
            window_days: only include documents within this lookback window

        Returns: weighted sentiment score in [-1, +1]
        """
        if not documents:
            return 0.0

        try:
            as_of = datetime.fromisoformat(as_of_date).replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            as_of = datetime.now(tz=timezone.utc)

        weighted_sum = 0.0
        total_weight = 0.0

        for doc in documents:
            # Parse published_at
            published_str = doc.get("published_at") or doc.get("seendate", "")
            try:
                if published_str:
                    published = datetime.fromisoformat(
                        str(published_str).replace("Z", "+00:00")
                    ).replace(tzinfo=timezone.utc)
                else:
                    continue
            except (ValueError, TypeError):
                continue

            # Skip future documents (PiT correctness)
            if published > as_of:
                continue

            days_ago = max(0, (as_of - published).days)
            if days_ago > window_days:
                continue

            # Weights
            recency_w = math.exp(-_LAMBDA * days_ago)
            source = str(doc.get("source", "")).lower().replace(" ", "_")
            source_w = SOURCE_WEIGHTS.get(source, 0.5)
            relevance_w = self._entity_relevance(doc, entity_nei)

            score = doc.get("sentiment_score", 0.0)
            w = recency_w * source_w * relevance_w

            weighted_sum += score * w
            total_weight += w

        if total_weight < 1e-10:
            return 0.0

        return max(-1.0, min(1.0, weighted_sum / total_weight))

    def _entity_relevance(self, doc: dict, entity_nei: str) -> float:
        """
        Compute relevance weight: exact entity mention = 1.0, sector mention = 0.3.
        Falls back to 0.5 if no mention data available.
        """
        mentions = doc.get("entity_mentions", [])
        if not mentions:
            return 0.5   # Unknown relevance — use neutral weight

        for mention in mentions:
            if str(mention).lower() == entity_nei.lower():
                return 1.0
            if "sector" in str(mention).lower():
                return 0.3

        return 0.5

    def compute_trend(
        self,
        documents: list[dict],
        entity_nei: str,
        as_of_date: str,
        periods: int = 4,
        period_days: int = 30,
    ) -> float:
        """
        Compute monthly sentiment trend: slope of linear regression over
        the last `periods` monthly periods.

        Returns: slope (positive = improving, negative = deteriorating)
        """
        import numpy as np

        scores = []
        for i in range(periods):
            period_end = as_of_date
            window_end = f"{as_of_date}T00:00:00+00:00"

            # Compute score for each 30-day window
            window_score = self.aggregate(
                documents, entity_nei, as_of_date, window_days=period_days * (i + 1)
            )
            scores.append(window_score)

        if len(scores) < 2:
            return 0.0

        x = np.arange(len(scores))
        slope = float(np.polyfit(x, scores, 1)[0])
        return slope
