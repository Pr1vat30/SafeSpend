"""Test stubs of the SS1 DAOs: in-memory replacements, so each class is tested in isolation
(unit testing with test stubs and test drivers, Bruegge & Dutoit cap. 11)."""

from datetime import UTC, date, datetime
from decimal import Decimal

from app.models.profile.profile_model import FinancialProfile, User
from app.service.profile import security

PASSWORD = "Password123"


def make_user(
    id_user: int = 101,
    email: str = "gilberto@example.com",
    password: str = PASSWORD,
    failed_login_attempts: int = 0,
    locked_until: datetime | None = None,
) -> User:
    now = datetime.now(UTC)
    return User(
        id_user=id_user,
        name="Gilberto",
        surname="Rossi",
        email=email,
        password=security.hash_password(password),
        privacy_accepted_at=now,
        disclaimer_accepted_at=now,
        failed_login_attempts=failed_login_attempts,
        locked_until=locked_until,
        created_at=now,
    )


def make_profile(id_user: int = 101) -> FinancialProfile:
    return FinancialProfile(
        id_user=id_user,
        safety_buffer=Decimal("0.00"),
        horizon_days=30,
        estimated_variable_expenses=None,
        ai_consent=False,
        updated_at=datetime.now(UTC),
    )


class FakeUserDAO:
    def __init__(self, *users: User):
        self.users = {u.id_user: u for u in users}
        self.created: list[User] = []
        self.deleted: list[int] = []
        self.commits = 0

    async def get_by_id(self, id_user: int) -> User | None:
        return self.users.get(id_user)

    async def get_by_email(self, email: str) -> User | None:
        return next((u for u in self.users.values() if u.email == email), None)

    async def create(self, user: User) -> User:
        user.id_user = max(self.users, default=100) + 1
        user.created_at = datetime.now(UTC)
        user.failed_login_attempts = 0
        self.users[user.id_user] = user
        self.created.append(user)
        return user

    async def update(self, user: User) -> User:
        return user

    async def delete(self, id_user: int) -> None:
        self.deleted.append(id_user)
        self.users.pop(id_user, None)

    async def commit_now(self) -> None:
        self.commits += 1


class FakeFinancialProfileDAO:
    def __init__(self, *profiles: FinancialProfile):
        self.profiles = {p.id_user: p for p in profiles}
        self.created: list[FinancialProfile] = []

    async def get(self, id_user: int) -> FinancialProfile | None:
        return self.profiles.get(id_user)

    async def create(self, profile: FinancialProfile) -> FinancialProfile:
        self.profiles[profile.id_user] = profile
        self.created.append(profile)
        return profile

    async def update(self, profile: FinancialProfile) -> FinancialProfile:
        return profile


class FakeBalanceSnapshotReader:
    def __init__(self, has_snapshot: bool = False):
        self.snapshots: list[tuple[int, Decimal, date]] = []
        self._existing = has_snapshot

    async def has_snapshot(self, id_user: int) -> bool:
        return self._existing or any(s[0] == id_user for s in self.snapshots)

    async def create_first_snapshot(self, id_user: int, balance: Decimal, on: date) -> None:
        self.snapshots.append((id_user, balance, on))


class FakeExportDAO:
    async def rows(self, table: str, id_user: int) -> list[dict]:
        return []
