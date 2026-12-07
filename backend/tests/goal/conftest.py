"""Fixtures of the goal tests: they reuse the profile and simulation ones (database, user)."""

from tests.profile.conftest import api, engine, sql, user  # noqa: F401  (pytest fixtures)
from tests.simulation.conftest import finances  # noqa: F401
