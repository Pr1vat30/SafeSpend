"""AlertDAO on PostgreSQL: the planned expenses of the impending-expense alert (RF_CG_3 b)."""

from datetime import date
from decimal import Decimal

from sqlalchemy import text

from app.dao.alert.alert_dao import AlertDAO

DAY = date(2026, 12, 10)


async def add_planned(
    db_session, user, category, name, description, planned_date, status="planned"
):
    await db_session.execute(
        text(
            "INSERT INTO planned_transaction (id_user, id_category, name, type, amount,"
            " planned_date, description, status)"
            " VALUES (:u, :c, :n, 'expense', 90, :d, :desc, :s)"
        ),
        {"u": user, "c": category, "n": name, "d": planned_date, "desc": description, "s": status},
    )


async def test_planned_expenses_are_named_by_their_name(db_session, user_id, default_ids):
    category = default_ids[("Abbigliamento", "expense")]
    await add_planned(
        db_session, user_id, category, "Scarpe", "Da spostare dopo lo stipendio", date(2026, 12, 11)
    )
    await add_planned(db_session, user_id, category, "Giacca", None, date(2026, 12, 12))
    await add_planned(db_session, user_id, category, "Fuori periodo", None, date(2027, 1, 30))
    await add_planned(
        db_session, user_id, category, "Annullata", None, date(2026, 12, 11), "cancelled"
    )

    rows = await AlertDAO(db_session).find_planned_expenses(user_id, DAY, date(2026, 12, 13))

    found = sorted((r.name, r.amount, r.planned_date) for r in rows)
    assert found == [
        ("Giacca", Decimal("90.00"), date(2026, 12, 12)),
        ("Scarpe", Decimal("90.00"), date(2026, 12, 11)),
    ]
