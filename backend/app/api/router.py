"""Aggregates every module's router under the versioned API prefix."""

from fastapi import APIRouter

from app.api.controller.achievements.achievements_controller import (
    router as achievements_router,
)
from app.api.controller.alert import alert_controller
from app.api.controller.alternatives.alternatives_controller import (
    router as alternatives_router,
)
from app.api.controller.assistant.assistant_controller import router as assistant_router
from app.api.controller.calendar.calendar_controller import router as calendar_router
from app.api.controller.dashboard.dashboard_controller import router as dashboard_router
from app.api.controller.goal.goals_controller import router as goals_router
from app.api.controller.health.health_controller import router as health_router
from app.api.controller.planned_transaction import planned_transaction_controller
from app.api.controller.profile.router import router as profile_router
from app.api.controller.recurring_rule import recurring_rule_controller
from app.api.controller.simulation.simulation_controller import router as simulation_router
from app.api.controller.transaction.routes import router as transaction_router

api_router = APIRouter()
api_router.include_router(alert_controller.router)
api_router.include_router(achievements_router)
api_router.include_router(goals_router)
api_router.include_router(calendar_router)
api_router.include_router(health_router)
api_router.include_router(planned_transaction_controller.router)
api_router.include_router(alternatives_router)
api_router.include_router(profile_router)
api_router.include_router(recurring_rule_controller.router)
api_router.include_router(dashboard_router)
api_router.include_router(simulation_router)
api_router.include_router(transaction_router)
api_router.include_router(assistant_router)
# api_router.include_router(<module>_router)
