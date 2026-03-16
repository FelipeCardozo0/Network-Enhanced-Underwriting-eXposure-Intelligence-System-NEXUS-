"""
NEXUS-SENT: Batch and real-time sentiment scoring using fine-tuned FinBERT.

Outputs: POSITIVE, NEGATIVE, NEUTRAL with confidence scores.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import numpy as np

try:
    from transformers import pipeline, BertForSequenceClassification, BertTokenizer
    _HF_AVAILABLE = True
except ImportError:
    _HF_AVAILABLE = False

log = logging.getLogger(__name__)

LABEL_MAP = {0: "NEGATIVE", 1: "NEUTRAL", 2: "POSITIVE"}
SCORE_MAP = {"NEGATIVE": -1.0, "NEUTRAL": 0.0, "POSITIVE": 1.0}


class SentimentInference:
    """
    NEXUS-SENT real-time and batch inference.

    Loads fine-tuned FinBERT from models/artifacts/nexus_sent_v1/.
    Falls back to base ProsusAI/finbert if fine-tuned model is not available.
    """

    def __init__(
        self,
        model_dir: str = "models/artifacts/nexus_sent_v1",
        device: int = -1,   # -1 = CPU, 0 = GPU:0
        batch_size: int = 32,
    ):
        if not _HF_AVAILABLE:
            raise ImportError("transformers is required: pip install transformers")

        self.batch_size = batch_size
        model_path = model_dir if Path(model_dir).exists() else "ProsusAI/finbert"

        if not Path(model_dir).exists():
            log.warning(
                f"Fine-tuned model not found at {model_dir}. "
                "Using base ProsusAI/finbert — run finetune_finbert.py first for best accuracy."
            )

        self._pipeline = pipeline(
            "text-classification",
            model=model_path,
            tokenizer=model_path,
            device=device,
            max_length=256,
            truncation=True,
            top_k=None,   # Return all class scores
        )

    def score_text(self, text: str) -> dict:
        """
        Score a single text. Returns:
        {
            "label": "POSITIVE" | "NEGATIVE" | "NEUTRAL",
            "score": float in [-1, +1],  # SHAP-normalized: positive=good news, negative=bad
            "confidence": float in [0, 1],
            "raw_scores": {"POSITIVE": float, "NEGATIVE": float, "NEUTRAL": float}
        }
        """
        result = self._pipeline(text[:512])   # Truncate very long texts
        if isinstance(result[0], list):
            result = result[0]

        raw_scores = {r["label"]: r["score"] for r in result}
        best = max(result, key=lambda x: x["score"])
        label = best["label"].upper()

        # Normalize: positive sentiment score in [-1, +1]
        # = P(POSITIVE) - P(NEGATIVE)
        score = raw_scores.get("POSITIVE", 0.0) - raw_scores.get("NEGATIVE", 0.0)

        return {
            "label": label,
            "score": float(score),
            "confidence": float(best["score"]),
            "raw_scores": {k.upper(): float(v) for k, v in raw_scores.items()},
        }

    def score_batch(self, texts: list[str]) -> list[dict]:
        """Score a batch of texts. Returns list of dicts (same format as score_text)."""
        results = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i: i + self.batch_size]
            truncated = [t[:512] for t in batch]
            batch_results = self._pipeline(truncated)
            for result in batch_results:
                if isinstance(result, list):
                    raw_scores = {r["label"].upper(): r["score"] for r in result}
                    best = max(result, key=lambda x: x["score"])
                else:
                    raw_scores = {result["label"].upper(): result["score"]}
                    best = result
                label = best["label"].upper()
                score = raw_scores.get("POSITIVE", 0.0) - raw_scores.get("NEGATIVE", 0.0)
                results.append({
                    "label": label, "score": float(score),
                    "confidence": float(best["score"]),
                    "raw_scores": raw_scores,
                })
        return results

    def score_documents(self, documents: list[dict]) -> list[dict]:
        """
        documents: list of {text, source, published_at, entity_mentions, ...}
        Returns documents with sentiment fields added.
        """
        texts = [d.get("text", "") or d.get("title", "") or d.get("headline", "")
                 for d in documents]
        scores = self.score_batch(texts)
        for doc, sent in zip(documents, scores):
            doc.update({
                "sentiment_label": sent["label"],
                "sentiment_score": sent["score"],
                "sentiment_confidence": sent["confidence"],
            })
        return documents
