"""Routes of SS5, savings goals (RF_OBI_1, RF_OBI_2): /goals. Controllers hold no business logic.

Every change to a goal changes its accrual rule, so the alerts are re-checked (RF_CG_3).
"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.api.controller.profile.dependencies import CurrentUser
from app.api.dto.common.response import APIResponse
from app.api.dto.goal.schema import (
    GoalContributionRequest,
    GoalCreate,
    GoalExtendDeadline,
    GoalList,
    GoalRead,
    GoalUpdate,
)
from app.core.dependencies import DbSession
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.goal.goal_dao import GoalDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.service.alert.alert_job import refresh_user_alerts
from app.service.goal import messages as msg
from app.service.goal.goal_service import GoalService
from app.service.recurring_rule.recurring_rule_service import RecurringRuleService

router = APIRouter(prefix=msg.GOAL_PREFIX, tags=[msg.GOAL_TAG])


def get_goal_service(db: DbSession) -> GoalService:
    return GoalService(
        goal_dao=GoalDAO(db),
        rules=RecurringRuleService(RecurringRuleDAO(db)),
        category_dao=CategoryDAO(db),
        transaction_dao=TransactionDAO(db),
        cashflow_dao=CashFlowDAO(db),
    )


Service = Annotated[GoalService, Depends(get_goal_service)]


@router.get("", response_model=APIResponse[GoalList])
async def list_goals(user: CurrentUser, service: Service):
    """RF_OBI_2: goals with saved amount, percentage and estimated completion date."""
    return APIResponse.ok(await service.list_goals(user.id_user))


@router.post("", response_model=APIResponse[GoalRead], status_code=status.HTTP_201_CREATED)
async def create_goal(
    body: GoalCreate, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """RF_OBI_1: create a goal and its accrual. 409 if the accrual makes the risk level
    Attenzione or Critico and `confirm_risk` is false."""
    goal = await service.save_goal(user.id_user, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(goal, message=msg.GOAL_CREATED)


@router.get("/{goal_id}", response_model=APIResponse[GoalRead])
async def get_goal(goal_id: int, user: CurrentUser, service: Service):
    """RF_OBI_2: progress of one goal."""
    return APIResponse.ok(await service.calculate_progress(user.id_user, goal_id))


@router.patch("/{goal_id}", response_model=APIResponse[GoalRead])
async def update_goal(
    goal_id: int,
    body: GoalUpdate,
    user: CurrentUser,
    service: Service,
    background: BackgroundTasks,
):
    """RF_OBI_1: change a goal; the accrual rule follows. 409 as for the creation."""
    goal = await service.update_goal(user.id_user, goal_id, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(goal, message=msg.GOAL_UPDATED)


@router.post("/{goal_id}/extend", response_model=APIResponse[GoalRead])
async def extend_goal_deadline(
    goal_id: int,
    body: GoalExtendDeadline,
    user: CurrentUser,
    service: Service,
    background: BackgroundTasks,
):
    """RF_OBI_2: extend the deadline of an expired goal; its accruals start again."""
    goal = await service.extend_deadline(user.id_user, goal_id, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(goal, message=msg.GOAL_EXTENDED)


@router.post("/{goal_id}/contribute", response_model=APIResponse[GoalRead])
async def contribute_to_goal(
    goal_id: int,
    body: GoalContributionRequest,
    user: CurrentUser,
    service: Service,
    background: BackgroundTasks,
):
    """Manual contribution, not in the RAD: pending the PMs' decision."""
    goal = await service.add_contribution(user.id_user, goal_id, body)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(goal, message=msg.GOAL_CONTRIBUTION_RECORDED)


@router.delete("/{goal_id}", response_model=APIResponse[None])
async def delete_goal(
    goal_id: int, user: CurrentUser, service: Service, background: BackgroundTasks
):
    """RF_OBI_1: delete a goal and its accrual rule (registered accruals stay)."""
    await service.delete_goal(user.id_user, goal_id)
    background.add_task(refresh_user_alerts, user.id_user)  # RF_CG_3
    return APIResponse.ok(None, message=msg.GOAL_DELETED)
