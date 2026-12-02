"""Demo data (T-04): two example users built on the RAD scenarios, for the demo and manual tests.

Run via (after init_db):
    uv run python -m app.core.seed

- Chiara (SC_RF_CG_3, SC_RF_CF_6): a salary, an insurance and a shoe purchase close in time, so
  the dashboard shows a risk alert (RF_CG_3 a/b) as soon as the Scheduler runs.
- Marco (SC_RF_CF_4): a student with a small budget. Registering a 45 EUR expense makes the daily
  STS drop by more than 30% and triggers the STS drop alert (RF_CG_3 c).

Dates are relative to today, so the scenarios stay meaningful whenever the seed is run.
The script is idempotent: a user whose email already exists is skipped entirely, so running it
twice (or on a database with real data) never duplicates or overwrites anything and never deletes.
Both accounts use the password in DEMO_PASSWORD. They are demo accounts: never use them in
production.
"""

import asyncio
import sys
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import asyncpg
from sqlalchemy.engine import make_url

from app.config.settings import settings
from app.service.profile.security import hash_password

DEMO_PASSWORD = "SafeSpend2026"


@dataclass(frozen=True)
class Tx:
    days_ago: int
    category: str
    type: str  # income | expense
    amount: str
    description: str


@dataclass(frozen=True)
class Rule:
    name: str
    category: str
    type: str  # income | expense
    amount: str
    frequency: str  # weekly | monthly | yearly
    first_in_days: int  # first occurrence, relative to today (may be negative)


@dataclass(frozen=True)
class Planned:
    name: str
    category: str
    type: str  # income | expense
    amount: str
    in_days: int
    description: str | None = None


@dataclass(frozen=True)
class DemoUser:
    name: str
    surname: str
    email: str
    safety_buffer: str
    horizon_days: int
    variable_expenses: str
    transactions: list[Tx] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    planned: list[Planned] = field(default_factory=list)


DEMO_USERS = [
    DemoUser(
        name="Chiara",
        surname="Demo",
        email="chiara.demo@safespend.test",
        safety_buffer="200.00",
        horizon_days=30,
        variable_expenses="10.00",
        transactions=[
            Tx(24, "Stipendio", "income", "1500.00", "Stipendio del mese scorso"),
            Tx(22, "Casa", "expense", "650.00", "Affitto"),
            Tx(15, "Alimentari", "expense", "85.40", "Spesa settimanale"),
            Tx(9, "Trasporti", "expense", "40.00", "Abbonamento bus"),
            Tx(6, "Alimentari", "expense", "62.30", "Spesa settimanale"),
            Tx(3, "Svago", "expense", "25.00", "Cinema"),
            Tx(1, "Svago", "expense", "70.00", "Cena fuori"),
        ],
        rules=[
            Rule("Stipendio", "Stipendio", "income", "1500.00", "monthly", 6),
            Rule("Affitto", "Casa", "expense", "650.00", "monthly", 8),
            Rule("Abbonamento musica", "Svago", "expense", "10.99", "monthly", 12),
        ],
        planned=[
            Planned("Assicurazione auto", "Trasporti", "expense", "480.00", 2, "Rinnovo annuale"),
            Planned(
                "Scarpe", "Abbigliamento", "expense", "90.00", 1, "Da spostare dopo lo stipendio"
            ),
            Planned("Dentista", "Salute", "expense", "300.00", 20, "Cura già prenotata"),
        ],
    ),
    DemoUser(
        name="Marco",
        surname="Demo",
        email="marco.demo@safespend.test",
        safety_buffer="50.00",
        horizon_days=30,
        variable_expenses="8.00",
        transactions=[
            Tx(11, "Stipendio", "income", "650.00", "Assegno del mese"),
            Tx(11, "Casa", "expense", "250.00", "Affitto"),
            Tx(8, "Alimentari", "expense", "55.00", "Spesa"),
            Tx(5, "Alimentari", "expense", "35.00", "Spesa"),
        ],
        rules=[
            Rule("Assegno mensile", "Stipendio", "income", "650.00", "monthly", 19),
            Rule("Affitto", "Casa", "expense", "250.00", "monthly", 19),
        ],
        planned=[],
    ),
]


async def _category_ids(conn: asyncpg.Connection) -> dict[tuple[str, str], int]:
    rows = await conn.fetch(
        "SELECT id_category, name, type FROM category WHERE id_user IS NULL AND is_default"
    )
    return {(r["name"], r["type"]): r["id_category"] for r in rows}


async def _seed_user(
    conn: asyncpg.Connection, user: DemoUser, cats: dict[tuple[str, str], int], today: date
) -> bool:
    """Insert one demo user with its data. Returns False if the email already exists."""
    now = datetime.now(UTC)
    async with conn.transaction():
        user_id = await conn.fetchval(
            """
            INSERT INTO _user (name, surname, email, password, privacy_accepted_at,
                               disclaimer_accepted_at)
            VALUES ($1, $2, $3, $4, $5, $5)
            ON CONFLICT (email) DO NOTHING
            RETURNING id_user
            """,
            user.name,
            user.surname,
            user.email,
            hash_password(DEMO_PASSWORD),
            now,
        )
        if user_id is None:
            return False

        await conn.execute(
            """
            INSERT INTO financial_profile (id_user, safety_buffer, horizon_days,
                                           estimated_variable_expenses)
            VALUES ($1, $2, $3, $4)
            """,
            user_id,
            Decimal(user.safety_buffer),
            user.horizon_days,
            Decimal(user.variable_expenses),
        )

        for t in user.transactions:
            await conn.execute(
                """
                INSERT INTO "transaction" (id_user, id_category, description, type, amount,
                                           transaction_date, origin)
                VALUES ($1, $2, $3, $4, $5, $6, 'manual')
                """,
                user_id,
                cats[(t.category, t.type)],
                t.description,
                t.type,
                Decimal(t.amount),
                today - timedelta(days=t.days_ago),
            )

        for r in user.rules:
            await conn.execute(
                """
                INSERT INTO recurring_rule (id_user, id_category, name, type, amount, frequency,
                                            first_occurrence_date)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                user_id,
                cats[(r.category, r.type)],
                r.name,
                r.type,
                Decimal(r.amount),
                r.frequency,
                today + timedelta(days=r.first_in_days),
            )

        for p in user.planned:
            await conn.execute(
                """
                INSERT INTO planned_transaction (id_user, id_category, name, type, amount,
                                                 planned_date, description)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                user_id,
                cats[(p.category, p.type)],
                p.name,
                p.type,
                Decimal(p.amount),
                today + timedelta(days=p.in_days),
                p.description,
            )
    return True


async def seed() -> None:
    url = make_url(settings.DATABASE_URL)
    conn = await asyncpg.connect(
        user=url.username or "postgres",
        password=url.password or "",
        host=url.host or "localhost",
        port=url.port or 5432,
        database=url.database or "safespend",
        timeout=10,
    )
    try:
        cats = await _category_ids(conn)
        if not cats:
            print("Default categories not found: run `uv run python -m app.core.init_db` first.")
            sys.exit(1)
        today = date.today()
        for user in DEMO_USERS:
            created = await _seed_user(conn, user, cats, today)
            print(f"{user.email}: {'created' if created else 'already present, skipped'}")
        print(f"Demo password: {DEMO_PASSWORD}")
    finally:
        await conn.close()


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
