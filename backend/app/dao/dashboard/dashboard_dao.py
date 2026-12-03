"""Read-only queries of SS9 for the dashboard (SDD 4.8): they never change data."""

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession


class DashboardDAO:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_visible_alerts(
        self, id_user: int, *, session: AsyncSession | None = None
    ) -> list[RowMapping]:
        query = text("""
            SELECT id_alert, type, message, trigger_date, status
            FROM alert
            WHERE id_user = :id_user
              AND status IN ('active', 'read')
            ORDER BY trigger_date DESC, id_alert DESC
        """)

        db = self.db if session is None else session
        result = await db.execute(query, {"id_user": id_user})
        return list(result.mappings())

    async def count_pending_incomes(
        self, id_user: int, *, session: AsyncSession | None = None
    ) -> int:
        """Planned incomes whose date has passed and that wait for confirmation (RF_CF_6)."""
        query = text("""
            SELECT count(*) FROM planned_transaction
            WHERE id_user = :id_user AND status = 'pending_confirmation'
        """)
        db = self.db if session is None else session
        return (await db.execute(query, {"id_user": id_user})).scalar_one()
