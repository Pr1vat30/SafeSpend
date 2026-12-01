from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest

from app.service.achievements.achievements_service import AchievementService

ROME_TZ = ZoneInfo("Europe/Rome")


@pytest.mark.asyncio
async def test_check_and_unlock_buffer_intact_30d() -> None:
    ref_date = date(2026, 11, 25)
    catalog = [
        SimpleNamespace(
            id_achievement=1,
            name="Buffer intatto",
            description="30 giorni sopra il buffer",
            badge_path="/badges/buffer.svg",
            criterion={"type": "buffer_intact_30d", "target": 30},
        )
    ]

    ach_dao = AsyncMock()
    ach_dao.list_all.return_value = catalog
    ach_dao.list_unlocked_by_user.return_value = {}
    ach_dao.unlock.return_value = SimpleNamespace(id_user=1, id_achievement=1)

    profile_dao = AsyncMock()
    profile_dao.get.return_value = SimpleNamespace(safety_buffer=Decimal("1000.00"))

    cashflow_dao = AsyncMock()
    cashflow_dao.get_starting_balance.return_value = Decimal("1250.00")

    snapshot_dao = AsyncMock()

    service = AchievementService(
        achievement_dao=ach_dao,
        snapshot_dao=snapshot_dao,
        profile_dao=profile_dao,
        cashflow_dao=cashflow_dao,
    )

    unlocked = await service.check_and_unlock_for_user(user_id=1, reference_date=ref_date)

    assert unlocked == [1]
    ach_dao.unlock.assert_awaited_once_with(id_user=1, id_achievement=1)


@pytest.mark.asyncio
async def test_reconciled_4_weeks_partial_progress() -> None:
    today = datetime.now(ROME_TZ).date()
    catalog = [
        SimpleNamespace(
            id_achievement=2,
            name="Saldo allineato",
            description="4 settimane riconciliate",
            badge_path="/badges/aligned.svg",
            criterion={"type": "reconciled_4_weeks", "target": 4},
        )
    ]

    ach_dao = AsyncMock()
    ach_dao.list_all.return_value = catalog
    ach_dao.list_unlocked_by_user.return_value = {}

    snapshot_dao = AsyncMock()
    snapshot_dao.list_by_user.return_value = [
        SimpleNamespace(reconciliation_date=today - timedelta(days=1)),
        SimpleNamespace(reconciliation_date=today - timedelta(days=8)),
    ]

    service = AchievementService(
        achievement_dao=ach_dao,
        snapshot_dao=snapshot_dao,
        profile_dao=AsyncMock(),
        cashflow_dao=AsyncMock(),
    )

    items = await service.get_user_achievements(user_id=1)

    assert len(items) == 1
    assert items[0].unlocked is False
    assert items[0].progress_current == 2
    assert items[0].progress_target == 4
