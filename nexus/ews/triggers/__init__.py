"""All 15 NEXUS EWS trigger classes."""

from nexus.ews.triggers.inadimplencia_spike import InadimplenciaSpikeTrigger
from nexus.ews.triggers.excess_spread_compression import ExcessSpreadCompressionTrigger
from nexus.ews.triggers.litigation_new_material import LitigationNewMaterialTrigger
from nexus.ews.triggers.ownership_change import OwnershipChangeTrigger
from nexus.ews.triggers.sentiment_deterioration import SentimentDeteriorationTrigger
from nexus.ews.triggers.regulatory_action import RegulatoryActionTrigger
from nexus.ews.triggers.reclame_aqui_decline import ReclameAquiDeclineTrigger
from nexus.ews.triggers.financial_ratio_breach import FinancialRatioBreachTrigger
from nexus.ews.triggers.bankruptcy_filing import BankruptcyFilingTrigger
from nexus.ews.triggers.servicer_quality_decline import ServicerQualityDeclineTrigger
from nexus.ews.triggers.concentration_breach import ConcentrationBreachTrigger
from nexus.ews.triggers.reserve_account_draw import ReserveAccountDrawTrigger
from nexus.ews.triggers.psi_model_drift import PSIModelDriftTrigger
from nexus.ews.triggers.credit_bureau_derogatory import CreditBureauDerogatory
from nexus.ews.triggers.key_person_departure import KeyPersonDepartureTrigger

ALL_TRIGGERS = [
    InadimplenciaSpikeTrigger(),
    ExcessSpreadCompressionTrigger(),
    LitigationNewMaterialTrigger(),
    OwnershipChangeTrigger(),
    SentimentDeteriorationTrigger(),
    RegulatoryActionTrigger(),
    ReclameAquiDeclineTrigger(),
    FinancialRatioBreachTrigger(),
    BankruptcyFilingTrigger(),
    ServicerQualityDeclineTrigger(),
    ConcentrationBreachTrigger(),
    ReserveAccountDrawTrigger(),
    PSIModelDriftTrigger(),
    CreditBureauDerogatory(),
    KeyPersonDepartureTrigger(),
]
