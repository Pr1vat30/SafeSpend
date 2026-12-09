"""Unit test of ReconciliationService and Reconciliation DTOs with Category Partition.

SS2/SS3 - Riconciliazione del saldo (RF_SAL_1, RF_SAL_2).
The DAOs are test stubs (`create_autospec`); no database connection is used.

Categories and choices:
- ReconciliationCreate DTO: real_balance (>2 decimals [error], 0.00 / negative [bound], valid),
  reconciliation_date (> today [error], <= today), description (blank -> None, >140 [error]).
- preview: reconciliation_date (> today [error], <= today), latest snapshot (None, <=7 days [bound],
  >7 days [bound] reminder trigger).
- reconcile: future date [error], difference (positive, negative, zero [bound] no adjustment),
  previous snapshot present vs first reconciliation.
- get_reconciliation: missing/other user [error], present.
"""

from datetime import timedelta
from decimal import Decimal
from unittest.mock import create_autospec

import pytest
from pydantic import ValidationError

from app.api.dto.transaction.reconciliation_schema import ReconciliationCreate
from app.core.clock import today_rome
from app.core.exceptions import AppException, NotFoundError
from app.dao.transaction.balance_snapshot_dao import BalanceSnapshotDAO
from app.dao.transaction.transaction_dao import TransactionDAO
from app.models.transaction.balance_snapshot_model import BalanceSnapshot
from app.models.transaction.transaction_model import Transaction
from app.service.transaction import messages as msg
from app.service.transaction.reconciliation_service import ReconciliationService

USER_ID = 10
TODAY = today_rome()


def make_snap(*, sid: int = 1, real: str = "100.00", calc: str = "100.00", days_ago: int = 0):
    return BalanceSnapshot(
        id_snapshot=sid,
        id_user=USER_ID,
        id_adjustment_transaction=None,
        real_balance=Decimal(real),
        calculated_balance=Decimal(calc),
        reconciliation_date=TODAY - timedelta(days=days_ago),
    )


def make_service():
    snap_dao = create_autospec(BalanceSnapshotDAO, instance=True)
    tx_dao = create_autospec(TransactionDAO, instance=True)
    return ReconciliationService(snap_dao, tx_dao), snap_dao, tx_dao


class TestReconciliationDTOValidation:
    """Category Partition on ReconciliationCreate (TF01-TF03)."""

    @pytest.mark.parametrize(
        "overrides",
        [
            {"real_balance": Decimal("10.123")},
            {"reconciliation_date": TODAY + timedelta(days=1)},
            {"description": "x" * 141},
        ],
    )
    def test_invalid_reconciliation_input_rejected(self, overrides: dict):
        # TF01 [error] (>2 decimals), TF02 [error] (future date)
        payload = {"real_balance": Decimal("0.00"), "reconciliation_date": TODAY}
        payload.update(overrides)
        with pytest.raises(ValidationError):
            ReconciliationCreate(**payload)

    @pytest.mark.parametrize("balance", [Decimal("0.00"), Decimal("-45.50")])
    def test_zero_and_negative_real_balance_accepted(self, balance: Decimal):
        # TF03 [bound]
        dto = ReconciliationCreate(
            real_balance=balance, reconciliation_date=TODAY, description="   "
        )
        assert dto.real_balance == balance
        assert dto.description is None


