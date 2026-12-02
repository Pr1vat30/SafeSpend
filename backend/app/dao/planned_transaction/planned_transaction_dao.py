"""Data access for planned transactions. Queries only: `flush()`, never `commit()`."""

from datetime import date

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planned_transaction.planned_transaction_model import PlannedTransaction


class PlannedTransactionDAO:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def add(self, planned: PlannedTransaction) -> PlannedTransaction:
        self.db.add(planned)
        return await self.save(planned)

    async def save(self, planned: PlannedTransaction) -> PlannedTransaction:
        """Write pending changes and reload the row (picks up server-side defaults)."""
        await self.db.flush()
        await self.db.refresh(planned)
        return planned

    async def get_by_id_for_user(self, planned_id: int, user_id: int) -> PlannedTransaction | None:
        """Return the planned transaction only if it belongs to the user.

        Isolation between users (RNF_SE_3).
        """
        stmt = select(PlannedTransaction).where(
            PlannedTransaction.id_planned_transaction == planned_id,
            PlannedTransaction.id_user == user_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_by_user(
        self,
        user_id: int,
        status: str | None = None,
        type: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[PlannedTransaction]:
        stmt = select(PlannedTransaction).where(PlannedTransaction.id_user == user_id)
        if status is not None:
            stmt = stmt.where(PlannedTransaction.status == status)
        if type is not None:
            stmt = stmt.where(PlannedTransaction.type == type)
        if date_from is not None:
            stmt = stmt.where(PlannedTransaction.planned_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(PlannedTransaction.planned_date <= date_to)
        stmt = stmt.order_by(
            PlannedTransaction.planned_date, PlannedTransaction.id_planned_transaction
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def delete(self, planned: PlannedTransaction) -> None:
        await self.db.delete(planned)
        await self.db.flush()

    async def get_category_type(self, category_id: int, user_id: int) -> str | None:
        """Type ('income', 'expense', 'both') of a category the user may use, else None.

        TEMPORARY: a plain query on `category` because that module has no DAO yet.
        Replace it with the category module's DAO once it exists.
        """
        row = await self.db.execute(
            text(
                "SELECT type FROM category "
                "WHERE id_category = :cid AND (is_default OR id_user = :uid)"
            ),
            {"cid": category_id, "uid": user_id},
        )
        return row.scalar_one_or_none()

    async def confirm_income(self, planned: PlannedTransaction) -> PlannedTransaction:
        """Confirm a pending income: register it as a real transaction and mark it recorded.

        The transaction takes the planned date, like the expenses registered by the Scheduler.
        `ON CONFLICT DO NOTHING` (unique `id_planned_transaction`) makes it idempotent.
        """
        await self.db.execute(
            text(
                'INSERT INTO "transaction" (id_user, id_category, id_planned_transaction, '
                "  description, type, amount, transaction_date, origin) "
                "VALUES (:uid, :cid, :pid, :descr, 'income', :amount, :tdate, 'planned') "
                "ON CONFLICT (id_planned_transaction) DO NOTHING"
            ),
            {
                "uid": planned.id_user,
                "cid": planned.id_category,
                "pid": planned.id_planned_transaction,
                "descr": planned.description or planned.name,
                "amount": planned.amount,
                "tdate": planned.planned_date,
            },
        )
        planned.status = "recorded"
        return await self.save(planned)

    async def reject_income(self, planned: PlannedTransaction) -> PlannedTransaction:
        """Reject a pending income: mark as cancelled. Idempotent."""
        if planned.status != "pending_confirmation":
            return planned
        planned.status = "cancelled"
        return await self.save(planned)

    async def cancel_planned(self, planned: PlannedTransaction) -> PlannedTransaction:
        """Cancel a planned transaction (expense or income) before its date."""
        if planned.status in ("recorded", "cancelled"):
            return planned
        planned.status = "cancelled"
        return await self.save(planned)

    async def list_pending_incomes_for_user(self, user_id: int) -> list[PlannedTransaction]:
        """List pending confirmation incomes for the user (for the confirmation UI)."""
        stmt = (
            select(PlannedTransaction)
            .where(
                PlannedTransaction.id_user == user_id,
                PlannedTransaction.status == "pending_confirmation",
                PlannedTransaction.type == "income",
            )
            .order_by(PlannedTransaction.planned_date)
        )
        return list((await self.db.execute(stmt)).scalars().all())
