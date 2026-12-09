"""Unit tests of RecurringRuleService with a fake DAO (no database needed).

Category Partition: each test covers one class of input of UC_RF_CF_2 (valid, past date,
end date not after first, wrong category, rule of another user, invalid state transition).
"""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.api.dto.recurring_rule.schema import RecurringRuleCreate, RecurringRuleUpdate
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService

TODAY = date(2026, 11, 24)
USER = 1


class FakeDAO:
    """In-memory stand-in for RecurringRuleDAO."""

    def __init__(self, category_types=None):
        self.rules = {}
        self.category_types = category_types if category_types is not None else {10: "expense"}
        self._next_id = 1

    async def add(self, rule):
        rule.id_recurring_rule = self._next_id
        rule.status = rule.status or "active"
        rule.is_installment = bool(rule.is_installment)
        self._next_id += 1
        self.rules[rule.id_recurring_rule] = rule
        return rule

    async def save(self, rule):
        return rule

    async def get_by_id_for_user(self, rule_id, user_id):
        rule = self.rules.get(rule_id)
        return rule if rule is not None and rule.id_user == user_id else None

    async def list_by_user(self, user_id, status=None):
        return [r for r in self.rules.values() if r.id_user == user_id]

    async def delete(self, rule):
        del self.rules[rule.id_recurring_rule]

    async def get_category_type(self, category_id, user_id):
        return self.category_types.get(category_id)

    async def get_by_goal(self, goal_id, user_id):
        for rule in self.rules.values():
            if rule.id_goal == goal_id and rule.id_user == user_id:
                return rule
        return None


def make_service(dao=None):
    return RecurringRuleService(dao or FakeDAO(), today=lambda: TODAY)


def valid_data(**overrides):
    base = {
        "name": "Palestra",
        "type": "expense",
        "amount": Decimal("50.00"),
        "id_category": 10,
        "frequency": "monthly",
        "first_occurrence_date": date(2026, 12, 10),
        "end_date": date(2027, 12, 10),
    }
    return RecurringRuleCreate(**{**base, **overrides})


# -- creation -----------------------------------------------------------------------------


# TC_5.1.3 - TF03: regola valida con data di fine
@pytest.mark.asyncio
async def test_create_valid_rule():
    service = make_service()
    rule = await service.create(USER, valid_data())
    assert rule.id_user == USER
    assert rule.amount == Decimal("50.00")
    assert rule.status == "active"


# TC_5.1.2 - TF02: prima occorrenza oggi
@pytest.mark.asyncio
async def test_create_first_occurrence_today_is_allowed():
    rule = await make_service().create(USER, valid_data(first_occurrence_date=TODAY, end_date=None))
    assert rule.first_occurrence_date == TODAY
    assert rule.end_date is None
    assert rule.status == "active"


# TC_5.1.1 - TF01: prima occorrenza nel passato
@pytest.mark.asyncio
async def test_create_first_occurrence_in_past_is_rejected():
    with pytest.raises(AppException):
        await make_service().create(USER, valid_data(first_occurrence_date=date(2026, 11, 23)))


# TC_5.1.4 - TF04: data di fine uguale alla prima occorrenza
@pytest.mark.asyncio
async def test_create_end_date_equal_to_first_is_rejected():
    with pytest.raises(AppException):
        await make_service().create(USER, valid_data(end_date=date(2026, 12, 10)))


# Extra (stessa classe di TC_5.1.2/5.1.3): nessuna data di fine
@pytest.mark.asyncio
async def test_create_without_end_date_is_allowed():
    rule = await make_service().create(USER, valid_data(end_date=None))
    assert rule.end_date is None


# TC_5.1.6 - TF06: categoria inesistente
@pytest.mark.asyncio
async def test_create_unknown_category_is_not_found():
    with pytest.raises(NotFoundError):
        await make_service().create(USER, valid_data(id_category=999))


# TC_5.1.7 - TF07: categoria incompatibile col tipo
@pytest.mark.asyncio
async def test_create_category_incompatible_with_type_is_rejected():
    with pytest.raises(AppException):
        await make_service().create(USER, valid_data(type="income"))  # category 10 is 'expense'


# TC_5.1.5 - TF05: categoria "both"
@pytest.mark.asyncio
async def test_create_category_both_accepts_any_type():
    service = make_service(FakeDAO({10: "both"}))
    assert (await service.create(USER, valid_data(type="income"))).type == "income"


# -- DTO validation (importo, nome, frequenza) --------------------------------------------


@pytest.mark.parametrize(
    "amount",
    [Decimal("0"), Decimal("-5"), Decimal("10.005")],
    ids=["TC_5.1.8", "TC_5.1.9", "TC_5.1.10"],
)
def test_dto_rejects_invalid_amount(amount):
    with pytest.raises(ValidationError):
        valid_data(amount=amount)


# TC_5.1.12 - TF12: frequenza "daily"
def test_dto_rejects_unknown_frequency():
    with pytest.raises(ValidationError):
        valid_data(frequency="daily")


# TC_5.1.13 - TF13: nome vuoto
def test_dto_rejects_blank_name():
    with pytest.raises(ValidationError):
        valid_data(name="   ")


# TC_5.1.11 - TF11: tipo "saving"
def test_dto_rejects_saving_type():
    with pytest.raises(ValidationError):
        valid_data(type="saving")


def test_update_dto_rejects_null_for_required_field():
    with pytest.raises(ValidationError):
        RecurringRuleUpdate(amount=None)


# -- access, update, suspend, delete ------------------------------------------------------


