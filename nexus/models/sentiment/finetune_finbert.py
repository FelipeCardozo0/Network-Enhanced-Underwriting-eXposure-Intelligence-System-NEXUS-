"""
Fine-tune FinBERT for credit-specific sentiment classification.

Base models:
- English: ProsusAI/finbert
- Portuguese: neuralmind/bert-large-portuguese-cased

Task: 3-class classification — POSITIVE (2), NEGATIVE (0), NEUTRAL (1)

Training corpus targets:
- Minimum 15,000 labeled examples (5,000 per class)
- Sources: Reuters/Bloomberg financial news, Valor Econômico, InfoMoney,
           SEC 8-K Risk Factor sections, analyst reports
- Train/val/test: 70/15/15 stratified by source and language

Hyperparameters:
- lr: 2e-5 (linear warmup 10%, then linear decay)
- batch: 32
- max_seq_length: 256
- epochs: 3 (early stop on val F1, patience=1)
- weight_decay: 0.01
- gradient_clip: 1.0

Target: Macro F1 > 0.82 on test set
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np

try:
    from transformers import (
        BertForSequenceClassification,
        BertTokenizer,
        Trainer,
        TrainingArguments,
        EarlyStoppingCallback,
    )
    from datasets import Dataset as HFDataset
    _HF_AVAILABLE = True
except ImportError:
    _HF_AVAILABLE = False

try:
    import mlflow
    _MLFLOW_AVAILABLE = True
except ImportError:
    _MLFLOW_AVAILABLE = False

log = logging.getLogger(__name__)

LABEL2ID = {"NEGATIVE": 0, "NEUTRAL": 1, "POSITIVE": 2}
ID2LABEL = {0: "NEGATIVE", 1: "NEUTRAL", 2: "POSITIVE"}


def build_training_corpus(
    gdelt_path: Optional[str] = None,
    valor_path: Optional[str] = None,
    edgar_path: Optional[str] = None,
    min_per_class: int = 100,
) -> "HFDataset":
    """
    Aggregate and label training data from all sources.

    Returns a HuggingFace Dataset with columns:
    [text, label, language, source]

    When real data paths are not provided, creates a minimal synthetic corpus
    for development/testing purposes only.
    """
    if not _HF_AVAILABLE:
        raise ImportError("transformers and datasets are required: pip install transformers datasets")

    samples = []

    # Load real data if paths provided
    if gdelt_path and Path(gdelt_path).exists():
        import pandas as pd
        df = pd.read_parquet(gdelt_path)
        for _, row in df.iterrows():
            tone = row.get("tone", 0)
            label = "NEGATIVE" if tone < -2 else "POSITIVE" if tone > 2 else "NEUTRAL"
            samples.append({
                "text": str(row.get("title", "")),
                "label": LABEL2ID[label],
                "language": "en",
                "source": "gdelt",
            })

    if valor_path and Path(valor_path).exists():
        import pandas as pd
        df = pd.read_parquet(valor_path)
        for _, row in df.iterrows():
            samples.append({
                "text": str(row.get("headline", "")),
                "label": LABEL2ID[str(row.get("label", "NEUTRAL"))],
                "language": "pt",
                "source": "valor_economico",
            })

    # Synthetic minimal corpus for CI/testing
    if len(samples) < min_per_class * 3:
        log.warning(
            f"Real corpus has {len(samples)} samples. "
            f"Adding synthetic samples for development. DO NOT use in production."
        )
        synthetic = [
            ("Company reports record quarterly revenue growth", "POSITIVE", "en"),
            ("Firm faces bankruptcy proceedings amid debt crisis", "NEGATIVE", "en"),
            ("Quarterly results in line with analyst expectations", "NEUTRAL", "en"),
            ("Empresa registra crescimento recorde no lucro", "POSITIVE", "pt"),
            ("Empresa enfrenta processo de falência por dívidas", "NEGATIVE", "pt"),
            ("Resultados trimestrais em linha com expectativas", "NEUTRAL", "pt"),
        ] * max(1, min_per_class // 2)

        for text, label, lang in synthetic:
            samples.append({
                "text": text, "label": LABEL2ID[label],
                "language": lang, "source": "synthetic",
            })

    return HFDataset.from_list(samples)


def finetune(
    base_model_name: str = "ProsusAI/finbert",
    output_dir: str = "models/artifacts/nexus_sent_v1",
    portuguese_model: bool = False,
    gdelt_path: Optional[str] = None,
    valor_path: Optional[str] = None,
    edgar_path: Optional[str] = None,
    max_seq_length: int = 256,
    num_epochs: int = 3,
    batch_size: int = 32,
    learning_rate: float = 2e-5,
):
    """
    Fine-tune FinBERT for credit sentiment classification.

    If portuguese_model=True, uses neuralmind/bert-large-portuguese-cased
    as base and trains on Portuguese-only subset.
    """
    if not _HF_AVAILABLE:
        raise ImportError("transformers and datasets are required")

    if portuguese_model:
        base_model_name = "neuralmind/bert-large-portuguese-cased"

    log.info(f"Fine-tuning {base_model_name} for credit sentiment...")

    tokenizer = BertTokenizer.from_pretrained(base_model_name)
    model = BertForSequenceClassification.from_pretrained(
        base_model_name,
        num_labels=3,
        label2id=LABEL2ID,
        id2label=ID2LABEL,
    )

    # Build corpus
    dataset = build_training_corpus(gdelt_path, valor_path, edgar_path)
    if portuguese_model:
        dataset = dataset.filter(lambda x: x["language"] == "pt")

    # Tokenize
    def tokenize_fn(examples):
        return tokenizer(
            examples["text"],
            truncation=True,
            max_length=max_seq_length,
            padding="max_length",
        )

    dataset = dataset.map(tokenize_fn, batched=True)
    dataset = dataset.train_test_split(test_size=0.15, seed=42, stratify_by_column="label")

    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=num_epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=learning_rate,
        weight_decay=0.01,
        warmup_ratio=0.1,
        evaluation_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="eval_f1",
        greater_is_better=True,
        max_grad_norm=1.0,
        report_to="mlflow" if _MLFLOW_AVAILABLE else "none",
        logging_steps=50,
    )

    from sklearn.metrics import f1_score

    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        preds = np.argmax(logits, axis=1)
        f1 = f1_score(labels, preds, average="macro")
        accuracy = (preds == labels).mean()
        return {"f1": f1, "accuracy": float(accuracy)}

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset["train"],
        eval_dataset=dataset["test"],
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=1)],
    )

    trainer.train()

    # Save
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output_dir)
    tokenizer.save_pretrained(output_dir)

    # Log final metrics
    final_metrics = trainer.evaluate()
    with open(f"{output_dir}/eval_metrics.json", "w") as f:
        json.dump(final_metrics, f, indent=2)

    log.info(f"Fine-tuning complete. Model saved to {output_dir}")
    log.info(f"Final metrics: {final_metrics}")

    return final_metrics
