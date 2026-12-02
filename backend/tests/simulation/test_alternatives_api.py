"""API tests of the Alternative Simulator (UC_RF_PRE_3, RF_PRE_3, RF_CF_6, RNF_AF_1).

The data follow the scenario SC_RF_PRE_3 (Gilberto buys a 900 € laptop), without variable
expenses so the numbers can be checked by hand: balance 1500 €, Safety Buffer 300 €, rent 650 €
in 5 days, salary 1400 € in 17 days.
"""

from decimal import Decimal

from app.service.scheduler.occurrences import add_months
from tests.simulation.conftest import day

ALTERNATIVES = "/api/v1/simulation/alternatives"
APPLY = "/api/v1/simulation/alternatives/apply"


async def gilberto(sql, finances, monthly_income, id_user: int) -> int:
    category = await finances(id_user, balance="1500", buffer="300", on=day(0))
    await monthly_income(id_user, category, "1400", day(17))
    await sql(
        "INSERT INTO recurring_rule (id_user, id_category, name, type, amount, frequency, "
        "first_occurrence_date) VALUES (:u, :c, 'Affitto', 'expense', 650, 'monthly', :d)",
        u=id_user,
        c=category,
        d=day(5),
    )
    return category


def body(category: int, **overrides) -> dict:
    data = {
        "amount": "900",
        "expense_date": day(0).isoformat(),
        "id_category": category,
        "postpone_to_next_income": True,
        "installments": 3,
        "taeg": "0",
    }
    data.update(overrides)
    return data


async def test_scenario_sc_rf_pre_3(api, user, sql, finances, monthly_income):
    category = await gilberto(sql, finances, monthly_income, user["id"])

    response = await api.post(ALTERNATIVES, json=body(category), headers=user["headers"])

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    options = {o["mode"]: o for o in data["options"]}
    assert (options["immediate"]["risk_level"], options["immediate"]["minimum_balance"]) == (
        "Critico",
        "-50.00",
    )
    assert options["postponed"]["payment_date"] == day(17).isoformat()
    assert (options["postponed"]["risk_level"], options["postponed"]["minimum_balance"]) == (
        "Sostenibile",
        "700.00",  # all modes run up to the last installment: rent again on day 35
    )
    installments = options["installments"]
    assert (installments["risk_level"], installments["minimum_balance"]) == (
        "Sostenibile",
        "550.00",
    )
    assert (installments["installment_amount"], installments["total_cost"]) == ("300.00", "900.00")
    assert installments["active_installments_in_month"] == "0.00"
    assert data["best_mode"] == "postponed"
    assert "non consulenza finanziaria" in data["disclaimer"]
    # RNF_AF_1: the comparison saves nothing
    assert await sql("SELECT 1 FROM planned_transaction WHERE id_user = :u", u=user["id"]) == []


async def test_only_the_requested_modes_are_compared(api, user, sql, finances, monthly_income):
    category = await gilberto(sql, finances, monthly_income, user["id"])
    only_immediate = body(category, postpone_to_next_income=False, installments=None, taeg=None)

    response = await api.post(ALTERNATIVES, json=only_immediate, headers=user["headers"])

    assert [o["mode"] for o in response.json()["data"]["options"]] == ["immediate"]


async def test_installments_with_interest_cost_more(api, user, sql, finances, monthly_income):
    category = await gilberto(sql, finances, monthly_income, user["id"])

    response = await api.post(ALTERNATIVES, json=body(category, taeg="12"), headers=user["headers"])

    option = {o["mode"]: o for o in response.json()["data"]["options"]}["installments"]
    assert Decimal(option["total_cost"]) > Decimal("900")
    assert Decimal(option["installment_amount"]) > Decimal("300")


async def test_apply_postponed_saves_a_planned_expense(api, user, sql, finances, monthly_income):
    category = await gilberto(sql, finances, monthly_income, user["id"])
    chosen = {**body(category), "mode": "postponed", "name": "Portatile"}

    response = await api.post(APPLY, json=chosen, headers=user["headers"])

    assert response.status_code == 201, response.text
    rows = await sql(
        "SELECT name, amount, planned_date, origin, type FROM planned_transaction "
        "WHERE id_user = :u",
        u=user["id"],
    )
    assert [(r.name, str(r.amount), r.planned_date, r.origin, r.type) for r in rows] == [
        ("Portatile", "900.00", day(17), "alternative_simulator", "expense")
    ]


async def test_apply_installments_saves_a_plan_with_end_date(
    api, user, sql, finances, monthly_income
):
    category = await gilberto(sql, finances, monthly_income, user["id"])
    chosen = {**body(category), "mode": "installments", "name": "Portatile"}

    response = await api.post(APPLY, json=chosen, headers=user["headers"])

    assert response.status_code == 201, response.text
    rows = await sql(
        "SELECT amount, frequency, first_occurrence_date, end_date, is_installment, type "
        "FROM recurring_rule WHERE id_user = :u AND is_installment",
        u=user["id"],
    )
    assert [(str(r.amount), r.frequency, r.first_occurrence_date, r.end_date) for r in rows] == [
        ("300.00", "monthly", day(0), add_months(day(0), 2))
    ]

    # The plan now counts among the installments already active in the month
    again = await api.post(ALTERNATIVES, json=body(category), headers=user["headers"])
    immediate = {o["mode"]: o for o in again.json()["data"]["options"]}["immediate"]
    assert immediate["active_installments_in_month"] == "300.00"


async def test_invalid_parameters(api, user, sql, finances, monthly_income):
    category = await gilberto(sql, finances, monthly_income, user["id"])
    invalid = [
        {"installments": 25},
        {"installments": 1},
        {"taeg": "-1"},
        {"taeg": None},
        {"postpone_to_next_income": False, "postponed_date": day(0).isoformat()},
        {"postponed_date": day(30).isoformat()},  # together with the next income
    ]
    for overrides in invalid:
        response = await api.post(
            ALTERNATIVES, json=body(category, **overrides), headers=user["headers"]
        )
        assert response.status_code == 422, overrides


async def test_next_income_needed_to_postpone(api, user, finances):
    category = await finances(user["id"], balance="1500", buffer="300", on=day(0))

    response = await api.post(ALTERNATIVES, json=body(category), headers=user["headers"])

    assert response.status_code == 422


async def test_initial_balance_required(api, user, sql):
    rows = await sql("SELECT id_category FROM category WHERE is_default AND type = 'expense'")

    response = await api.post(ALTERNATIVES, json=body(rows[0][0]), headers=user["headers"])

    assert response.status_code == 409
