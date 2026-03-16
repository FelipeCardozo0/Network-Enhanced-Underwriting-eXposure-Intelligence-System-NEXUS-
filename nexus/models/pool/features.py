"""Feature definitions for NEXUS-POOL forecast model."""

from __future__ import annotations

POOL_FEATURES = [
    "inadimplencia_90d",          # Target (lagged) and key predictor
    "inadimplencia_360d",         # Long-term delinquency trend
    "subordination_ratio",        # Credit enhancement buffer
    "pl_growth_mom",              # Pool growth/shrinkage MoM
    "new_receivables_volume",     # New origination volume (normalized)
    "average_ticket_brl",         # Average receivable ticket (log-scaled)
    "selic_monthly",              # Monthly SELIC rate
    "cdi_monthly",                # Monthly CDI rate
    "sector_default_rate_bcb",    # Sector-level BCB default rate
    "unemployment_pnad",          # PNAD unemployment rate
    "usd_brl_ptax",               # FX rate (relevant for export-linked pools)
    "originator_health_score",    # Originator PD model score (intermediate output)
]

N_FEATURES = len(POOL_FEATURES)
SEQUENCE_LENGTH = 24      # 24 months of history
FORECAST_HORIZON = 3      # Predict 3 months ahead
