"""Achievements (RF_PRE_6) on PostgreSQL: catalog, daily check and API."""

from datetime import timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.controller.achievement.achievement_controller import get_achievement_service
from tests.simulation.conftest import day

ACHIEVEMENTS = "/api/v1/achievements"


async def run_daily_check(engine, today) -> int:
    sessions = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)
    async with sessions() as session:
        unlocked = await get_achievement_service(session).check_achievements(today)
        await session.commit()
    return unlocked


async def reconcile(sql, id_user: int, on, balance: str = "1000") -> None:
    await sql(
        "INSERT INTO balance_snapshot (id_user, real_balance, calculated_balance, "
        "reconciliation_date) VALUES (:u, :b, :b, :d)",
        u=id_user,
        b=Decimal(balance),
        d=on,
    )


def by_name(body: dict) -> dict:
    return {a["name"]: a for a in body["data"]["achievements"]}


async def test_catalog_has_the_two_rules_of_the_rad(api, user):
    response = await api.get(ACHIEVEMENTS, headers=user["headers"])

    assert response.status_code == 200
    data = response.json()["data"]
    assert (data["total_count"], data["unlocked_count"]) == (2, 0)
    assert set(by_name(response.json())) == {"Buffer intatto", "Saldo allineato"}


async def test_four_weekly_reconciliations_unlock_saldo_allineato(api, user, sql, engine):
    for week in range(4):
        await reconcile(sql, user["id"], day(-7 * week))

    assert await run_daily_check(engine, day(0)) >= 1
    assert await run_daily_check(engine, day(0)) == 0  # idempotent

    achievements = by_name((await api.get(ACHIEVEMENTS, headers=user["headers"])).json())
    assert achievements["Saldo allineato"]["unlocked"] is True


async def test_buffer_intatto_needs_30_days_above_the_buffer(api, user, sql, engine):
    await sql("UPDATE financial_profile SET safety_buffer = 300 WHERE id_user = :u", u=user["id"])
    await reconcile(sql, user["id"], day(0) - timedelta(days=40))

    await run_daily_check(engine, day(0))

    achievements = by_name((await api.get(ACHIEVEMENTS, headers=user["headers"])).json())
    assert achievements["Buffer intatto"]["unlocked"] is True
    assert achievements["Saldo allineato"]["progress_current"] == 0


async def test_a_day_below_the_buffer_resets_the_progress(api, user, sql):
    await sql("UPDATE financial_profile SET safety_buffer = 300 WHERE id_user = :u", u=user["id"])
    await reconcile(sql, user["id"], day(0) - timedelta(days=40))
    rows = await sql(
        "SELECT id_category FROM category WHERE is_default AND type = 'expense' LIMIT 1"
    )
    await sql(
        'INSERT INTO "transaction" (id_user, id_category, type, amount, transaction_date) '
        "VALUES (:u, :c, 'expense', 800, :d)",
        u=user["id"],
        c=rows[0][0],
        d=day(-5),
    )

    achievements = by_name((await api.get(ACHIEVEMENTS, headers=user["headers"])).json())
    assert achievements["Buffer intatto"]["unlocked"] is False
    assert achievements["Buffer intatto"]["progress_current"] == 0
