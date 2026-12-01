from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from app.api.controller.achievements.achievements_controller import get_achievement_service
from app.api.controller.goal.goals_controller import get_goal_service
from app.api.controller.profile.dependencies import get_current_user
from app.api.dto.achievements.achievements_dto import AchievementStatusDTO
from app.api.dto.goal.goals_dto import GoalListResponseDTO, GoalResponseDTO
from app.main import app


@pytest.fixture(autouse=True)
def override_dependencies():
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id_user=1)

    sample_goal = GoalResponseDTO(
        id_goal=1,
        name="Fondo Emergenza Vacanze",
        target_amount=Decimal("1200.00"),
        saved_amount=Decimal("450.00"),
        remaining_amount=Decimal("750.00"),
        installment_frequency="monthly",
        installment_amount=Decimal("150.00"),
        deadline=date.today() + timedelta(days=180),
        status="active",
        progress_percentage=37.5,
        estimated_completion_date=date.today() + timedelta(days=150),
        is_overdue=False,
        buffer_warning=None,
        id_recurring_rule=10,
        created_at=datetime.now(UTC),
    )

    mock_goal_service = AsyncMock()
    mock_goal_service.list_goals.return_value = GoalListResponseDTO(
        goals=[sample_goal],
        total_saved=Decimal("450.00"),
        total_target=Decimal("1200.00"),
    )
    mock_goal_service.create_goal.side_effect = lambda _uid, payload: GoalResponseDTO(
        id_goal=2,
        name=payload.name,
        target_amount=payload.target_amount,
        saved_amount=Decimal("0.00"),
        remaining_amount=payload.target_amount,
        installment_frequency=payload.installment_frequency,
        installment_amount=payload.installment_amount,
        deadline=payload.deadline,
        status="active",
        progress_percentage=0.0,
        estimated_completion_date=payload.deadline,
        is_overdue=False,
        buffer_warning=None,
        id_recurring_rule=11,
        created_at=datetime.now(UTC),
    )
    mock_goal_service.add_contribution.side_effect = lambda _uid, gid, payload: GoalResponseDTO(
        id_goal=gid,
        name=sample_goal.name,
        target_amount=sample_goal.target_amount,
        saved_amount=sample_goal.saved_amount + payload.amount,
        remaining_amount=sample_goal.target_amount - (sample_goal.saved_amount + payload.amount),
        installment_frequency=sample_goal.installment_frequency,
        installment_amount=sample_goal.installment_amount,
        deadline=sample_goal.deadline,
        status="active",
        progress_percentage=50.0,
        estimated_completion_date=sample_goal.estimated_completion_date,
        is_overdue=False,
        buffer_warning=None,
        id_recurring_rule=10,
        created_at=sample_goal.created_at,
    )
    mock_goal_service.extend_deadline.side_effect = lambda _uid, gid, payload: GoalResponseDTO(
        id_goal=gid,
        name=sample_goal.name,
        target_amount=sample_goal.target_amount,
        saved_amount=sample_goal.saved_amount,
        remaining_amount=sample_goal.remaining_amount,
        installment_frequency=sample_goal.installment_frequency,
        installment_amount=sample_goal.installment_amount,
        deadline=payload.new_deadline,
        status="active",
        progress_percentage=sample_goal.progress_percentage,
        estimated_completion_date=payload.new_deadline,
        is_overdue=False,
        buffer_warning=None,
        id_recurring_rule=10,
        created_at=sample_goal.created_at,
    )
    mock_goal_service.delete_goal.return_value = None

    mock_achievement_service = AsyncMock()
    mock_achievement_service.get_user_achievements.return_value = [
        AchievementStatusDTO(
            id_achievement=1,
            name="Buffer intatto",
            description="Mantieni il saldo sopra il Safety Buffer per 30 giorni consecutivi.",
            badge_path="/badges/buffer_intact.svg",
            unlocked=True,
            unlocked_at=datetime.now(UTC),
            progress_current=30,
            progress_target=30,
        ),
        AchievementStatusDTO(
            id_achievement=2,
            name="Saldo allineato",
            description="Fai almeno una riconciliazione a settimana per 4 settimane di fila.",
            badge_path="/badges/balance_aligned.svg",
            unlocked=False,
            unlocked_at=None,
            progress_current=2,
            progress_target=4,
        ),
    ]

    app.dependency_overrides[get_goal_service] = lambda: mock_goal_service
    app.dependency_overrides[get_achievement_service] = lambda: mock_achievement_service

    yield

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_goal_service, None)
    app.dependency_overrides.pop(get_achievement_service, None)


@pytest.mark.asyncio
async def test_goals_crud_and_actions_endpoints(client: AsyncClient) -> None:
    # 1. Lista obiettivi
    res_list = await client.get("/api/v1/goals")
    assert res_list.status_code == 200
    body_list = res_list.json()
    assert "goals" in body_list
    assert len(body_list["goals"]) >= 1

    # 2. Creazione nuovo obiettivo
    future_date = (date.today() + timedelta(days=90)).isoformat()
    res_create = await client.post(
        "/api/v1/goals",
        json={
            "name": "Nuovo Laptop",
            "target_amount": "1500.00",
            "installment_frequency": "monthly",
            "installment_amount": "250.00",
            "deadline": future_date,
        },
    )
    assert res_create.status_code == 201
    assert res_create.json()["name"] == "Nuovo Laptop"
    assert res_create.json()["status"] == "active"
    assert res_create.json()["progress_percentage"] == 0.0

    # 3. Contributo sull'obiettivo
    res_contrib = await client.post(
        "/api/v1/goals/1/contribute",
        json={"amount": "150.00"},
    )
    assert res_contrib.status_code == 200
    assert res_contrib.json()["saved_amount"] == "600.00"

    # 4. Proroga scadenza
    extended_date = (date.today() + timedelta(days=240)).isoformat()
    res_extend = await client.post(
        "/api/v1/goals/1/extend",
        json={"new_deadline": extended_date},
    )
    assert res_extend.status_code == 200
    assert res_extend.json()["deadline"] == extended_date

    # 5. Eliminazione
    res_delete = await client.delete("/api/v1/goals/1")
    assert res_delete.status_code == 204


@pytest.mark.asyncio
async def test_achievements_list_endpoint(client: AsyncClient) -> None:
    res = await client.get("/api/v1/achievements")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] == 2
    assert data["unlocked_count"] == 1
    assert len(data["achievements"]) == 2
