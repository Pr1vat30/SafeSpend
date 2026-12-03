"""Fixtures of the assistant tests on PostgreSQL: they reuse the profile and simulation ones."""

from tests.profile.conftest import api, engine, sql, user  # noqa: F401  (pytest fixtures)
from tests.simulation.conftest import finances, monthly_income  # noqa: F401
