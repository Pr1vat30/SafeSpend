"""Unit test of AuthService designed with Category Partition (TCS, SS1, TC_3.1.x and TC_3.2.x).

Each case is identified by the Test Case ID of the Test Case Specification; categories, choices
and test frames are in the Test Plan (Unit Test Cases → SS1 → AuthService).
"""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.api.dto.profile.schema import RegisterRequest
from app.core.exceptions import ConflictError
from app.service.profile import messages as msg
from app.service.profile import security
from app.service.profile.auth_service import AuthService
from app.service.profile.exceptions import AccountLockedError, UnauthorizedError
from tests.category_partition.fakes import (
    PASSWORD,
    FakeFinancialProfileDAO,
    FakeUserDAO,
    make_user,
)


def registration(**overrides) -> dict:
    data = {
        "name": "Gilberto",
        "surname": "Rossi",
        "email": "gilberto@example.com",
        "password": "abc1234",
        "privacy_accepted": True,
        "disclaimer_accepted": True,
        "is_adult": True,
    }
    data.update(overrides)
    return data


# (Test Case ID, input data, emails already registered, expected outcome)
REGISTER_CASES = [
    ("TC_3.1.1", registration(password="abc1234"), [], ("validation", msg.PASSWORD_TOO_WEAK)),
    ("TC_3.1.2", registration(password="12345678"), [], ("validation", msg.PASSWORD_TOO_WEAK)),
    ("TC_3.1.3", registration(password="abcdefgh"), [], ("validation", msg.PASSWORD_TOO_WEAK)),
    ("TC_3.1.4", registration(password="abcdef12"), [], ("created", "gilberto@example.com")),
    (
        "TC_3.1.5",
        registration(email="Gilberto.Rossi@Example.COM", password=PASSWORD),
        [],
        ("created", "gilberto.rossi@example.com"),
    ),
    (
        "TC_3.1.6",
        registration(email="GILBERTO@example.com", password=PASSWORD),
        ["gilberto@example.com"],
        ("conflict", msg.EMAIL_ALREADY_REGISTERED),
    ),
    (
        "TC_3.1.7",
        registration(email="Gilberto.Rossi@Example.COM", password=PASSWORD, is_adult=False),
        [],
        ("validation", msg.MUST_BE_ADULT),
    ),
]

LOGIN_CASES = [
    # (Test Case ID, email, password, initial attempts, lock offset in minutes or None)
    ("TC_3.2.1", "nessuno@example.com", PASSWORD, 0, None),
    ("TC_3.2.2", "gilberto@example.com", PASSWORD, 2, None),
    ("TC_3.2.3", "gilberto@example.com", "Sbagliata1", 2, None),
    ("TC_3.2.4", "gilberto@example.com", "Sbagliata1", 4, None),
    ("TC_3.2.5", "gilberto@example.com", PASSWORD, 0, 10),
    ("TC_3.2.6", "gilberto@example.com", PASSWORD, 0, -1),
]


class TestAuthService:
    @pytest.mark.parametrize(
        ("tc", "data", "existing", "expected"), REGISTER_CASES, ids=[c[0] for c in REGISTER_CASES]
    )
    async def test_register(self, tc, data, existing, expected):
        users = FakeUserDAO(*(make_user(id_user=200 + n, email=e) for n, e in enumerate(existing)))
        profiles = FakeFinancialProfileDAO()
        service = AuthService(users, profiles)
        kind, value = expected

        if kind == "validation":
            with pytest.raises(ValidationError, match=value):
                RegisterRequest(**data)
            assert users.created == []
            return

        request = RegisterRequest(**data)
        if kind == "conflict":
            with pytest.raises(ConflictError, match=value):
                await service.register(request)
            assert users.created == []
            return

        user = await service.register(request)
        assert user.email == value
        assert user.password.startswith("$argon2")
        assert security.verify_password(data["password"], user.password)
        assert user.privacy_accepted_at is not None and user.disclaimer_accepted_at is not None
        assert [p.id_user for p in profiles.created] == [user.id_user]

    @pytest.mark.parametrize(
        ("tc", "email", "password", "attempts", "lock_minutes"),
        LOGIN_CASES,
        ids=[c[0] for c in LOGIN_CASES],
    )
    async def test_login(self, tc, email, password, attempts, lock_minutes):
        now = datetime.now(UTC)
        locked_until = None if lock_minutes is None else now + timedelta(minutes=lock_minutes)
        user = make_user(failed_login_attempts=attempts, locked_until=locked_until)
        users = FakeUserDAO(user)
        service = AuthService(users, FakeFinancialProfileDAO())

        if tc == "TC_3.2.1":  # SC1: unknown email → same error as a wrong password
            with pytest.raises(UnauthorizedError, match=msg.INVALID_CREDENTIALS):
                await service.login(email, password)
            return

        if tc in ("TC_3.2.2", "TC_3.2.6"):  # correct password, not locked or lock expired
            token = await service.login(email, password)
            assert token.token_type == "bearer" and token.expires_in == 3600
            assert security.decode_access_token(token.access_token).id_user == user.id_user
            assert user.failed_login_attempts == 0 and user.locked_until is None
            return

        if tc == "TC_3.2.3":  # wrong password, attempts 0–3
            with pytest.raises(UnauthorizedError, match=msg.INVALID_CREDENTIALS):
                await service.login(email, password)
            assert user.failed_login_attempts == attempts + 1
            assert user.locked_until is None
            assert users.commits == 1  # saved although the request fails
            return

        if tc == "TC_3.2.4":  # fifth consecutive failure
            with pytest.raises(AccountLockedError):
                await service.login(email, password)
            assert user.failed_login_attempts == 0
            assert (
                now + timedelta(minutes=14)
                < user.locked_until
                <= datetime.now(UTC) + timedelta(minutes=15)
            )
            assert users.commits == 1
            return

        # TC_3.2.5: account locked, even the right password is refused
        with pytest.raises(AccountLockedError):
            await service.login(email, password)
        assert user.locked_until == locked_until
