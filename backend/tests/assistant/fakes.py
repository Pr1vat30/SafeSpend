"""Test doubles of SS7: a scripted language model and the engine values of SC_RF_PRE_5.

SC_RF_PRE_5: Gilberto wants a 600 € computer today; with the expense the Saldo Minimo is
180 € on the 30th, under the 300 € Safety Buffer (120 € used), level Attenzione; the next
salary arrives on the 27th.
"""

import asyncio
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.service.assistant.financial_data import (
    AlternativeOutcome,
    AlternativesComparison,
    AlternativesRequest,
    ExpenseSimulation,
    FinancialDataUnavailableError,
    FinancialSituation,
    ProjectionSummary,
)
from app.service.assistant.llm import (
    ChatTurn,
    FunctionCall,
    FunctionResult,
    GeminiReply,
    ToolSpec,
)

TODAY = date(2026, 11, 20)
CRITICAL_DATE = date(2026, 11, 30)
NEXT_INCOME = date(2026, 12, 27)
D = Decimal

BEFORE = ProjectionSummary(D("780.00"), CRITICAL_DATE, D("480.00"), "Sostenibile")
AFTER = ProjectionSummary(D("180.00"), CRITICAL_DATE, D("0.00"), "Attenzione")


class UnavailableData:
    """FinancialData whose engines cannot answer (e.g. the Alternative Simulator today)."""

    async def situation(self, id_user: int, today: date) -> FinancialSituation:
        raise FinancialDataUnavailableError("situation")

    async def simulate_expense(
        self, id_user: int, today: date, amount: Decimal, expense_date: date
    ) -> ExpenseSimulation:
        raise FinancialDataUnavailableError("simulation")

    async def compare_alternatives(
        self, id_user: int, today: date, request: AlternativesRequest
    ) -> AlternativesComparison:
        raise FinancialDataUnavailableError("alternatives")


class ScenarioData:
    """FinancialData returning the values of SC_RF_PRE_5; records the calls."""

    def __init__(self):
        self.calls: list[tuple] = []

    async def situation(self, id_user: int, today: date) -> FinancialSituation:
        self.calls.append(("situation", id_user, today))
        return FinancialSituation(
            as_of=today,
            balance_today=D("1450.00"),
            projection=BEFORE,
            daily_safe_to_spend=D("12.97"),
            safety_buffer=D("300.00"),
            horizon_end_date=date(2026, 12, 19),
            next_income_date=NEXT_INCOME,
            upcoming_outflows_total=D("920.00"),
        )

    async def simulate_expense(
        self, id_user: int, today: date, amount: Decimal, expense_date: date
    ) -> ExpenseSimulation:
        self.calls.append(("simulate", id_user, today, amount, expense_date))
        return ExpenseSimulation(amount, expense_date, BEFORE, AFTER, D("300.00"), NEXT_INCOME)

    async def compare_alternatives(
        self, id_user: int, today: date, request: AlternativesRequest
    ) -> AlternativesComparison:
        self.calls.append(("alternatives", id_user, today, request))
        later = ProjectionSummary(D("540.00"), CRITICAL_DATE, D("240.00"), "Sostenibile")
        outcomes = [
            AlternativeOutcome("immediate", today, AFTER, request.amount, D("0.00")),
            AlternativeOutcome("postponed", NEXT_INCOME, later, request.amount, D("0.00")),
        ]
        if request.installments is not None:
            rates = ProjectionSummary(D("700.00"), CRITICAL_DATE, D("400.00"), "Sostenibile")
            outcomes.append(
                AlternativeOutcome(
                    "installments",
                    today,
                    rates,
                    total_cost=D("619.92"),
                    active_installments_month_sum=D("0.00"),
                    monthly_installment=D("51.66"),
                    installments=request.installments,
                    taeg=request.taeg,
                )
            )
        return AlternativesComparison(request.amount, tuple(outcomes))


class FakeChat:
    def __init__(self, model: "FakeModel"):
        self.model = model

    async def send(self, text: str) -> GeminiReply:
        self.model.sent.append(text)
        return await self.model.next_turn()

    async def send_result(self, results: Sequence[FunctionResult]) -> GeminiReply:
        self.model.sent.append(list(results))
        return await self.model.next_turn()


class FakeModel:
    """LanguageModel answering with a script of turns (or raising the scripted exceptions)."""

    def __init__(self, *script: GeminiReply | Exception, delay: float = 0):
        self.script = list(script)
        self.delay = delay
        self.sent: list = []
        self.system_instruction = ""
        self.history: list[ChatTurn] = []
        self.tools: list[ToolSpec] = []

    def start_chat(self, system_instruction, history, tools) -> FakeChat:
        self.system_instruction = system_instruction
        self.history = list(history)
        self.tools = list(tools)
        return FakeChat(self)

    async def next_turn(self) -> GeminiReply:
        if self.delay:
            await asyncio.sleep(self.delay)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def calls(*items: tuple[str, dict]) -> GeminiReply:
    return GeminiReply(function_calls=tuple(FunctionCall(name, args) for name, args in items))


def text(value: str) -> GeminiReply:
    return GeminiReply(text=value)


class FakeProfiles:
    def __init__(self, ai_consent: bool | None = True):
        self.profile = None if ai_consent is None else SimpleNamespace(ai_consent=ai_consent)

    async def get(self, id_user: int):
        return self.profile
