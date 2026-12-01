from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.api.dto.goal.goals_dto import GoalCreateDTO, GoalExtendDeadlineDTO
from app.core.exceptions import NotFoundError
from app.models.goal.goal_model import Goal
from app.service.goal.goals_service import GoalService


def _build_service(goal_dao: AsyncMock) -> GoalService:
    recurring_rule_dao = AsyncMock()
    recurring_rule_dao.add.side_effect = lambda r: SimpleNamespace(
        id_recurring_rule=99, **r.__dict__
    )

    category_dao = AsyncMock()
    category_dao.get_default.return_value = SimpleNamespace(id_category=7)

    transaction_dao = AsyncMock()

    cashflow_dao = AsyncMock()
    cashflow_dao.get_projection_settings.return_value = None
    cashflow_dao.get_starting_balance.return_value = None

    return GoalService(
        goal_dao=goal_dao,
        recurring_rule_dao=recurring_rule_dao,
        category_dao=category_dao,
        transaction_dao=transaction_dao,
        cashflow_dao=cashflow_dao,
    )


@pytest.mark.asyncio
async def test_create_goal_active_and_progress() -> None:
    mock_dao = AsyncMock()
    mock_dao.create.side_effect = lambda g: Goal(
        id_goal=10,
        id_user=g.id_user,
        name=g.name,
        target_amount=g.target_amount,
        deadline=g.deadline,
        installment_frequency=g.installment_frequency,
        installment_amount=g.installment_amount,
        status=g.status,
        created_at=datetime(2026, 11, 25, 10, 0),
    )

    service = _build_service(mock_dao)
    payload = GoalCreateDTO(
        name="Fondo Emergenza",
        target_amount=Decimal("1000.00"),
        installment_frequency="monthly",
        installment_amount=Decimal("200.00"),
        deadline=date.today() + timedelta(days=180),
        create_recurring_rule=True,
    )

    res = await service.create_goal(user_id=1, payload=payload)

    assert res.id_goal == 10
    assert res.status == "active"
    assert res.progress_percentage == 0.0
    assert res.id_recurring_rule == 99


@pytest.mark.asyncio
async def test_extend_deadline_reactivates_expired_goal() -> None:
    past_deadline = date.today() - timedelta(days=5)
    existing_goal = Goal(
        id_goal=1,
        id_user=1,
        name="Viaggio",
        target_amount=Decimal("1200.00"),
        deadline=past_deadline,
        installment_frequency="monthly",
        installment_amount=Decimal("100.00"),
        status="expired",
        created_at=datetime(2026, 1, 10, 10, 0),
    )

    mock_dao = AsyncMock()
    mock_dao.get_by_id.return_value = existing_goal
    mock_dao.get_saved_amount.return_value = Decimal("400.00")
    mock_dao.get_linked_rule_id.return_value = None
    mock_dao.update.side_effect = lambda g: g

    service = _build_service(mock_dao)
    new_deadline = date.today() + timedelta(days=90)
    res = await service.extend_deadline(
        user_id=1,
        goal_id=1,
        payload=GoalExtendDeadlineDTO(new_deadline=new_deadline),
    )

    assert res.status == "active"
    assert res.deadline == new_deadline
    assert res.is_overdue is False


@pytest.mark.asyncio
async def test_extend_deadline_goal_not_found_raises_404() -> None:
    mock_dao = AsyncMock()
    mock_dao.get_by_id.return_value = None

    service = _build_service(mock_dao)

    with pytest.raises(NotFoundError):
        await service.extend_deadline(
            user_id=1,
            goal_id=999,
            payload=GoalExtendDeadlineDTO(new_deadline=date.today() + timedelta(days=30)),
        )
