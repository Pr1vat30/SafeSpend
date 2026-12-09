from datetime import UTC, date, datetime
from decimal import Decimal
from typing import NamedTuple

import pytest
from sqlalchemy import text

from app.dao.cashflow.cashflow_dao import CashFlowDAO, PlannedMovement
from tests.transaction import conftest as transaction_fixtures

db_session = transaction_fixtures.db_session
default_ids = transaction_fixtures.default_ids
make_user = transaction_fixtures.make_user


class Snapshot(NamedTuple):
    day: int
    balance: int
    hour: int = 9
    owner: str = "U"


class Movement(NamedTuple):
    day: int
    kind: str
    amount: int
    owner: str = "U"


class Planned(NamedTuple):
    name: str
    day: int
    kind: str = "expense"
    amount: int = 10
    status: str = "planned"
    owner: str = "U"


BASE = Snapshot(10, 100)
BALANCE_CASES = [
    pytest.param([Snapshot(10, 300, owner="V")], [], None, id="TC_1.1.1"),
    pytest.param([Snapshot(13, 250)], [], None, id="TC_1.1.2"),
    pytest.param([Snapshot(12, 100)], [Movement(12, "income", 25)], 100, id="TC_1.1.3"),
    pytest.param(
        [
            Snapshot(9, 80),
            BASE,
            Snapshot(10, 110, 10),
            Snapshot(10, 120, 10),
            Snapshot(13, 500),
            Snapshot(12, 900, owner="V"),
        ],
        [],
        120,
        id="TC_1.1.4",
    ),
    pytest.param([BASE], [], 100, id="TC_1.1.5"),
    pytest.param(
        [BASE],
        [
            Movement(9, "income", 5),
            Movement(10, "income", 10),
            Movement(13, "income", 20),
            Movement(11, "income", 40, "V"),
        ],
        100,
        id="TC_1.1.6",
    ),
    pytest.param(
        [BASE], [Movement(11, "income", 30), Movement(12, "expense", 12)], 118, id="TC_1.1.7"
    ),
    pytest.param([BASE], [Movement(11, "income", 25)], 125, id="TC_1.1.8"),
    pytest.param([BASE], [Movement(11, "expense", 15)], 85, id="TC_1.1.9"),
    pytest.param([BASE], [Movement(11, "adjustment", 8)], 108, id="TC_1.1.10"),
    pytest.param([BASE], [Movement(11, "adjustment", -8)], 92, id="TC_1.1.11"),
    pytest.param([BASE], [Movement(12, "income", 25)], 125, id="TC_1.1.12"),
    pytest.param([BASE], [Movement(12, "expense", 15)], 85, id="TC_1.1.13"),
    pytest.param([BASE], [Movement(12, "adjustment", 8)], 108, id="TC_1.1.14"),
    pytest.param([BASE], [Movement(12, "adjustment", -8)], 92, id="TC_1.1.15"),
]

PLANNED_CASES = [
    pytest.param(False, 11, 13, [Planned("Bus", 12, owner="V")], [], id="TC_1.5.1"),
    pytest.param(True, 11, 13, [], [], id="TC_1.5.2"),
    pytest.param(True, 11, 13, [Planned("Bus", 12, owner="V")], [], id="TC_1.5.3"),
    pytest.param(
        True,
        11,
        13,
        [
            Planned("Libro", 13, amount=15),
            Planned("Bus", 11, amount=3),
            Planned("Rimborso", 11, "income", 80),
            Planned("Pane", 12, amount=2),
            Planned("Prima", 10),
            Planned("Dopo", 14),
            Planned("Altrui", 11, owner="V"),
        ],
        ["Bus", "Rimborso", "Pane", "Libro"],
        id="TC_1.5.4",
    ),
    pytest.param(
        True,
        11,
        13,
        [
            Planned("Ieri", 10, "income", 40, "pending_confirmation"),
            Planned("Oggi", 11, "income", 80, "pending_confirmation"),
            Planned("Domani", 12, "income", 120, "pending_confirmation"),
            Planned("Fine", 13, "income", 60, "pending_confirmation"),
        ],
        ["Oggi"],
        id="TC_1.5.5",
    ),
    pytest.param(
        True,
        11,
        13,
        [
            Planned("Registrata", 11, "income", status="recorded"),
            Planned("Annullata", 12, status="cancelled"),
            Planned("Affitto", 12, amount=350),
        ],
        ["Affitto"],
        id="TC_1.5.6",
    ),
    pytest.param(
        True,
        12,
        12,
        [Planned("Prima", 11), Planned("Oggi", 12), Planned("Dopo", 13)],
        ["Oggi"],
        id="TC_1.5.7",
    ),
    pytest.param(
        True,
        13,
        11,
        [Planned("Inizio", 13), Planned("Centro", 12), Planned("Fine", 11)],
        [],
        id="TC_1.5.8",
    ),
]


