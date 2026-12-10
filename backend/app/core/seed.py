"""Demo data (TST-04): example users built on the RAD scenarios, for the demo and manual tests.

Run via (after init_db):
    uv run python -m app.core.seed

- Chiara (SC_RF_CG_3, SC_RF_CF_6): a salary, an insurance and a shoe purchase close in time, so
  the dashboard shows a risk alert (RF_CG_3 a/b) right after the seed.
- Marco (SC_RF_CF_4): a student with a small budget. Registering a 45 EUR expense makes the daily
  STS drop by more than 30% and triggers the STS drop alert (RF_CG_3 c).
- Gilberto (SC_RF_PRE_2, SC_RF_PRE_3, SC_RF_CF_1): fixed salary, rent before payday; simulating
  a 900 EUR laptop shows the immediate purchase as Critico and the postponed one as Sostenibile.
- Luca (SC_RF_CF_5): freelancer with irregular income: a tax payment due in 75 days, visible only
  with the 90-day horizon, and an invoice to collect as a planned income.

Every user starts from a reconciled balance (B0, RF_AUT_5), so dashboard and simulations work
right after the seed.

Alerts are ready right after the seed too (`_prepare_alerts`): for every user just created the
seed saves yesterday's daily STS, the reference of condition (c), and runs the alert checks once.
Without it a new database shows no alert until the Scheduler's next run at 00:05, and the STS drop
of Marco's scenario cannot be detected on the first day, because there is no previous value yet.
Real users are never touched: only the demo users created by this run.

Dates are relative to today, so the scenarios stay meaningful whenever the seed is run.
The script is idempotent: a user whose email already exists is skipped, so running it twice (or on
a database with real data) never duplicates or overwrites anything and never deletes. The only
exception: a demo user created by an older version of the seed without B0 gets it added.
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

from app.config.database import AsyncSessionLocal, engine
from app.config.settings import settings
from app.core.clock import today_rome
from app.dao.alert.daily_sts_dao import DailyStsDAO
from app.service.alert.alert_job import refresh_user_alerts
from app.service.alert.cashflow_projector import make_projector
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
    initial_balance: str  # B0, reconciled the day before the oldest transaction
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
        initial_balance="152.70",  # 720 € today: 150 € after shoes and insurance,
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
        variable_expenses="240.00",  # 8 € a day (SC_RF_CF_4)
        initial_balance="0.00",  # 310 € today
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
    DemoUser(
        name="Gilberto",
        surname="Demo",
        email="gilberto.demo@safespend.test",
        safety_buffer="300.00",
        horizon_days=30,
        variable_expenses="350.00",
        initial_balance="275.00",  # 1500 € today (SC_RF_PRE_3),
        transactions=[
            Tx(12, "Stipendio", "income", "1400.00", "Stipendio"),
            Tx(9, "Alimentari", "expense", "70.00", "Spesa settimanale"),
            Tx(4, "Trasporti", "expense", "45.00", "Carburante"),
            Tx(2, "Alimentari", "expense", "60.00", "Spesa settimanale"),
        ],
        rules=[
            Rule("Stipendio", "Stipendio", "income", "1400.00", "monthly", 17),
            Rule("Affitto", "Casa", "expense", "650.00", "monthly", 5),
        ],
        planned=[],
    ),
    DemoUser(
        name="Luca",
        surname="Demo",
        email="luca.demo@safespend.test",
        safety_buffer="500.00",
        horizon_days=30,
        variable_expenses="0.00",
        initial_balance="1565.00",  # 2250 € today: 650 € after the tax payment (SC_RF_CF_5)
        transactions=[
            Tx(20, "Stipendio", "income", "1200.00", "Fattura cliente incassata"),
            Tx(15, "Casa", "expense", "420.00", "Affitto studio"),
            Tx(7, "Alimentari", "expense", "95.00", "Spesa"),
        ],
        rules=[],
        planned=[
            Planned("Acconto imposte", "Altro", "expense", "1600.00", 75, "Acconto IRPEF"),
            Planned("Fattura cliente", "Stipendio", "income", "2000.00", 50, "Incasso a 60 gg"),
        ],
    ),
]


async def _category_ids(conn: asyncpg.Connection) -> dict[tuple[str, str], int]:
    rows = await conn.fetch(
        "SELECT id_category, name, type FROM category WHERE id_user IS NULL AND is_default"
    )
    return {(r["name"], r["type"]): r["id_category"] for r in rows}


async def _seed_user(
    conn: asyncpg.Connection, user: DemoUser, cats: dict[tuple[str, str], int], today: date
) -> int | None:
    """Insert one demo user with its data. Returns its id, or None if the email already exists."""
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
            return None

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

        await _insert_initial_balance(conn, user_id, user, today)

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
    return user_id


def _initial_balance_date(user: DemoUser, today: date) -> date:
    oldest = max((t.days_ago for t in user.transactions), default=0)
    return today - timedelta(days=oldest + 1)


async def _insert_initial_balance(
    conn: asyncpg.Connection, user_id: int, user: DemoUser, today: date
) -> None:
    """B0 (RF_AUT_5): first reconciliation, with no adjustment."""
    await conn.execute(
        """
        INSERT INTO balance_snapshot (id_user, real_balance, calculated_balance,
                                      reconciliation_date)
        VALUES ($1, $2, $2, $3)
        """,
        user_id,
        Decimal(user.initial_balance),
        _initial_balance_date(user, today),
    )


async def _add_missing_initial_balance(
    conn: asyncpg.Connection, user: DemoUser, today: date
) -> bool:
    """Demo users created before B0 was seeded get it now. Returns True if added."""
    user_id = await conn.fetchval(
        """
        SELECT u.id_user FROM _user u
        WHERE u.email = $1
          AND NOT EXISTS (SELECT 1 FROM balance_snapshot s WHERE s.id_user = u.id_user)
        """,
        user.email,
    )
    if user_id is None:
        return False
    await _insert_initial_balance(conn, user_id, user, today)
    return True


async def _prepare_alerts(user_ids: list[int], today: date) -> None:
    """Make the alerts of the demo users just created work from the first minute (RF_CG_3).

    1. Save yesterday's daily STS, equal to today's: condition (c) compares today's daily STS with
       the previous day's, so a demo expense (Marco's 45 EUR) can show the STS drop alert at once.
       Being equal to today's, it raises no drop alert by itself.
    2. Run the alert checks once, as the Scheduler would do at night: Chiara's risk alert is
       already in the dashboard at the first login.
    """
    for user_id in user_ids:
        async with AsyncSessionLocal() as session:
            projector = make_projector(session)
            if projector is None:
                print("Cash Flow Engine not available: alerts left to the Scheduler.")
                return
            projection = await projector(user_id, today)
            if projection is None:
                continue  # initial configuration not complete: no alert to show
            await DailyStsDAO(session).save(
                user_id, today - timedelta(days=1), projection.daily_safe_to_spend
            )
            await session.commit()
        await refresh_user_alerts(user_id)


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
        created: list[int] = []
        for user in DEMO_USERS:
            user_id = await _seed_user(conn, user, cats, today)
            if user_id is not None:
                created.append(user_id)
                status = "created"
            elif await _add_missing_initial_balance(conn, user, today):
                status = "already present, initial balance added"
            else:
                status = "already present, skipped"
            print(f"{user.email}: {status}")
        print(f"Demo password: {DEMO_PASSWORD}")
    finally:
        await conn.close()
    if created:
        try:
            await _prepare_alerts(created, today_rome())
        except Exception as exc:  # the demo data are in: never block the start of the backend
            print(f"Alerts not prepared ({exc}): the Scheduler will check them at its next run.")
        finally:
            await engine.dispose()


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
