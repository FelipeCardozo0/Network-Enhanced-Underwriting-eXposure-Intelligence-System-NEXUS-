"""EM training for Splink entity linker on unlabelled data."""

from __future__ import annotations

import pandas as pd


def train_on_unlabelled(linker, df: pd.DataFrame, target_rows: int = 1_000_000) -> None:
    """
    Train Splink EM model using expectation-maximization on unlabelled data.
    """
    linker.estimate_probability_two_random_records_match(
        ["l.source_id = r.source_id"],
        recall=0.7,
    )
    linker.estimate_u_using_random_sampling(max_pairs=target_rows)
    linker.estimate_parameters_using_expectation_maximisation(
        "l.source_id = r.source_id",
        estimate_without_term_freq_blocking=True,
    )
    linker.estimate_parameters_using_expectation_maximisation(
        "jaro_winkler_similarity(l.legal_name_cleaned, r.legal_name_cleaned) > 0.7",
        estimate_without_term_freq_blocking=True,
    )
