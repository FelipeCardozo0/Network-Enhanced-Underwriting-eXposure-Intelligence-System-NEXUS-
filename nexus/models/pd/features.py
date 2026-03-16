"""
Feature definitions for NEXUS PD models (BR and US).

Each FeatureSpec documents:
- source feature view (Feast)
- update frequency
- expected direction relative to PD
- imputation strategy
- credit rationale
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass
class FeatureSpec:
    name: str
    category: str
    source_feature_view: str
    dtype: str
    expected_direction: Literal["positive", "negative", "ambiguous"]
    """positive = higher value → higher PD; negative = higher value → lower PD"""
    imputation_strategy: str
    description: str


# ── Brazil PD Feature Set ────────────────────────────────────────────────────

BR_PD_FEATURES: list[FeatureSpec] = [
    # Financial Ratios
    FeatureSpec("dscr",                   "financial", "financial_features", "float64", "negative",  "median_by_cnae",  "Debt service coverage ratio: EBITDA / annual debt service"),
    FeatureSpec("net_debt_ebitda",        "financial", "financial_features", "float64", "positive",  "median_by_cnae",  "Net Debt / EBITDA: leverage indicator"),
    FeatureSpec("current_ratio",          "financial", "financial_features", "float64", "negative",  "median_by_cnae",  "Current assets / current liabilities"),
    FeatureSpec("interest_coverage",      "financial", "financial_features", "float64", "negative",  "median_by_cnae",  "EBIT / interest expense"),
    FeatureSpec("ebitda_margin",          "financial", "financial_features", "float64", "negative",  "median_by_cnae",  "EBITDA / Revenue"),
    FeatureSpec("receivables_turnover",   "financial", "financial_features", "float64", "negative",  "median_by_cnae",  "Revenue / average receivables"),
    FeatureSpec("revenue_growth_yoy",     "financial", "financial_features", "float64", "negative",  "zero",            "Year-over-year revenue growth rate"),
    FeatureSpec("capital_social",         "financial", "financial_features", "float64", "negative",  "zero",            "Registered capital (proxy for size)"),
    FeatureSpec("sector_dscr_pctile",     "financial", "financial_features", "float64", "negative",  "constant:-1",     "Percentile rank of entity DSCR vs CNAE sector peers"),
    FeatureSpec("data_vintage_days",      "financial", "financial_features", "int64",   "positive",  "zero",            "Days since last financial data update — older = less reliable"),

    # Litigation Features
    FeatureSpec("ler",                    "litigation", "litigation_features", "float64", "positive", "zero",           "Litigation Exposure Ratio: total exposure / equity"),
    FeatureSpec("active_labor_cases",     "litigation", "litigation_features", "int64",   "positive", "zero",           "Count of active labor (trabalhista) cases"),
    FeatureSpec("active_tax_cases",       "litigation", "litigation_features", "int64",   "positive", "zero",           "Count of active tax (fiscal) cases"),
    FeatureSpec("new_cases_30d",          "litigation", "litigation_features", "int64",   "positive", "zero",           "New cases filed in last 30 days — acceleration signal"),
    FeatureSpec("cases_trend_90d",        "litigation", "litigation_features", "float64", "positive", "zero",           "Slope of case count over 90 days — positive = accelerating"),
    FeatureSpec("has_regulatory_action",  "litigation", "litigation_features", "bool",    "positive", "zero",           "CVM, BACEN, or CADE regulatory enforcement action"),

    # Graph / Connected-Party Features
    FeatureSpec("cprs",                   "graph", "graph_features", "float64", "positive", "constant:50", "Connected-Party Risk Score (0-100) from knowledge graph"),
    FeatureSpec("direct_negative_signals","graph", "graph_features", "int64",   "positive", "zero",        "Count of negative signals at hop=1 in graph"),
    FeatureSpec("ubo_has_default",        "graph", "graph_features", "bool",    "positive", "zero",        "UBO controls an entity with recorded default"),
    FeatureSpec("ownership_change_90d",   "graph", "graph_features", "bool",    "positive", "zero",        "QSA change in last 90 days"),
    FeatureSpec("supply_concentration",   "graph", "graph_features", "float64", "positive", "zero",        "HHI of customer CNPJ relationships — high = customer concentration"),

    # Sentiment & Reputation
    FeatureSpec("sentiment_score_90d",    "sentiment", "sentiment_features", "float64", "positive", "zero",        "Mean news sentiment (NEXUS-SENT) over 90 days, -1 to +1, negated for PD"),
    FeatureSpec("reclame_aqui_score",     "sentiment", "sentiment_features", "float64", "negative", "constant:5",  "Reclame Aqui score 0-10; lower = more complaints"),
    FeatureSpec("ra_resolution_rate",     "sentiment", "sentiment_features", "float64", "negative", "constant:0.5","Reclame Aqui resolution rate 0-1"),
    FeatureSpec("ra_score_trend_12m",     "sentiment", "sentiment_features", "float64", "positive", "zero",        "Slope of Reclame Aqui score over 12 months"),

    # Macroeconomic Context
    FeatureSpec("selic_at_origination",       "macro", "macro_features", "float64", "positive",  "macro_current", "SELIC rate at time of origination"),
    FeatureSpec("sector_default_rate_bcb",    "macro", "macro_features", "float64", "positive",  "macro_current", "BCB sector-level default rate for this CNAE"),
    FeatureSpec("usd_brl_vol_30d",            "macro", "macro_features", "float64", "ambiguous", "macro_current", "30-day USD/BRL volatility — relevant for export sectors"),
    FeatureSpec("ipca_yoy",                   "macro", "macro_features", "float64", "positive",  "macro_current", "IPCA inflation year-over-year — cost pressure proxy"),

    # Entity Meta-Features
    FeatureSpec("company_age_years",      "entity", "entity_features", "float64", "negative",  "median_by_cnae", "Years since CNPJ registration date"),
    FeatureSpec("is_me_epp",              "entity", "entity_features", "bool",    "positive",  "zero",            "Micro or small enterprise classification"),
    FeatureSpec("cnae_1digit",            "entity", "entity_features", "int64",   "ambiguous", "constant:-1",     "1-digit CNAE sector code (one-hot encode at training time)"),
    FeatureSpec("registration_status_ok", "entity", "entity_features", "bool",    "negative",  "zero",            "situacao_cadastral = ATIVA"),
]

# ── US PD Feature Set ─────────────────────────────────────────────────────────

US_PD_FEATURES: list[FeatureSpec] = [
    # Financial Ratios
    FeatureSpec("dscr",                  "financial", "financial_features", "float64", "negative",  "median_by_sic",  "Debt service coverage ratio"),
    FeatureSpec("net_debt_ebitda",       "financial", "financial_features", "float64", "positive",  "median_by_sic",  "Net Debt / EBITDA"),
    FeatureSpec("current_ratio",         "financial", "financial_features", "float64", "negative",  "median_by_sic",  "Current assets / current liabilities"),
    FeatureSpec("interest_coverage",     "financial", "financial_features", "float64", "negative",  "median_by_sic",  "EBIT / interest expense"),
    FeatureSpec("ebitda_margin",         "financial", "financial_features", "float64", "negative",  "median_by_sic",  "EBITDA / Revenue"),
    FeatureSpec("revenue_growth_yoy",    "financial", "financial_features", "float64", "negative",  "zero",           "Year-over-year revenue growth rate"),
    FeatureSpec("data_vintage_days",     "financial", "financial_features", "int64",   "positive",  "zero",           "Age of financial data in days"),

    # Litigation (PACER)
    FeatureSpec("ler",                   "litigation", "litigation_features", "float64", "positive", "zero",  "Litigation Exposure Ratio"),
    FeatureSpec("active_cases_total",    "litigation", "litigation_features", "int64",   "positive", "zero",  "Total active federal court cases"),
    FeatureSpec("has_bankruptcy_filing", "litigation", "litigation_features", "bool",    "positive", "zero",  "Active Chapter 7/11/13 filing in PACER"),
    FeatureSpec("new_cases_30d",         "litigation", "litigation_features", "int64",   "positive", "zero",  "New cases filed in last 30 days"),

    # Graph
    FeatureSpec("cprs",                  "graph", "graph_features", "float64", "positive", "constant:50", "Connected-Party Risk Score"),
    FeatureSpec("ubo_has_default",       "graph", "graph_features", "bool",    "positive", "zero",        "UBO default history"),

    # Sentiment (GDELT + Google)
    FeatureSpec("sentiment_score_90d",   "sentiment", "sentiment_features", "float64", "positive", "zero",       "GDELT news sentiment 90d"),
    FeatureSpec("google_rating",         "sentiment", "sentiment_features", "float64", "negative", "constant:3.5","Google Places rating 1-5"),
    FeatureSpec("is_operationally_active","sentiment","sentiment_features", "float64", "negative", "zero",       "Business listed as OPERATIONAL on Google Places"),

    # Macro (FRED)
    FeatureSpec("fed_funds_rate",        "macro", "macro_features", "float64", "positive",  "macro_current", "Federal funds rate at origination"),
    FeatureSpec("us_unemployment",       "macro", "macro_features", "float64", "positive",  "macro_current", "US unemployment rate"),
    FeatureSpec("hy_spread",             "macro", "macro_features", "float64", "positive",  "macro_current", "HY spread (ICE BofA) — credit environment"),
    FeatureSpec("vix",                   "macro", "macro_features", "float64", "positive",  "macro_current", "VIX volatility index"),

    # Entity Meta
    FeatureSpec("company_age_years",     "entity", "entity_features", "float64", "negative", "median_by_sic", "Years since incorporation"),
    FeatureSpec("naics_2digit",          "entity", "entity_features", "int64",   "ambiguous","constant:-1",   "2-digit NAICS code (one-hot encode)"),
]

BR_FEATURE_NAMES = [f.name for f in BR_PD_FEATURES]
US_FEATURE_NAMES = [f.name for f in US_PD_FEATURES]
