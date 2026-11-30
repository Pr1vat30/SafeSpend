"""Database tests of the calendar (RF_CG_1) on the PostgreSQL of `database/schema.sql`: the
calendar reads rules, planned movements and categories through the real DAOs of SS3.

Each test runs in a transaction that is rolled back, so the database is left unchanged. Without a
reachable database the tests are skipped locally, and fail in the CI (where `CI` is set). The
Cash Flow Engine reads from its own snapshot, which cannot see the uncommitted rows of the test,
so it is replaced by a stub (its queries are tested by the cashflow module).

Category Partition specification (RNF_OP_1) of `CalendarService.get_month` on the database
(financial profile with a 60-day horizon from 30 November 2026, so all of December is inside):

Environment (rows in the database)
  rule status         active | suspended [single] | terminated [single]
  rule period         inside | starts on the last day | ends on the first day | starts later
                      | already ended
  rule type           income | expense | saving
  planned status      planned | pending_confirmation | recorded | cancelled [single]
  planned date        first day | inside | last day | before | after the month
  category            default | custom of the user
  owner               requested user | another user (RNF_SE_3)
  horizon             60 days (all December) | 30 days (ends on 29 December)

Test frames
  TF01 rules: every status, period and type     TF02 planned: every status and date
  TF03 owner: only the requested user           TF04 category names, default and custom
  TF05 horizon of 30 days in the profile: days after 29 December are empty
"""

import os
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.config.settings import settings
from app.dao.planned_transaction.planned_transaction_dao import PlannedTransactionDAO
from app.dao.profile.profile_dao import FinancialProfileDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.service.calendar.calendar_service import CalendarService
from tests.calendar.fakes import FakeCashFlow

AS_OF = date(2026, 11, 30)


@pytest.fixture
async def db():
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        connection = await engine.connect()
    except Exception as exc:
        await engine.dispose()
        if os.environ.get("CI"):
            raise
        pytest.skip(f"Database not reachable: {exc}")

    transaction = await connection.begin()
    session = AsyncSession(bind=connection)
    try:
        yield session
    finally:
        await session.close()
        await transaction.rollback()
        await connection.close()
        await engine.dispose()


async def insert(db: AsyncSession, sql: str, **values) -> int:
    return (await db.execute(text(sql), values)).scalar_one()


@pytest.fixture
async def user(db) -> dict[str, int]:
    """A new user with a category and a 60-day horizon; returns their ids."""
    user_id = await insert(
        db,
        "INSERT INTO _user (name, surname, email, password, privacy_accepted_at,"
        " disclaimer_accepted_at) VALUES ('Gilberto', 'Test', 'calendar.dao@test.local', 'x',"
        " now(), now()) RETURNING id_user",
    )
    category_id = await insert(
        db,
        "INSERT INTO category (id_user, name, type) VALUES (:user, 'Salute e Fitness', 'both')"
        " RETURNING id_category",
        user=user_id,
    )
    # 60-day horizon from AS_OF (30 November): the whole of December is in the calendar.
    await db.execute(
        text("INSERT INTO financial_profile (id_user, horizon_days) VALUES (:user, 60)"),
        {"user": user_id},
    )
    return {"user": user_id, "category": category_id}


async def add_rule(db, user, name, *, type="expense", status="active", first, end=None) -> int:
    return await insert(
        db,
        "INSERT INTO recurring_rule (id_user, id_category, name, type, amount, frequency,"
        " first_occurrence_date, end_date, status) VALUES (:user, :category, :name, :type, 50,"
        " 'monthly', :first, :end, :status) RETURNING id_recurring_rule",
        user=user["user"],
        category=user["category"],
        name=name,
        type=type,
        first=first,
        end=end,
        status=status,
    )


async def add_planned(db, user, name, *, planned_date, status="planned", type="expense") -> int:
    return await insert(
        db,
        "INSERT INTO planned_transaction (id_user, id_category, name, type, amount,"
        " planned_date, status) VALUES (:user, :category, :name, :type, 150, :planned_date,"
        " :status) RETURNING id_planned_transaction",
        user=user["user"],
        category=user["category"],
        name=name,
        type=type,
        planned_date=planned_date,
        status=status,
    )


async def december(db: AsyncSession, user_id: int):
    service = CalendarService(
        RecurringRuleDAO(db),
        PlannedTransactionDAO(db),
        CategoryDAO(db),
        FinancialProfileDAO(db),
        FakeCashFlow(),
    )
    return await service.get_month(user_id, 2026, 12, as_of=AS_OF)


def names(calendar) -> list[str]:
    return sorted(e.name for d in calendar.days for e in d.entries)