@pytest.mark.asyncio
async def test_rule_of_another_user_is_not_found():
    service = make_service()
    rule = await service.create(USER, valid_data())
    with pytest.raises(NotFoundError):
        await service.get(2, rule.id_recurring_rule)


@pytest.mark.asyncio
async def test_update_amount():
    service = make_service()
    rule = await service.create(USER, valid_data())
    updated = await service.update(
        USER, rule.id_recurring_rule, RecurringRuleUpdate(amount=Decimal("60.00"))
    )
    assert updated.amount == Decimal("60.00")


@pytest.mark.asyncio
async def test_update_can_remove_end_date():
    service = make_service()
    rule = await service.create(USER, valid_data())
    updated = await service.update(USER, rule.id_recurring_rule, RecurringRuleUpdate(end_date=None))
    assert updated.end_date is None


@pytest.mark.asyncio
async def test_update_end_date_before_first_is_rejected():
    service = make_service()
    rule = await service.create(USER, valid_data())
    with pytest.raises(AppException):
        await service.update(
            USER, rule.id_recurring_rule, RecurringRuleUpdate(end_date=date(2026, 12, 1))
        )


@pytest.mark.asyncio
async def test_update_schedule_locked_after_first_processing():
    service = make_service()
    rule = await service.create(USER, valid_data())
    rule.last_processed_occurrence_date = date(2026, 12, 10)
    with pytest.raises(ConflictError):
        await service.update(USER, rule.id_recurring_rule, RecurringRuleUpdate(frequency="weekly"))


@pytest.mark.asyncio
async def test_rule_managed_by_goal_or_installments_cannot_be_modified():
    service = make_service()
    rule = await service.create(USER, valid_data())
    rule.is_installment = True
    with pytest.raises(ConflictError):
        await service.suspend(USER, rule.id_recurring_rule)
    with pytest.raises(ConflictError):
        await service.delete(USER, rule.id_recurring_rule)


@pytest.mark.asyncio
async def test_suspend_then_resume():
    service = make_service()
    rule = await service.create(USER, valid_data())
    assert (await service.suspend(USER, rule.id_recurring_rule)).status == "suspended"
    assert (await service.resume(USER, rule.id_recurring_rule)).status == "active"


async def suspended_rule(service, first, last_processed):
    """A monthly rule already running, then suspended (dates set as the Scheduler would)."""
    rule = await service.create(USER, valid_data(end_date=None))
    rule.first_occurrence_date = first
    rule.last_processed_occurrence_date = last_processed
    rule.status = "suspended"
    return rule


@pytest.mark.asyncio
async def test_resume_skips_occurrences_due_while_suspended():
    # Suspended after the 10/09 occurrence, resumed on 24/11: 10/10 and 10/11 are not registered
    service = make_service()
    rule = await suspended_rule(service, date(2026, 8, 10), date(2026, 9, 10))
    resumed = await service.resume(USER, rule.id_recurring_rule)
    assert resumed.last_processed_occurrence_date == date(2026, 11, 10)


@pytest.mark.asyncio
async def test_resume_keeps_the_occurrence_due_today():
    # The 24/11 occurrence falls on the day of the resume: the Scheduler still registers it
    service = make_service()
    rule = await suspended_rule(service, date(2026, 8, 24), date(2026, 9, 24))
    resumed = await service.resume(USER, rule.id_recurring_rule)
    assert resumed.last_processed_occurrence_date == date(2026, 10, 24)


@pytest.mark.asyncio
async def test_resume_of_a_rule_not_started_yet_changes_nothing():
    service = make_service()
    rule = await service.create(USER, valid_data())  # first occurrence 10/12, in the future
    await service.suspend(USER, rule.id_recurring_rule)
    resumed = await service.resume(USER, rule.id_recurring_rule)
    assert resumed.last_processed_occurrence_date is None


@pytest.mark.asyncio
async def test_goal_accrual_resumed_skips_occurrences_due_while_suspended():
    service = make_service()
    rule = await service.create_goal_accrual(
        USER,
        id_goal=7,
        id_category=10,
        name="Viaggio",
        amount=Decimal("100.00"),
        frequency="monthly",
        first_occurrence_date=date(2026, 8, 1),
        end_date=date(2027, 8, 1),
    )
    rule.last_processed_occurrence_date = date(2026, 8, 1)
    rule.status = "suspended"
    resumed = await service.update_goal_accrual(USER, 7, status="active")
    assert resumed.status == "active"
    assert resumed.last_processed_occurrence_date == date(2026, 11, 1)


@pytest.mark.asyncio
async def test_invalid_state_transitions_are_rejected():
    service = make_service()
    rule = await service.create(USER, valid_data())
    with pytest.raises(ConflictError):
        await service.resume(USER, rule.id_recurring_rule)  # already active
    await service.suspend(USER, rule.id_recurring_rule)
    with pytest.raises(ConflictError):
        await service.suspend(USER, rule.id_recurring_rule)  # already suspended


@pytest.mark.asyncio
async def test_terminated_rule_cannot_be_updated():
    service = make_service()
    rule = await service.create(USER, valid_data())
    rule.status = "terminated"
    with pytest.raises(ConflictError):
        await service.update(USER, rule.id_recurring_rule, RecurringRuleUpdate(name="Altro"))


@pytest.mark.asyncio
async def test_delete_removes_rule():
    service = make_service()
    rule = await service.create(USER, valid_data())
    await service.delete(USER, rule.id_recurring_rule)
    with pytest.raises(NotFoundError):
        await service.get(USER, rule.id_recurring_rule)
