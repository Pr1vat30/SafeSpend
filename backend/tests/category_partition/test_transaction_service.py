"""Unit test of TransactionService and Transaction DTOs designed with Category Partition.

SS3 - Transazioni manuali e da OCR (RF_TRA_1, RF_TRA_2, RF_TRA_3, RF_TRA_4, RF_SAL_1).
The DAOs are test stubs (`create_autospec`); no database connection is used.

Categories and choices:
- TransactionCreate/Update validation: amount (<=0, >2 decimals, 0.01 bound, valid),
  transaction_date (> today, == today bound, < today), type (invalid, valid),
  id_category (<=0, >0), description (blank/None, <=140, >140), origin (manual/ocr, invalid).
- create_transaction: category visibility (missing/other user [error], type mismatch [error],
  compatible/both), latest reconciliation date (None, <= date [bound], > date).
- list_transactions: period (date_from > date_to [error], date_from == date_to [bound], open).
- get/update/delete_transaction: ownership (missing/other user [error]), type (adjustment [error],
  income/expense), reconciliation notice on old/new date.
"""

from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import create_autospec

import pytest
from pydantic import ValidationError

from app.api.dto.transaction.schema import TransactionCreate, TransactionUpdate
from app.core.clock import today_rome
from app.core.exceptions import AppException, NotFoundError
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO
from app.dao.transaction.category_dao import CategoryDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.models.transaction.balance_snapshot_model import BalanceSnapshot
from app.models.transaction.category_model import Category
from app.models.transaction.transaction_model import Transaction
from app.service.transaction import messages as msg
from app.service.transaction.transaction_service import TransactionService

USER_ID = 10
TODAY = today_rome()


def make_category(*, cid: int = 1, ctype: str = "expense", is_default: bool = True) -> Category:
    return Category(
        id_category=cid,
        id_user=None if is_default else USER_ID,
        name="Alimentari",
        type=ctype,
        is_default=is_default,
    )


def make_tx(
    *,
    tid: int = 100,
    ttype: str = "expense",
    tx_date: date | None = None,
    origin: str = "manual",
) -> Transaction:
    return Transaction(
        id_transaction=tid,
        id_user=USER_ID,
        id_category=1 if ttype != "adjustment" else None,
        type=ttype,
        amount=Decimal("25.00"),
        transaction_date=tx_date or TODAY,
        description="Spesa test",
        origin=origin,
    )


def make_snapshot(rec_date: date) -> BalanceSnapshot:
    return BalanceSnapshot(
        id_snapshot=1,
        id_user=USER_ID,
        id_adjustment_transaction=None,
        real_balance=Decimal("500.00"),
        calculated_balance=Decimal("500.00"),
        reconciliation_date=rec_date,
    )


def make_service():
    tx_dao = create_autospec(TransactionDAO, instance=True)
    cat_dao = create_autospec(CategoryDAO, instance=True)
    snap_dao = create_autospec(BalanceSnapshotDAO, instance=True)
    return TransactionService(tx_dao, cat_dao, snap_dao), tx_dao, cat_dao, snap_dao


class TestTransactionDTOValidation:
    """Category Partition on TransactionCreate / TransactionUpdate (TF01-TF11)."""

    @pytest.mark.parametrize(
        ("frame_id", "overrides"),
        [
            ("TF01-amount-zero", {"amount": Decimal("0")}),
            ("TF02-amount-negative", {"amount": Decimal("-5.00")}),
            ("TF03-amount-three-decimals", {"amount": Decimal("10.123")}),
            ("TF05-future-date", {"transaction_date": TODAY + timedelta(days=1)}),
            ("TF07-invalid-type", {"type": "adjustment"}),
            ("TF08-description-too-long", {"description": "x" * 141}),
            ("TF10-invalid-origin", {"origin": "reconciliation"}),
            ("TF11-category-non-positive", {"id_category": 0}),
        ],
    )
    def test_invalid_payload_rejected(self, frame_id: str, overrides: dict):
        payload = {
            "type": "expense",
            "amount": Decimal("12.50"),
            "transaction_date": TODAY,
            "id_category": 1,
            "description": "Nota",
            "origin": "manual",
        }
        payload.update(overrides)
        with pytest.raises(ValidationError):
            TransactionCreate(**payload)

    def test_minimum_positive_amount_and_today_bound(self):
        # TF04 [bound]: amount = 0.01; TF06 [bound]: date = today_rome()
        dto = TransactionCreate(
            type="expense",
            amount=Decimal("0.01"),
            transaction_date=TODAY,
            id_category=1,
            description="   ",
            origin="ocr",
        )
        # TF09: blank description trimmed to None; TF10: ocr origin allowed
        assert dto.amount == Decimal("0.01")
        assert dto.transaction_date == TODAY
        assert dto.description is None
        assert dto.origin == "ocr"

    def test_update_dto_keeps_same_validation(self):
        with pytest.raises(ValidationError):
            TransactionUpdate(
                type="income",
                amount=Decimal("0.00"),
                transaction_date=TODAY,
                id_category=1,
            )


