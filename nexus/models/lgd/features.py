"""Feature definitions for NEXUS LGD models."""

from __future__ import annotations

from dataclasses import dataclass

@dataclass
class LGDFeatureSpec:
    name: str
    category: str
    description: str
    imputation: str


BR_LGD_FEATURES: list[LGDFeatureSpec] = [
    LGDFeatureSpec("collateral_type",         "collateral", "Type of collateral: IMOVEL, VEICULO, RECEBIVEL, AVAL, SEM_GARANTIA, DUPLICATA", "mode"),
    LGDFeatureSpec("collateral_ltv",          "collateral", "Lien amount / estimated collateral value — higher = less cushion", "constant:1.0"),
    LGDFeatureSpec("encumbrance_count",       "collateral", "Number of existing senior liens on the collateral", "zero"),
    LGDFeatureSpec("loan_type",               "loan",       "Loan instrument: duplicata, CCB, credit_card, rural, consignado", "mode"),
    LGDFeatureSpec("capital_social_log",      "obligor",    "Log of registered capital — proxy for entity size", "zero"),
    LGDFeatureSpec("cnae_1digit",             "obligor",    "1-digit CNAE sector code", "constant:-1"),
    LGDFeatureSpec("sector_lgd_prior",        "macro",      "BCB historical sector recovery rate (1 - historical LGD)", "constant:0.30"),
    LGDFeatureSpec("selic_at_default",        "macro",      "SELIC rate at time of default — affects asset liquidation prices", "macro_current"),
    LGDFeatureSpec("unemployment_at_default", "macro",      "Unemployment rate at default — affects auction buyer capacity", "macro_current"),
    LGDFeatureSpec("time_since_default_yrs",  "workout",    "Years since default event — longer = lower recovery (time decay)", "zero"),
]

US_LGD_FEATURES: list[LGDFeatureSpec] = [
    LGDFeatureSpec("collateral_type",       "collateral", "Collateral type: auto, real_estate, receivable, unsecured", "mode"),
    LGDFeatureSpec("collateral_ltv",        "collateral", "LTV ratio at default", "constant:1.0"),
    LGDFeatureSpec("loan_type",             "loan",       "Asset class: auto, credit_card, student_loan, CMBS, RMBS", "mode"),
    LGDFeatureSpec("naics_2digit",          "obligor",    "2-digit NAICS sector code", "constant:-1"),
    LGDFeatureSpec("sector_lgd_prior",      "macro",      "Historical sector recovery from Fed Z1 data", "constant:0.40"),
    LGDFeatureSpec("sofr_at_default",       "macro",      "SOFR at default — affects asset liquidation values", "macro_current"),
    LGDFeatureSpec("us_unemployment",       "macro",      "US unemployment rate at default", "macro_current"),
    LGDFeatureSpec("hpa_rate",              "macro",      "Home price appreciation rate (for RMBS/CMBS)", "constant:0.03"),
    LGDFeatureSpec("time_since_default_yrs","workout",    "Years since default — time decay on recovery", "zero"),
]
