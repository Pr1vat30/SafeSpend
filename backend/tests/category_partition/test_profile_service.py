"""Unit test of ProfileService designed with Category Partition (TCS, SS1, TC_3.3.x and TC_3.4.x).

Categories, choices and test frames are in the Test Plan (Unit Test Cases → SS1 → ProfileService).
"""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.api.dto.profile.schema import InitialSetupRequest
from app.core.exceptions import ConflictError
from app.service.profile import messages as msg
from app.service.profile.exceptions import UnauthorizedError
from app.service.profile.profile_service import ProfileService, today_rome
from tests.category_partition.fakes import (
    PASSWORD,
    FakeBalanceSnapshotReader,
    FakeExportDAO,
    FakeFinancialProfileDAO,
    FakeUserDAO,
    make_profile,
    make_user,
)


def build(has_snapshot: bool = False):
    user = make_user()
    users = FakeUserDAO(user)
    profiles = FakeFinancialProfileDAO(make_profile(user.id_user))
    snapshots = FakeBalanceSnapshotReader(has_snapshot)
    service = ProfileService(users, profiles, snapshots, FakeExportDAO())
    return service, user, users, profiles, snapshots


# (Test Case ID, current_balance, safety_buffer, estimate, snapshot already present, expected)
SETUP_CASES = [
    ("TC_3.3.1", "1000.00", "300.00", None, True, ("conflict", msg.SETUP_ALREADY_DONE)),
    ("TC_3.3.2", "1000.00", "-1.00", None, False, ("validation", msg.AMOUNT_NOT_NEGATIVE)),
    ("TC_3.3.3", "1000.00", "300.123", None, False, ("validation", msg.AMOUNT_TWO_DECIMALS)),
    ("TC_3.3.4", "1250.40", "0.00", None, False, ("ok", None)),
    ("TC_3.3.5", "-50.00", "300.50", "400.00", False, ("ok", None)),
]

DELETE_CASES = [
    ("TC_3.4.1", PASSWORD, True),
    ("TC_3.4.2", "Sbagliata1", False),
]


class TestProfileService:
    @pytest.mark.parametrize(
        ("tc", "balance", "buffer", "estimate", "has_snapshot", "expected"),
        SETUP_CASES,
        ids=[c[0] for c in SETUP_CASES],
    )
    async def test_initial_setup(self, tc, balance, buffer, estimate, has_snapshot, expected):
        service, user, _, profiles, snapshots = build(has_snapshot)
        kind, message = expected
        data = {
            "current_balance": Decimal(balance),
            "safety_buffer": Decimal(buffer),
            "estimated_variable_expenses": None if estimate is None else Decimal(estimate),
        }

        if kind == "validation":
            with pytest.raises(ValidationError, match=message):
                InitialSetupRequest(**data)
            return

        request = InitialSetupRequest(**data)
        if kind == "conflict":
            with pytest.raises(ConflictError, match=message):
                await service.initial_setup(user, request)
            assert snapshots.snapshots == []
            return

        result = await service.initial_setup(user, request)
        assert snapshots.snapshots == [(user.id_user, Decimal(balance), today_rome())]
        profile = profiles.profiles[user.id_user]
        assert profile.safety_buffer == Decimal(buffer)
        assert profile.estimated_variable_expenses == data["estimated_variable_expenses"]
        assert result.setup_completed is True

    @pytest.mark.parametrize(
        ("tc", "password", "deleted"), DELETE_CASES, ids=[c[0] for c in DELETE_CASES]
    )
    async def test_delete_account(self, tc, password, deleted):
        service, user, users, _, _ = build()

        if deleted:
            await service.delete_account(user, password)
            assert users.deleted == [user.id_user]
        else:
            with pytest.raises(UnauthorizedError, match=msg.WRONG_PASSWORD):
                await service.delete_account(user, password)
            assert users.deleted == []
