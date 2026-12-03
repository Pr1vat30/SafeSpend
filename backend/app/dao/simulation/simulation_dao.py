"""Read-only queries of SS6. The simulation never writes to the database (RNF_AF_1)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class SimulationDAO:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def is_usable_expense_category(self, id_user: int, id_category: int) -> bool:
        """True if the category exists, is a default one or belongs to the user, and can be used
        for expenses. A category of another user is treated as missing (RNF_SE_3)."""
        result = await self.db.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM category "
                "WHERE id_category = :id_category "
                "AND (is_default OR id_user = :id_user) "
                "AND type IN ('expense', 'both'))"
            ),
            {"id_category": id_category, "id_user": id_user},
        )
        return bool(result.scalar_one())
