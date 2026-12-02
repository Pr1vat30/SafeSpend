"""Dependencies of SS7: the assistant service with its model and engines."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.config.settings import settings
from app.core.dependencies import DbSession
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.planned_transaction.planned_transaction_dao import PlannedTransactionDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.simulation.simulation_dao import SimulationDAO
from app.service.assistant.assistant_service import AssistantService
from app.service.assistant.engine_data import EngineFinancialData
from app.service.assistant.financial_data import FinancialData
from app.service.assistant.llm import LanguageModel
from app.service.cashflow.cashflow_service import CashFlowService
from app.service.planned_transaction.planned_transaction_service import (
    PlannedTransactionService,
)
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService
from app.service.simulation.alternative_simulator import AlternativeSimulator
from app.service.simulation.whatif_simulator import WhatIfSimulator


@lru_cache
def get_language_model() -> LanguageModel:
    """One Gemini client per process (imported here, so tests never load the SDK)."""
    from app.service.assistant.gemini_adapter import GeminiAdapter

    return GeminiAdapter(
        settings.GEMINI_API_KEY,
        settings.GEMINI_MODEL,
        settings.GEMINI_TIMEOUT_SECONDS,
        settings.GEMINI_THINKING_LEVEL or None,
    )


def get_financial_data(db: DbSession) -> FinancialData:
    """The engines of SS2 and SS6 on the request session (the assistant never writes)."""
    cashflow_dao = CashFlowDAO(db)
    whatif = WhatIfSimulator(cashflow_dao, SimulationDAO(db))
    return EngineFinancialData(
        cashflow_dao,
        CashFlowService(cashflow_dao),
        whatif,
        AlternativeSimulator(
            cashflow_dao,
            whatif,
            PlannedTransactionService(PlannedTransactionDAO(db)),
            RecurringRuleService(RecurringRuleDAO(db)),
        ),
    )


def get_assistant_service(
    db: DbSession,
    model: Annotated[LanguageModel, Depends(get_language_model)],
    financial_data: Annotated[FinancialData, Depends(get_financial_data)],
) -> AssistantService:
    return AssistantService(
        model, financial_data, FinancialProfileDAO(db), settings.GEMINI_TIMEOUT_SECONDS
    )


AssistantServiceDep = Annotated[AssistantService, Depends(get_assistant_service)]
