"""API tests of the income/expense calendar (RF_CG_1): GET /api/v1/calendar?month=YYYY-MM.

The SS3 DAOs and the Cash Flow Engine are replaced by stubs, the authenticated user by a fixed
one and "today" (Europe/Rome) by 30 November 2026.

Category Partition specification (RNF_OP_1) of the route:

Parameters
  token           missing [error] | valid
  month           valid YYYY-MM | minimum 1000-01 | maximum 9999-12 | missing [error]
                  | month 00 or 13 [error] | one-digit month [error] | year 0000 [error]
                  | not a date [error] | full date [error]

Test frames
  TF01 token missing [error]        TF02 valid month, data of the authenticated user only
  TF03 month boundaries accepted    TF04 invalid month [error]   TF05 month missing [error]
  TF06 the expected balance is computed from today in Europe/Rome (RNF_AF_6)
"""

from datetime import UTC, date, datetime

import pytest

from app.api.controller.calendar import calendar_controller
from app.api.controller.calendar.calendar_controller import get_calendar_service
from app.api.controller.profile.dependencies import get_current_user
from app.main import app
from app.models.profile.profile_model import User
from tests.calendar.fakes import Stubs, balances, planned, rule

TODAY = date(2026, 11, 30)


@pytest.fixture
def stubs(monkeypatch):
    stubs = Stubs(
        rules=[rule(id_recurring_rule=7)],
        planned=[planned(id_planned_transaction=4)],
        daily_balances=balances(TODAY, "1000.00", "950.00", "940.00"),
    )
    app.dependency_overrides[get_calendar_service] = lambda: stubs.service
    monkeypatch.setattr(calendar_controller, "today_rome", lambda: TODAY)
    return stubs


@pytest.fixture
def logged_in():
    app.dependency_overrides[get_current_user] = lambda: User(id_user=42)


async def test_tf01_get_calendar_requires_authentication(client, stubs):
    response = await client.get("/api/v1/calendar", params={"month": "2026-12"})

    assert response.status_code == 401
    assert response.json()["success"] is False
    assert not stubs.read_anything


async def test_tf02_get_calendar_returns_the_month_of_the_authenticated_user(
    client, stubs, logged_in
):
    response = await client.get("/api/v1/calendar", params={"month": "2026-12"})

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"] == {
        "month": "2026-12",
        "horizon_start": "2026-11-30",
        "horizon_end": "2027-01-28",
        "total_income": "0.00",
        "total_expense": "200.00",
        "total_saving": "0.00",
        "days": [
            {
                "date": "2026-12-10",
                "total_income": "0.00",
                "total_expense": "50.00",
                "total_saving": "0.00",
                "entries": [
                    {
                        "source": "recurring",
                        "source_id": 7,
                        "name": "Palestra",
                        "type": "expense",
                        "amount": "50.00",
                        "id_category": 3,
                        "category_name": "Salute e Fitness",
                        "frequency": "monthly",
                        "is_installment": False,
                    }
                ],
            },
            {
                "date": "2026-12-20",
                "total_income": "0.00",
                "total_expense": "150.00",
                "total_saving": "0.00",
                "entries": [
                    {
                        "source": "planned",
                        "source_id": 4,
                        "name": "Dentista",
                        "type": "expense",
                        "amount": "150.00",
                        "id_category": 3,
                        "category_name": "Salute e Fitness",
                        "frequency": None,
                        "is_installment": False,
                    }
                ],
            },
        ],
        "daily_balances": [
            {"date": "2026-12-01", "balance": "950.00"},
            {"date": "2026-12-02", "balance": "940.00"},
        ],
        "forecast_unavailable_reason": None,
    }
    assert stubs.rules.calls == [(42, "active")]
    assert stubs.planned.calls == [(42, date(2026, 12, 1), date(2026, 12, 31))]
    assert stubs.categories.calls == [42]
    assert stubs.profiles.calls == [42]
    assert stubs.cash_flow.calls == [(42, TODAY)]


@pytest.mark.parametrize("month", ["1000-01", "9999-12"])
async def test_tf03_get_calendar_accepts_the_month_boundaries(client, stubs, logged_in, month):
    response = await client.get("/api/v1/calendar", params={"month": month})

    assert response.status_code == 200
    assert response.json()["data"]["month"] == month


@pytest.mark.parametrize(
    "month", ["2026-13", "2026-00", "2026-1", "0000-05", "dicembre", "2026-12-01"]
)
async def test_tf04_get_calendar_rejects_an_invalid_month(client, stubs, logged_in, month):
    response = await client.get("/api/v1/calendar", params={"month": month})

    assert response.status_code == 422
    assert response.json()["success"] is False
    assert not stubs.read_anything


async def test_tf05_get_calendar_requires_the_month(client, stubs, logged_in):
    response = await client.get("/api/v1/calendar")

    assert response.status_code == 422
    assert not stubs.read_anything


def test_tf06_today_is_the_date_in_europe_rome(monkeypatch):
    """At 23:30 UTC of 30 November it is already 1 December in Rome."""

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 30, 23, 30, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(calendar_controller, "datetime", FrozenDatetime)
    assert calendar_controller.today_rome() == date(2026, 12, 1)
