"""Dependencies of SS7: the assistant service with its model and engines."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.config.settings import settings
from app.core.dependencies import DbSession
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.simulation.simulation_dao import SimulationDAO
from app.service.assistant.assistant_service import AssistantService
from app.service.assistant.engine_data import EngineFinancialData
from app.service.assistant.financial_data import FinancialData
from app.service.assistant.llm import LanguageModel
from app.service.cashflow.cashflow_service import CashFlowService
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
    """The engines of SS2 and SS6 on the request session."""
    cashflow_dao = CashFlowDAO(db)
    return EngineFinancialData(
        cashflow_dao,
        CashFlowService(cashflow_dao),
        WhatIfSimulator(cashflow_dao, SimulationDAO(db)),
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
