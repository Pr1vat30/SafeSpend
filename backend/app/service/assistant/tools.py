"""Functions exposed to the model through Function Calling (RF_PRE_5, SDD §5.4).

Each function validates the arguments chosen by the model, reads the values from the engines
through `FinancialData` and returns a `FunctionResult` with:
- `payload`: aggregated values only (RNF_PV_1), amounts as "180.00" and dates as ISO strings;
- `display`: the same values formatted for the box shown to the user.
Errors go back to the model as `{"error": ...}`, so it can ask the user for the missing data
(UC_RF_PRE_5, 3.a). No function writes data (RF_PRE_5).
"""

from collections.abc import Awaitable, Callable
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.exceptions import AppException
from app.service.assistant import messages as msg
from app.service.assistant.financial_data import (
    AlternativesComparison,
    AlternativesRequest,
    ExpenseSimulation,
    FinancialData,
    FinancialDataUnavailableError,
    FinancialSituation,
    ProjectionSummary,
)
from app.service.assistant.llm import DisplayValue, FunctionCall, FunctionResult, ToolSpec

MAX_AMOUNT = Decimal("1000000000")
CENT = Decimal("0.01")

GET_SITUATION = "get_financial_situation"
SIMULATE_EXPENSE = "simulate_expense"
COMPARE_ALTERNATIVES = "compare_purchase_alternatives"

_AMOUNT = {"type": "number", "description": "Importo in euro, maggiore di zero"}
_DATE = {"type": "string", "description": "Data nel formato AAAA-MM-GG"}

TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name=GET_SITUATION,
        description=(
            "Situazione attuale dell'utente: saldo previsto oggi, Saldo Minimo e Data Critica "
            "dell'orizzonte, Safe-to-Spend totale e giornaliero, livello di rischio, Safety "
            "Buffer, data della prossima entrata, totale delle uscite previste e totali per "
            "categoria. Usala per domande su saldo, STS e scadenze."
        ),
        parameters={"type": "object", "properties": {}},
    ),
    ToolSpec(
        name=SIMULATE_EXPENSE,
        description=(
            "Simula in memoria una spesa ipotetica e restituisce Saldo Minimo, Data Critica, "
            "Safe-to-Spend e livello di rischio con e senza la spesa, la quota del Safety "
            "Buffer intaccata e la prossima entrata. Non salva nulla."
        ),
        parameters={
            "type": "object",
            "properties": {
                "amount": _AMOUNT,
                "expense_date": {**_DATE, "description": "Data della spesa; se assente, oggi"},
            },
            "required": ["amount"],
        },
    ),
    ToolSpec(
        name=COMPARE_ALTERNATIVES,
        description=(
            "Confronta la stessa spesa pagata subito, posticipata (a una data o alla prossima "
            "entrata) e, se l'utente indica numero di rate e TAEG, a rate. Per ogni modalità "
            "restituisce livello di rischio, Saldo Minimo, Data Critica e costo totale, e indica "
            "quella con il Saldo Minimo più alto. Non raccomandare finanziamenti."
        ),
        parameters={
            "type": "object",
            "properties": {
                "amount": _AMOUNT,
                "postponed_date": {
                    **_DATE,
                    "description": "Data dell'acquisto posticipato; se assente, prossima entrata",
                },
                "installments": {
                    "type": "integer",
                    "description": "Numero di rate mensili, da 2 a 24",
                },
                "taeg": {"type": "number", "description": "TAEG annuo in percentuale"},
            },
            "required": ["amount"],
        },
    ),
)


_Values = tuple[dict[str, Any], list[DisplayValue]]


class ToolArgumentError(ValueError):
    pass