class TestReconciliationService:
    """Category Partition on ReconciliationService operations (TF04-TF14)."""

    async def test_preview_future_date_rejected(self):
        # TF04 [error]
        service, _, _ = make_service()
        with pytest.raises(AppException, match=msg.FUTURE_RECONCILIATION_DATE):
            await service.preview(USER_ID, TODAY + timedelta(days=1))

    async def test_preview_without_previous_snapshot(self):
        # TF05
        service, snap_dao, tx_dao = make_service()
        snap_dao.get_latest.return_value = None
        tx_dao.calculated_balance.return_value = Decimal("240.00")

        target, calc, latest, days_since, reminder = await service.preview(USER_ID, TODAY)
        assert target == TODAY
        assert calc == Decimal("240.00")
        assert latest is None
        assert days_since is None
        assert reminder is False

    async def test_preview_reminder_threshold_boundary(self):
        # TF06 [bound]: 7 days -> False; TF07 [bound]: 8 days -> True
        service, snap_dao, tx_dao = make_service()
        tx_dao.calculated_balance.return_value = Decimal("0.00")

        snap_dao.get_latest.return_value = make_snap(days_ago=7)
        _, _, _, days7, rem7 = await service.preview(USER_ID, TODAY)
        assert days7 == 7
        assert rem7 is False

        snap_dao.get_latest.return_value = make_snap(days_ago=8)
        _, _, _, days8, rem8 = await service.preview(USER_ID, TODAY)
        assert days8 == 8
        assert rem8 is True

    async def test_reconcile_future_date_rejected(self):
        # TF08 [error]
        service, _, _ = make_service()
        with pytest.raises(AppException, match=msg.FUTURE_RECONCILIATION_DATE):
            await service.reconcile(USER_ID, Decimal("100.00"), TODAY + timedelta(days=1))

    async def test_reconcile_positive_difference_creates_adjustment(self):
        # TF09
        service, snap_dao, tx_dao = make_service()
        snap_dao.get_latest.return_value = None
        tx_dao.calculated_balance.return_value = Decimal("100.00")
        tx_dao.create.return_value = Transaction(
            id_transaction=77,
            id_user=USER_ID,
            id_category=None,
            type="adjustment",
            amount=Decimal("25.00"),
            transaction_date=TODAY,
            origin="reconciliation",
        )
        expected_snap = make_snap(sid=5, real="125.00", calc="100.00")
        snap_dao.create.return_value = expected_snap

        snap, adjusted = await service.reconcile(USER_ID, Decimal("125.00"), TODAY)
        assert snap is expected_snap
        assert adjusted is True
        tx_kwargs = tx_dao.create.call_args.kwargs
        assert tx_kwargs["type"] == "adjustment"
        assert tx_kwargs["origin"] == "reconciliation"
        assert tx_kwargs["amount"] == Decimal("25.00")
        assert tx_kwargs["description"] == msg.reconciliation_description(
            Decimal("100.00"), Decimal("125.00")
        )

    async def test_reconcile_negative_difference_uses_custom_description(self):
        # TF10
        service, snap_dao, tx_dao = make_service()
        snap_dao.get_latest.return_value = None
        tx_dao.calculated_balance.return_value = Decimal("100.00")
        tx_dao.create.return_value = Transaction(
            id_transaction=78,
            id_user=USER_ID,
            id_category=None,
            type="adjustment",
            amount=Decimal("-15.00"),
            transaction_date=TODAY,
            origin="reconciliation",
        )
        snap_dao.create.return_value = make_snap(sid=6, real="85.00", calc="100.00")

        _, adjusted = await service.reconcile(USER_ID, Decimal("85.00"), TODAY, "Contanti persi")
        assert adjusted is True
        assert tx_dao.create.call_args.kwargs["amount"] == Decimal("-15.00")
        assert tx_dao.create.call_args.kwargs["description"] == "Contanti persi"

    async def test_reconcile_aligned_balance_creates_no_adjustment(self):
        # TF11 [bound]: difference == 0.00
        service, snap_dao, tx_dao = make_service()
        snap_dao.get_latest.return_value = None
        tx_dao.calculated_balance.return_value = Decimal("150.00")
        snap_dao.create.return_value = make_snap(sid=7, real="150.00", calc="150.00")

        _, adjusted = await service.reconcile(USER_ID, Decimal("150.00"), TODAY)
        assert adjusted is False
        tx_dao.create.assert_not_called()
        assert snap_dao.create.call_args.kwargs["id_adjustment_transaction"] is None

    async def test_reconcile_uses_latest_snapshot_plus_delta(self):
        # TF12: B0 = latest.real_balance + movements after latest.reconciliation_date
        service, snap_dao, tx_dao = make_service()
        latest = make_snap(sid=3, real="300.00", calc="280.00", days_ago=5)
        snap_dao.get_latest.return_value = latest
        tx_dao.calculated_balance.return_value = Decimal("-40.00")
        snap_dao.create.return_value = make_snap(sid=8, real="260.00", calc="260.00")

        _, adjusted = await service.reconcile(USER_ID, Decimal("260.00"), TODAY)
        assert adjusted is False
        tx_dao.calculated_balance.assert_awaited_once_with(
            USER_ID, up_to_date=TODAY, after_date=latest.reconciliation_date
        )

    async def test_get_and_list_reconciliations(self):
        # TF13 [error] missing snapshot & TF14 list history
        service, snap_dao, tx_dao = make_service()
        snap_dao.get_by_id.return_value = None
        with pytest.raises(NotFoundError, match=msg.RECONCILIATION_NOT_FOUND):
            await service.get_reconciliation(USER_ID, 999)

        snaps = [make_snap(sid=2, real="200.00", calc="200.00", days_ago=1)]
        snap_dao.list_by_user.return_value = snaps
        snap_dao.get_latest.return_value = snaps[0]
        tx_dao.calculated_balance.return_value = Decimal("10.00")

        items, current_balance = await service.list_reconciliations(USER_ID)
        assert items == snaps
        assert current_balance == Decimal("210.00")
