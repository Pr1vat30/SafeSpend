import math
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.api.dto.goal.goals_dto import (
    GoalContributionDTO,
    GoalCreateDTO,
    GoalExtendDeadlineDTO,
    GoalListResponseDTO,
    GoalResponseDTO,
    GoalUpdateDTO,
)
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.dao.cashflow.cashflow_dao import CashFlowDAO
from app.dao.goal.goal_dao import GoalDAO
from app.dao.recurring_rule.recurring_rule_dao import RecurringRuleDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.models.goal.goal_model import Goal
from app.models.recurring_rule.recurring_rule_model import RecurringRuleModel
from app.service.cashflow.cashflow_service import CashFlowService

ROME_TZ = ZoneInfo("Europe/Rome")


class GoalService:
    """SS5 - Gestione Obiettivi di Risparmio (RF_OBI_1 .. RF_OBI_4)."""

    def __init__(
        self,
        goal_dao: GoalDAO,
        recurring_rule_dao: RecurringRuleDAO,
        category_dao: CategoryDAO,
        transaction_dao: TransactionDAO,
        cashflow_dao: CashFlowDAO,
    ):
        self.goal_dao = goal_dao
        self.recurring_rule_dao = recurring_rule_dao
        self.category_dao = category_dao
        self.transaction_dao = transaction_dao
        self.cashflow_dao = cashflow_dao
        self.cashflow_service = CashFlowService(cashflow_dao)

    async def list_goals(self, user_id: int) -> GoalListResponseDTO:
        goals = await self.goal_dao.get_all_by_user(user_id)
        today = datetime.now(ROME_TZ).date()

        dto_list: list[GoalResponseDTO] = []
        total_saved = Decimal("0.00")
        total_target = Decimal("0.00")

        for g in goals:
            saved = await self.goal_dao.get_saved_amount(g.id_goal, user_id)
            rule_id = await self.goal_dao.get_linked_rule_id(g.id_goal, user_id)
            dto_list.append(
                self._to_response_dto(g, today, saved_amount=saved, id_recurring_rule=rule_id)
            )
            total_saved += saved
            total_target += g.target_amount

        return GoalListResponseDTO(
            goals=dto_list,
            total_saved=total_saved,
            total_target=total_target,
        )

    async def create_goal(self, user_id: int, payload: GoalCreateDTO) -> GoalResponseDTO:
        today = datetime.now(ROME_TZ).date()

        buffer_warning = await self._check_buffer_impact(
            user_id=user_id,
            installment_amount=payload.installment_amount,
            installment_frequency=payload.installment_frequency,
            deadline=payload.deadline,
            today=today,
        )

        new_goal = Goal(
            id_user=user_id,
            name=payload.name,
            target_amount=payload.target_amount,
            deadline=payload.deadline,
            installment_frequency=payload.installment_frequency,
            installment_amount=payload.installment_amount,
            status="active",
        )
        saved_goal = await self.goal_dao.create(new_goal)

        recurring_rule_id: int | None = None
        if payload.create_recurring_rule:
            rule = await self._create_linked_saving_rule(
                user_id=user_id,
                goal=saved_goal,
                start_date=today,
            )
            recurring_rule_id = rule.id_recurring_rule

        return self._to_response_dto(
            saved_goal,
            today,
            saved_amount=Decimal("0.00"),
            id_recurring_rule=recurring_rule_id,
            buffer_warning=buffer_warning,
        )

    async def update_goal(
        self, user_id: int, goal_id: int, payload: GoalUpdateDTO
    ) -> GoalResponseDTO:
        goal = await self._get_user_goal_or_404(goal_id, user_id)
        today = datetime.now(ROME_TZ).date()

        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(goal, field, value)

        if goal.installment_amount > goal.target_amount:
            raise AppException(
                "La rata di accantonamento non può superare l'importo target.",
                status_code=422,
            )

        saved_amount = await self.goal_dao.get_saved_amount(goal.id_goal, user_id)
        if saved_amount >= goal.target_amount:
            goal.status = "completed"
        elif goal.status == "expired" and goal.deadline > today:
            goal.status = "active"

        # Sincronizza la regola ricorrente collegata, se presente
        rule_id = await self.goal_dao.get_linked_rule_id(goal.id_goal, user_id)
        if rule_id is not None:
            rule = await self.recurring_rule_dao.get_by_id_for_user(rule_id, user_id)
            if rule is not None:
                rule.name = f"Accantonamento: {goal.name}"
                rule.amount = goal.installment_amount
                rule.frequency = goal.installment_frequency
                rule.end_date = goal.deadline
                if goal.status == "completed":
                    rule.status = "terminated"
                elif goal.status == "suspended":
                    rule.status = "suspended"
                elif goal.status == "active" and rule.status == "suspended":
                    rule.status = "active"
                await self.recurring_rule_dao.save(rule)

        buffer_warning = await self._check_buffer_impact(
            user_id=user_id,
            installment_amount=goal.installment_amount,
            installment_frequency=goal.installment_frequency,
            deadline=goal.deadline,
            today=today,
        )

        updated = await self.goal_dao.update(goal)
        return self._to_response_dto(
            updated,
            today,
            saved_amount=saved_amount,
            id_recurring_rule=rule_id,
            buffer_warning=buffer_warning,
        )

    async def add_contribution(
        self, user_id: int, goal_id: int, payload: GoalContributionDTO
    ) -> GoalResponseDTO:
        """RF_OBI_3: Registra un versamento manuale sull'obiettivo."""
        goal = await self._get_user_goal_or_404(goal_id, user_id)
        today = datetime.now(ROME_TZ).date()

        rule_id = await self.goal_dao.get_linked_rule_id(goal.id_goal, user_id)
        if rule_id is None:
            rule = await self._create_linked_saving_rule(
                user_id=user_id,
                goal=goal,
                start_date=today,
            )
            rule_id = rule.id_recurring_rule
        else:
            rule = await self.recurring_rule_dao.get_by_id_for_user(rule_id, user_id)

        category_id = (
            rule.id_category if rule is not None else await self._get_saving_category_id(user_id)
        )

        await self.transaction_dao.create(
            id_user=user_id,
            id_category=category_id,
            id_recurring_rule=rule_id,
            description=f"Accantonamento: {goal.name}",
            type="expense",
            amount=payload.amount,
            transaction_date=today,
            occurrence_date=today,
            origin="recurring",
        )

        saved_amount = await self.goal_dao.get_saved_amount(goal.id_goal, user_id)
        if saved_amount >= goal.target_amount:
            goal.status = "completed"
            if rule is not None:
                rule.status = "terminated"
                await self.recurring_rule_dao.save(rule)

        updated = await self.goal_dao.update(goal)
        return self._to_response_dto(
            updated,
            today,
            saved_amount=saved_amount,
            id_recurring_rule=rule_id,
        )

    async def extend_deadline(
        self, user_id: int, goal_id: int, payload: GoalExtendDeadlineDTO
    ) -> GoalResponseDTO:
        """RF_OBI_4: Proroga la scadenza di un obiettivo scaduto o in ritardo."""
        goal = await self._get_user_goal_or_404(goal_id, user_id)
        today = datetime.now(ROME_TZ).date()

        if payload.new_deadline <= goal.deadline:
            raise ConflictError("La nuova scadenza deve essere successiva alla scadenza attuale.")

        goal.deadline = payload.new_deadline
        saved_amount = await self.goal_dao.get_saved_amount(goal.id_goal, user_id)
        if saved_amount < goal.target_amount:
            goal.status = "active"

        rule_id = await self.goal_dao.get_linked_rule_id(goal.id_goal, user_id)
        if rule_id is not None:
            rule = await self.recurring_rule_dao.get_by_id_for_user(rule_id, user_id)
            if rule is not None:
                rule.end_date = payload.new_deadline
                if goal.status == "active" and rule.status != "active":
                    rule.status = "active"
                await self.recurring_rule_dao.save(rule)

        updated = await self.goal_dao.update(goal)
        return self._to_response_dto(
            updated, today, saved_amount=saved_amount, id_recurring_rule=rule_id
        )

    async def delete_goal(self, user_id: int, goal_id: int) -> None:
        goal = await self._get_user_goal_or_404(goal_id, user_id)
        rule_id = await self.goal_dao.get_linked_rule_id(goal.id_goal, user_id)
        if rule_id is not None:
            rule = await self.recurring_rule_dao.get_by_id_for_user(rule_id, user_id)
            if rule is not None:
                await self.recurring_rule_dao.delete(rule)
        await self.goal_dao.delete(goal)

    # --- Helper privati ---

    async def _get_user_goal_or_404(self, goal_id: int, user_id: int) -> Goal:
        goal = await self.goal_dao.get_by_id(goal_id, user_id)
        if not goal:
            raise NotFoundError(f"Obiettivo con id={goal_id} non trovato.")
        return goal

    async def _get_saving_category_id(self, user_id: int) -> int:
        default_cat = await self.category_dao.get_default("Altro", "expense")
        if default_cat is not None:
            return default_cat.id_category
        visible = await self.category_dao.list_visible(user_id)
        for cat in visible:
            if cat.type in ("expense", "both"):
                return cat.id_category
        raise NotFoundError("Nessuna categoria valida disponibile per l'accantonamento.")

    async def _create_linked_saving_rule(
        self, user_id: int, goal: Goal, start_date: date
    ) -> RecurringRuleModel:
        category_id = await self._get_saving_category_id(user_id)
        rule = RecurringRuleModel(
            id_user=user_id,
            id_category=category_id,
            id_goal=goal.id_goal,
            name=f"Accantonamento: {goal.name}",
            type="saving",
            amount=goal.installment_amount,
            frequency=goal.installment_frequency,
            first_occurrence_date=start_date,
            end_date=goal.deadline,
            is_installment=False,
            status="active",
        )
        return await self.recurring_rule_dao.add(rule)

    async def _check_buffer_impact(
        self,
        user_id: int,
        installment_amount: Decimal,
        installment_frequency: str,
        deadline: date,
        today: date,
    ) -> str | None:
        """RF_OBI_2: Verifica tramite CashFlowService se la rata viola il Safety Buffer."""
        if installment_amount <= Decimal("0.00"):
            return None

        settings = await self.cashflow_dao.get_projection_settings(user_id)
        starting_balance = await self.cashflow_dao.get_starting_balance(user_id, today)
        if settings is None or starting_balance is None:
            return None

        horizon_end = today + timedelta(days=settings.horizon_days - 1)
        sim_end = min(deadline, horizon_end)
        step_days = 7 if installment_frequency == "weekly" else 30

        simulated_expenses: dict[date, Decimal] = {}
        cursor = today
        while cursor <= sim_end:
            simulated_expenses[cursor] = installment_amount
            cursor += timedelta(days=step_days)

        try:
            projection = await self.cashflow_service.calculate_cash_flow(
                user_id,
                today,
                forecast_expenses=simulated_expenses,
            )
        except ConflictError:
            return None

        if projection.risk_level != "Sostenibile":
            return (
                "Attenzione: questo accantonamento periodico potrebbe portare il tuo saldo "
                "al di sotto del Safety Buffer prima della scadenza."
            )
        return None

    def _to_response_dto(
        self,
        goal: Goal,
        today: date,
        saved_amount: Decimal = Decimal("0.00"),
        id_recurring_rule: int | None = None,
        buffer_warning: str | None = None,
    ) -> GoalResponseDTO:
        remaining = max(goal.target_amount - saved_amount, Decimal("0.00"))

        if goal.target_amount > Decimal("0.00"):
            raw_pct = float((saved_amount / goal.target_amount) * Decimal("100"))
            progress_pct = round(min(raw_pct, 100.0), 2)
        else:
            progress_pct = 100.0

        estimated_date: date | None = None
        if remaining == Decimal("0.00"):
            estimated_date = today
        elif goal.installment_amount > Decimal("0.00"):
            periods_needed = math.ceil(float(remaining / goal.installment_amount))
            period_days = 7 if goal.installment_frequency == "weekly" else 30
            estimated_date = today + timedelta(days=periods_needed * period_days)

        is_overdue = goal.deadline < today and remaining > Decimal("0.00")
        effective_status = "expired" if (is_overdue and goal.status == "active") else goal.status

        return GoalResponseDTO(
            id_goal=goal.id_goal,
            name=goal.name,
            target_amount=goal.target_amount,
            saved_amount=saved_amount,
            remaining_amount=remaining,
            installment_frequency=goal.installment_frequency,  # type: ignore[arg-type]
            installment_amount=goal.installment_amount,
            deadline=goal.deadline,
            status=effective_status,  # type: ignore[arg-type]
            progress_percentage=progress_pct,
            estimated_completion_date=estimated_date,
            is_overdue=is_overdue,
            buffer_warning=buffer_warning,
            id_recurring_rule=id_recurring_rule,
            created_at=goal.created_at,
        )