class AssistantTools:
    """The functions of one request, bound to the authenticated user (RNF_SE_3)."""

    specs = TOOL_SPECS

    def __init__(self, data: FinancialData, id_user: int, today: date):
        self._data = data
        self._id_user = id_user
        self._today = today
        self._handlers: dict[str, Callable[[dict[str, Any]], Awaitable[_Values]]] = {
            GET_SITUATION: self._situation,
            SIMULATE_EXPENSE: self._simulate_expense,
            COMPARE_ALTERNATIVES: self._compare_alternatives,
        }

    async def run(self, call: FunctionCall) -> FunctionResult:
        handler = self._handlers.get(call.name)
        if handler is None:
            return _error(call, msg.TOOL_UNKNOWN)
        try:
            payload, display = await handler(call.args)
        except ToolArgumentError as exc:
            return _error(call, str(exc))
        except FinancialDataUnavailableError:
            return _error(call, msg.TOOL_DATA_UNAVAILABLE)
        except AppException as exc:  # e.g. profile or initial balance missing (engine)
            return _error(call, exc.message)
        except ValueError as exc:  # arguments rejected by the engine (e.g. date out of horizon)
            return _error(call, str(exc))
        return FunctionResult(call=call, payload=payload, display=tuple(display))

    async def current_situation(self) -> FunctionResult | None:
        """Current STS and risk for the standard replies (RNF_AF_4, RNF_AF_7), if available."""
        result = await self.run(FunctionCall(name=GET_SITUATION, args={}))
        return None if "error" in result.payload else result

    # --- handlers ---------------------------------------------------------------------------

    async def _situation(self, _: dict[str, Any]) -> _Values:
        return _situation_values(await self._data.situation(self._id_user, self._today))

    async def _simulate_expense(self, args: dict[str, Any]) -> _Values:
        amount = _amount(args.get("amount"))
        expense_date = _date(args.get("expense_date")) or self._today
        simulation = await self._data.simulate_expense(
            self._id_user, self._today, amount, expense_date
        )
        return _simulation_values(simulation)

    async def _compare_alternatives(self, args: dict[str, Any]) -> _Values:
        installments = args.get("installments")
        if installments is not None:
            if isinstance(installments, float) and installments.is_integer():
                installments = int(installments)
            if not isinstance(installments, int) or not 2 <= installments <= 24:
                raise ToolArgumentError(msg.INSTALLMENTS_INVALID)
        taeg = args.get("taeg")
        if taeg is not None:
            taeg = _decimal(taeg, msg.TAEG_INVALID)
            if not 0 <= taeg <= 100:
                raise ToolArgumentError(msg.TAEG_INVALID)
        if (installments is None) != (taeg is None):  # RF_PRE_3: TAEG given by the user
            raise ToolArgumentError(msg.INSTALLMENTS_NEED_TAEG)
        request = AlternativesRequest(
            amount=_amount(args.get("amount")),
            postponed_date=_date(args.get("postponed_date")),
            installments=installments,
            taeg=taeg,
        )
        comparison = await self._data.compare_alternatives(self._id_user, self._today, request)
        return _alternatives_values(comparison)


# --- argument parsing --------------------------------------------------------------------------