def november(day):
    return date(2026, 11, day)


class TestCashFlowDAO:
    @pytest.mark.parametrize("snapshots, movements, expected", BALANCE_CASES)
    async def test_get_starting_balance(
        self, db_session, make_user, default_ids, snapshots, movements, expected
    ):
        users = {"U": await make_user(), "V": await make_user()}
        categories = {
            "income": default_ids["Stipendio", "income"],
            "expense": default_ids["Altro", "expense"],
            "adjustment": None,
        }
        for snapshot in snapshots:
            await db_session.execute(
                text("""
                    INSERT INTO balance_snapshot
                        (id_user, real_balance, calculated_balance, reconciliation_date, created_at)
                    VALUES (:owner, :balance, :balance, :day, :created)
                """),
                {
                    "owner": users[snapshot.owner],
                    "balance": Decimal(snapshot.balance),
                    "day": november(snapshot.day),
                    "created": datetime(2026, 11, snapshot.day, snapshot.hour, tzinfo=UTC),
                },
            )
        for movement in movements:
            await db_session.execute(
                text("""
                    INSERT INTO "transaction"
                        (id_user, transaction_date, type, amount, origin, id_category)
                    VALUES (:owner, :day, :kind, :amount, :origin, :category)
                """),
                {
                    "owner": users[movement.owner],
                    "day": november(movement.day),
                    "kind": movement.kind,
                    "amount": Decimal(movement.amount),
                    "origin": "reconciliation" if movement.kind == "adjustment" else "manual",
                    "category": categories[movement.kind],
                },
            )

        actual = await CashFlowDAO(db_session).get_starting_balance(users["U"], november(12))
        if expected is None:
            assert actual is None
        else:
            assert isinstance(actual, Decimal)
            assert actual == Decimal(expected)

    @pytest.mark.parametrize("exists, start, end, rows, expected_names", PLANNED_CASES)
    async def test_get_planned_transactions(
        self, db_session, make_user, default_ids, exists, start, end, rows, expected_names
    ):
        users = {"V": await make_user()}
        if exists:
            users["U"] = await make_user()
        else:
            users["U"] = -1
            existing = await db_session.scalar(text("SELECT id_user FROM _user WHERE id_user = -1"))
            assert existing is None

        categories = {
            "income": default_ids["Stipendio", "income"],
            "expense": default_ids["Altro", "expense"],
        }
        inserted = {}
        for row in rows:
            day = november(row.day)
            amount = Decimal(row.amount)
            row_id = await db_session.scalar(
                text("""
                    INSERT INTO planned_transaction
                        (id_user, id_category, name, planned_date, type, status, amount)
                    VALUES (:owner, :category, :name, :day, :kind, :status, :amount)
                    RETURNING id_planned_transaction
                """),
                {
                    "owner": users[row.owner],
                    "category": categories[row.kind],
                    "name": row.name,
                    "day": day,
                    "kind": row.kind,
                    "status": row.status,
                    "amount": amount,
                },
            )
            inserted[row.name] = PlannedMovement(row_id, row.name, row.kind, amount, day)

        actual = await CashFlowDAO(db_session).get_planned_transactions(
            users["U"], november(start), november(end)
        )
        assert actual == [inserted[name] for name in expected_names]