async def test_tf01_only_the_active_rules_of_the_month_are_shown(db, user):
    await add_rule(db, user, "Palestra", first=date(2026, 11, 10))
    await add_rule(db, user, "Stipendio", type="income", first=date(2026, 10, 27))
    await add_rule(db, user, "Inizia a fine mese", first=date(2026, 12, 31))
    await add_rule(db, user, "Finisce a inizio mese", first=date(2026, 1, 1), end=date(2026, 12, 1))
    await add_rule(db, user, "Accantonamento", type="saving", first=date(2026, 11, 1))
    # Left out: suspended, terminated, starts later, already ended.
    await add_rule(db, user, "Sospesa", status="suspended", first=date(2026, 11, 1))
    await add_rule(db, user, "Terminata", status="terminated", first=date(2026, 11, 1))
    await add_rule(db, user, "Inizia a gennaio", first=date(2027, 1, 1))
    await add_rule(db, user, "Finita a novembre", first=date(2026, 1, 1), end=date(2026, 11, 30))

    calendar = await december(db, user["user"])

    assert names(calendar) == [
        "Accantonamento",
        "Finisce a inizio mese",
        "Inizia a fine mese",
        "Palestra",
        "Stipendio",
    ]
    day_10 = next(d for d in calendar.days if d.date == date(2026, 12, 10))
    (gym,) = day_10.entries
    assert gym.amount == Decimal("50.00")
    assert gym.frequency == "monthly"


async def test_tf02_planned_movements_of_the_month_except_cancelled(db, user):
    await add_planned(db, user, "Dentista", planned_date=date(2026, 12, 20))
    await add_planned(db, user, "Primo del mese", planned_date=date(2026, 12, 1))
    await add_planned(db, user, "Ultimo del mese", planned_date=date(2026, 12, 31))
    await add_planned(
        db,
        user,
        "Rimborso da confermare",
        type="income",
        status="pending_confirmation",
        planned_date=date(2026, 12, 10),
    )
    await add_planned(db, user, "Registrata", status="recorded", planned_date=date(2026, 12, 3))
    # Left out: cancelled, outside the month.
    await add_planned(db, user, "Annullata", status="cancelled", planned_date=date(2026, 12, 4))
    await add_planned(db, user, "Novembre", planned_date=date(2026, 11, 30))
    await add_planned(db, user, "Gennaio", planned_date=date(2027, 1, 1))

    calendar = await december(db, user["user"])

    assert names(calendar) == [
        "Dentista",
        "Primo del mese",
        "Registrata",
        "Rimborso da confermare",
        "Ultimo del mese",
    ]
    day_20 = next(d for d in calendar.days if d.date == date(2026, 12, 20))
    assert day_20.total_expense == Decimal("150.00")


async def test_tf03_only_the_movements_of_the_requested_user(db, user):
    await add_rule(db, user, "Palestra", first=date(2026, 11, 10))
    await add_planned(db, user, "Dentista", planned_date=date(2026, 12, 20))
    other_id = await insert(
        db,
        "INSERT INTO _user (name, surname, email, password, privacy_accepted_at,"
        " disclaimer_accepted_at) VALUES ('Altro', 'Utente', 'calendar.other@test.local', 'x',"
        " now(), now()) RETURNING id_user",
    )
    other = {"user": other_id, "category": user["category"]}
    await add_rule(db, other, "Affitto di un altro", first=date(2026, 11, 1))
    await add_planned(db, other, "Spesa di un altro", planned_date=date(2026, 12, 5))

    assert names(await december(db, user["user"])) == ["Dentista", "Palestra"]


async def test_tf04_entries_carry_the_name_of_default_and_custom_categories(db, user):
    default_id = await insert(
        db, "SELECT id_category FROM category WHERE id_user IS NULL ORDER BY id_category LIMIT 1"
    )
    default_name = await insert(
        db, "SELECT name FROM category WHERE id_category = :id", id=default_id
    )
    await add_rule(db, user, "Palestra", first=date(2026, 11, 10))
    await add_rule(
        db, {**user, "category": default_id}, "Con categoria di sistema", first=date(2026, 11, 10)
    )

    calendar = await december(db, user["user"])

    (day_10,) = calendar.days
    assert {e.name: e.category_name for e in day_10.entries} == {
        "Con categoria di sistema": default_name,
        "Palestra": "Salute e Fitness",
    }


async def test_tf05_the_horizon_of_the_profile_limits_the_month(db, user):
    await db.execute(
        text("UPDATE financial_profile SET horizon_days = 30 WHERE id_user = :user"),
        {"user": user["user"]},
    )
    await add_planned(db, user, "Ultimo giorno dell'orizzonte", planned_date=date(2026, 12, 29))
    await add_planned(db, user, "Oltre l'orizzonte", planned_date=date(2026, 12, 30))
    await add_rule(db, user, "Il 31", first=date(2026, 10, 31))

    calendar = await december(db, user["user"])

    assert calendar.horizon_end == date(2026, 12, 29)
    assert names(calendar) == ["Ultimo giorno dell'orizzonte"]