class TestTransactionService:
    """Category Partition on TransactionService operations (TF12-TF24)."""

    async def test_create_missing_category_raises_not_found(self):
        # TF12 [error]
        service, _, cat_dao, _ = make_service()
        cat_dao.get_visible.return_value = None

        with pytest.raises(NotFoundError, match=msg.CATEGORY_NOT_FOUND):
            await service.create_transaction(USER_ID, "expense", Decimal("10.00"), TODAY, 99, None)

    async def test_create_incompatible_category_raises_app_exception(self):
        # TF13 [error]
        service, _, cat_dao, _ = make_service()
        cat_dao.get_visible.return_value = make_category(ctype="income")

        with pytest.raises(AppException, match=msg.CATEGORY_TYPE_MISMATCH):
            await service.create_transaction(USER_ID, "expense", Decimal("10.00"), TODAY, 1, None)

    async def test_create_with_both_category_and_no_reconciliation(self):
        # TF14
        service, tx_dao, cat_dao, snap_dao = make_service()
        cat_dao.get_visible.return_value = make_category(ctype="both")
        snap_dao.get_latest.return_value = None
        expected = make_tx(origin="ocr")
        tx_dao.create.return_value = expected

        created, notice = await service.create_transaction(
            USER_ID, "income", Decimal("50.00"), TODAY, 1, "Rimborso", origin="ocr"
        )
        assert created is expected
        assert notice == msg.TRANSACTION_CREATED
        tx_dao.create.assert_awaited_once()

    async def test_create_on_reconciliation_date_warns_b0_unchanged(self):
        # TF15 [bound]: transaction_date == latest.reconciliation_date
        service, tx_dao, cat_dao, snap_dao = make_service()
        rec_date = TODAY - timedelta(days=2)
        cat_dao.get_visible.return_value = make_category(ctype="expense")
        snap_dao.get_latest.return_value = make_snapshot(rec_date)
        tx_dao.create.return_value = make_tx(tx_date=rec_date)

        _, notice = await service.create_transaction(
            USER_ID, "expense", Decimal("15.00"), rec_date, 1, None
        )
        assert notice == msg.transaction_before_reconciliation(msg.TRANSACTION_CREATED, rec_date)

    async def test_create_after_reconciliation_date_has_no_warning(self):
        # TF16
        service, tx_dao, cat_dao, snap_dao = make_service()
        rec_date = TODAY - timedelta(days=5)
        cat_dao.get_visible.return_value = make_category(ctype="expense")
        snap_dao.get_latest.return_value = make_snapshot(rec_date)
        tx_dao.create.return_value = make_tx(tx_date=TODAY)

        _, notice = await service.create_transaction(
            USER_ID, "expense", Decimal("15.00"), TODAY, 1, None
        )
        assert notice == msg.TRANSACTION_CREATED

    async def test_list_inverted_period_rejected(self):
        # TF17 [error]
        service, _, _, _ = make_service()
        with pytest.raises(AppException, match=msg.INVALID_PERIOD):
            await service.list_transactions(USER_ID, date_from=TODAY, date_to=TODAY - timedelta(1))

    async def test_list_equal_period_bounds_accepted(self):
        # TF18 [bound]
        service, tx_dao, _, _ = make_service()
        tx_dao.list_filtered.return_value = [make_tx()]
        tx_dao.totals.return_value = {"income": Decimal("0.00"), "expense": Decimal("25.00")}

        items, totals = await service.list_transactions(
            USER_ID, date_from=TODAY, date_to=TODAY, transaction_type="expense", category_id=1
        )
        assert len(items) == 1
        assert totals["expense"] == Decimal("25.00")

    async def test_get_missing_transaction_raises_not_found(self):
        # TF19 [error]
        service, tx_dao, _, _ = make_service()
        tx_dao.get_by_id.return_value = None

        with pytest.raises(NotFoundError, match=msg.TRANSACTION_NOT_FOUND):
            await service.get_transaction(USER_ID, 999)

    async def test_update_adjustment_rejected(self):
        # TF20 [error]
        service, tx_dao, _, _ = make_service()
        tx_dao.get_by_id.return_value = make_tx(ttype="adjustment", origin="reconciliation")

        with pytest.raises(AppException, match=msg.TRANSACTION_NOT_EDITABLE):
            await service.update_transaction(
                USER_ID, 100, "expense", Decimal("10.00"), TODAY, 1, ""
            )

    async def test_update_moving_before_reconciliation_warns(self):
        # TF21
        service, tx_dao, cat_dao, snap_dao = make_service()
        rec_date = TODAY - timedelta(days=3)
        old_tx = make_tx(tx_date=TODAY)
        moved_date = rec_date - timedelta(days=1)
        tx_dao.get_by_id.return_value = old_tx
        cat_dao.get_visible.return_value = make_category(ctype="expense")
        snap_dao.get_latest.return_value = make_snapshot(rec_date)
        tx_dao.update.return_value = make_tx(tx_date=moved_date)

        _, notice = await service.update_transaction(
            USER_ID, 100, "expense", Decimal("20.00"), moved_date, 1, "Modificata"
        )
        assert notice == msg.transaction_before_reconciliation(msg.TRANSACTION_UPDATED, rec_date)

    async def test_delete_adjustment_rejected(self):
        # TF22 [error]
        service, tx_dao, _, _ = make_service()
        tx_dao.get_by_id.return_value = make_tx(ttype="adjustment", origin="reconciliation")

        with pytest.raises(AppException, match=msg.TRANSACTION_NOT_EDITABLE):
            await service.delete_transaction(USER_ID, 100)

    async def test_delete_before_and_after_reconciliation(self):
        # TF23 (before/on reconciliation) & TF24 (after reconciliation)
        service, tx_dao, _, snap_dao = make_service()
        rec_date = TODAY - timedelta(days=2)
        snap_dao.get_latest.return_value = make_snapshot(rec_date)

        tx_dao.get_by_id.return_value = make_tx(tx_date=rec_date)
        notice_old = await service.delete_transaction(USER_ID, 100)
        assert notice_old == msg.transaction_before_reconciliation(
            msg.TRANSACTION_DELETED, rec_date
        )

        tx_dao.get_by_id.return_value = make_tx(tx_date=TODAY)
        notice_new = await service.delete_transaction(USER_ID, 100)
        assert notice_new == msg.TRANSACTION_DELETED