def _decimal(value: Any, error: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ToolArgumentError(error)
    try:
        number = Decimal(str(value).replace(",", "."))
    except InvalidOperation as exc:
        raise ToolArgumentError(error) from exc
    if not number.is_finite():
        raise ToolArgumentError(error)
    return number


def _amount(value: Any) -> Decimal:
    amount = _decimal(value, msg.AMOUNT_INVALID)
    if not 0 < amount <= MAX_AMOUNT or amount != amount.quantize(CENT):
        raise ToolArgumentError(msg.AMOUNT_INVALID)
    return amount.quantize(CENT)


def _date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ToolArgumentError(msg.DATE_INVALID) from exc


# --- payload (to the model) and display (to the user) ----------------------------------------


def money(value: Decimal) -> str:
    return f"{value.quantize(CENT)}"


def format_money(value: Decimal) -> str:
    """Italian format: 1.234,56 €."""
    text = f"{value.quantize(CENT):,.2f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return f"{text} €"


def format_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


class _Builder:
    """Collects the same value in the payload and, formatted, in the display list."""

    def __init__(self):
        self.payload: dict[str, Any] = {}
        self.display: list[DisplayValue] = []

    def put(self, key: str, sent: Any, shown: str, target: dict | None, suffix: str):
        (self.payload if target is None else target)[key] = sent
        self.display.append(DisplayValue(key=key, label=msg.LABELS[key] + suffix, value=shown))

    def money(self, key: str, value: Decimal, target: dict | None = None, suffix: str = ""):
        self.put(key, money(value), format_money(value), target, suffix)

    def date(self, key: str, value: date | None, target: dict | None = None, suffix: str = ""):
        if value is not None:
            self.put(key, value.isoformat(), format_date(value), target, suffix)

    def text(self, key: str, value: str, target: dict | None = None, suffix: str = ""):
        self.put(key, value, value, target, suffix)

    def projection(self, summary: ProjectionSummary, target: dict | None = None, suffix=""):
        self.money("minimum_balance", summary.minimum_balance, target, suffix)
        self.date("critical_date", summary.critical_date, target, suffix)
        self.money("safe_to_spend", summary.safe_to_spend, target, suffix)
        self.text("risk_level", summary.risk_level, target, suffix)

    def build(self) -> _Values:
        return self.payload, self.display


def _situation_values(s: FinancialSituation) -> _Values:
    b = _Builder()
    b.payload["as_of"] = s.as_of.isoformat()
    b.payload["horizon_end_date"] = s.horizon_end_date.isoformat()
    b.money("balance_today", s.balance_today)
    b.projection(s.projection)
    b.money("daily_safe_to_spend", s.daily_safe_to_spend)
    b.money("safety_buffer", s.safety_buffer)
    b.money("buffer_shortfall", s.buffer_shortfall)
    b.date("next_income_date", s.next_income_date)
    b.money("upcoming_outflows_total", s.upcoming_outflows_total)
    if s.category_totals:
        b.payload["category_totals"] = {k: money(v) for k, v in s.category_totals.items()}
        b.display.extend(
            DisplayValue(
                key="category_total", label=f"Uscite previste – {k}", value=format_money(v)
            )
            for k, v in s.category_totals.items()
        )
    return b.build()


def _simulation_values(s: ExpenseSimulation) -> _Values:
    b = _Builder()
    b.money("expense_amount", s.amount)
    b.date("expense_date", s.expense_date)
    b.payload["without_expense"], b.payload["with_expense"] = {}, {}
    b.projection(s.before, b.payload["without_expense"], msg.BEFORE_SUFFIX)
    b.projection(s.after, b.payload["with_expense"], msg.AFTER_SUFFIX)
    b.money("safety_buffer", s.safety_buffer)
    b.money("buffer_shortfall", s.buffer_shortfall)
    b.date("next_income_date", s.next_income_date)
    return b.build()


def _alternatives_values(c: AlternativesComparison) -> _Values:
    b = _Builder()
    b.money("expense_amount", c.amount)
    modes = []
    for outcome in c.outcomes:
        mode: dict[str, Any] = {"mode": outcome.mode}
        suffix = f" – {msg.MODE_LABELS[outcome.mode]}"
        b.date("expense_date", outcome.purchase_date, mode, suffix)
        b.projection(outcome.projection, mode, suffix)
        b.money("total_cost", outcome.total_cost, mode, suffix)
        if outcome.monthly_installment is not None:
            b.money("monthly_installment", outcome.monthly_installment, mode, suffix)
        if outcome.installments is not None:
            b.put("installments", outcome.installments, str(outcome.installments), mode, suffix)
        if outcome.taeg is not None:
            shown = format_money(outcome.taeg).replace(" €", "%")
            b.put("taeg", money(outcome.taeg), shown, mode, suffix)
        b.money(
            "active_installments_month_sum", outcome.active_installments_month_sum, mode, suffix
        )
        modes.append(mode)
    b.payload["modes"] = modes
    b.text("highest_minimum_mode", msg.MODE_LABELS[c.highest_minimum_mode])
    return b.build()


def _error(call: FunctionCall, message: str) -> FunctionResult:
    return FunctionResult(call=call, payload={"error": message})
