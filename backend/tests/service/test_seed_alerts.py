"""The seed prepares the alerts of the demo users it creates (RF_CG_3, TST-04).

`_prepare_alerts` saves yesterday's daily STS (reference of condition (c)) and runs the alert
checks once, so the scenarios of Chiara and Marco work right after the seed.
"""

from datetime import date
from decimal import Decimal

from app.core import seed
from app.service.alert.alert_rules import ProjectionSnapshot

TODAY = date(2026, 12, 10)


def snapshot(daily_sts: str) -> ProjectionSnapshot:
    return ProjectionSnapshot(
        minimum_balance=Decimal("148.08"),
        critical_date=date(2026, 12, 15),
        daily_safe_to_spend=Decimal(daily_sts),
        risk_level="Attenzione",
        safety_buffer=Decimal("200.00"),
    )


class FakeSession:
    def __init__(self, log: list):
        self.log = log

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def commit(self):
        self.log.append("commit")


def install(monkeypatch, projections: dict[int, ProjectionSnapshot | None], engine_ready=True):
    log: list = []

    class FakeStsDAO:
        def __init__(self, _session):
            pass

        async def save(self, user_id, sts_date, daily_sts):
            log.append(("save", user_id, sts_date, daily_sts))

    def fake_make_projector(_session):
        if not engine_ready:
            return None

        async def project(user_id, as_of):
            assert as_of == TODAY
            return projections[user_id]

        return project

    async def fake_refresh(user_id):
        log.append(("refresh", user_id))

    monkeypatch.setattr(seed, "AsyncSessionLocal", lambda: FakeSession(log))
    monkeypatch.setattr(seed, "DailyStsDAO", FakeStsDAO)
    monkeypatch.setattr(seed, "make_projector", fake_make_projector)
    monkeypatch.setattr(seed, "refresh_user_alerts", fake_refresh)
    return log


async def test_saves_yesterday_sts_then_checks_the_alerts(monkeypatch):
    log = install(monkeypatch, {1: snapshot("5.94"), 2: snapshot("0.00")})

    await seed._prepare_alerts([1, 2], TODAY)

    assert log == [
        ("save", 1, date(2026, 12, 9), Decimal("5.94")),
        "commit",
        ("refresh", 1),
        ("save", 2, date(2026, 12, 9), Decimal("0.00")),
        "commit",
        ("refresh", 2),
    ]


async def test_user_without_projection_is_skipped(monkeypatch):
    log = install(monkeypatch, {1: None, 2: snapshot("21.06")})

    await seed._prepare_alerts([1, 2], TODAY)

    assert log == [("save", 2, date(2026, 12, 9), Decimal("21.06")), "commit", ("refresh", 2)]


async def test_without_cash_flow_engine_nothing_is_done(monkeypatch):
    log = install(monkeypatch, {1: snapshot("5.94")}, engine_ready=False)

    await seed._prepare_alerts([1], TODAY)

    assert log == []
