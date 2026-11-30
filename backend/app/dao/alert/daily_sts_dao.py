"""Data access for the daily STS history (SDD 4.8, DailyStsDAO). Queries only: never `commit()`.

`daily_sts` keeps one value per user and day: the reference for condition (c) of RF_CG_3
(daily STS down more than 30% compared with the previous day).
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class DailyStsDAO:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def find_previous(self, user_id: int, sts_date: date) -> Decimal | None:
        """Last daily STS saved before `sts_date` (normally the day before)."""
        result = await self.db.execute(
            text(
                "SELECT daily_sts FROM daily_sts WHERE id_user = :uid AND sts_date < :day "
                "ORDER BY sts_date DESC LIMIT 1"
            ),
            {"uid": user_id, "day": sts_date},
        )
        return result.scalar_one_or_none()

    async def save(self, user_id: int, sts_date: date, daily_sts: Decimal) -> None:
        """Insert the value of the day, or replace it if the check runs again the same day."""
        await self.db.execute(
            text(
                "INSERT INTO daily_sts (id_user, sts_date, daily_sts) VALUES (:uid, :day, :sts) "
                "ON CONFLICT (id_user, sts_date) DO UPDATE SET daily_sts = EXCLUDED.daily_sts"
            ),
            {"uid": user_id, "day": sts_date, "sts": daily_sts},
        )

    async def delete_older_than(self, user_id: int, oldest: date) -> None:
        """Remove the values dated before `oldest`."""
        await self.db.execute(
            text("DELETE FROM daily_sts WHERE id_user = :uid AND sts_date < :oldest"),
            {"uid": user_id, "oldest": oldest},
        )
