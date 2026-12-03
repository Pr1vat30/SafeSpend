"""The Scheduler runs every daily check, in the order of SDD 4.2 (runDailyChecks)."""

from datetime import date

from app.service.scheduler import run
from app.service.scheduler.scheduler_service import SchedulerReport

DAY = date(2026, 12, 2)


async def test_daily_cycle_runs_every_check_in_order(monkeypatch):
    calls: list[str] = []

    async def fake_run_daily(_unit_of_work):
        calls.append("occurrences")
        return SchedulerReport(day=DAY)

    def recorder(name):
        async def check(today):
            assert today == DAY
            calls.append(name)

        return check

    monkeypatch.setattr(run, "run_daily", fake_run_daily)
    monkeypatch.setattr("app.service.alert.alert_job.run_alert_checks", recorder("alerts"))
    monkeypatch.setattr("app.service.scheduler.periodic_checks.run_goal_checks", recorder("goals"))
    monkeypatch.setattr(
        "app.service.scheduler.periodic_checks.run_achievement_checks", recorder("achievements")
    )

    await run._daily_cycle()

    assert calls == ["occurrences", "goals", "alerts", "achievements"]
