"""Fixtures of the achievement tests: they reuse the profile and simulation ones."""

from tests.profile.conftest import api, engine, sql, user  # noqa: F401  (pytest fixtures)
from tests.simulation.conftest import finances  # noqa: F401
