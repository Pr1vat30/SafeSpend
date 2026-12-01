"""Fixtures of the simulation tests: they reuse the profile ones (database, client, user)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from tests.profile.conftest import api, engine, sql, user  # noqa: F401  (pytest fixtures)


@pytest.fixture
def finances(sql):  # noqa: F811
    """Prepares the financial data of a user directly in the database."""

    async def setup(
        id_user: int,
        *,
        balance: str,
        buffer: str,
        on: date,
        horizon: int = 30,
    ) -> int:
        """Balance reconciled on `on`, Safety Buffer, horizon; returns an expense category."""
        await sql(
            "UPDATE financial_profile SET safety_buffer = :buffer, horizon_days = :horizon "
            "WHERE id_user = :id",
            buffer=Decimal(buffer),
            horizon=horizon,
            id=id_user,
        )
        await sql(
            "INSERT INTO balance_snapshot (id_user, real_balance, calculated_balance, "
            "reconciliation_date) VALUES (:id, :balance, :balance, :on)",
            id=id_user,
            balance=Decimal(balance),
            on=on,
        )
        rows = await sql(
            "INSERT INTO category (id_user, name, type) VALUES (:id, 'Abbigliamento', 'expense') "
            "RETURNING id_category",
            id=id_user,
        )
        return rows[0][0]

    return setup


@pytest.fixture
def monthly_income(sql):  # noqa: F811
    async def add(id_user: int, id_category: int, amount: str, first: date) -> None:
        await sql(
            "INSERT INTO recurring_rule (id_user, id_category, name, type, amount, frequency, "
            "first_occurrence_date) VALUES (:id, :cat, 'Stipendio', 'income', :amount, "
            "'monthly', :first)",
            id=id_user,
            cat=id_category,
            amount=Decimal(amount),
            first=first,
        )

    return add


def day(offset: int, start: date | None = None) -> date:
    from app.api.controller.simulation.simulation_controller import today_rome

    return (start or today_rome()) + timedelta(days=offset)
