"""The forecast algorithm is chosen by configuration (Strategy Pattern, SDD 5.1, RNF_MA_2)."""

import pytest

from app.service.cashflow.forecast_strategy import PercentileStrategy, configured_strategy


def test_default_strategy_is_the_percentile():
    assert isinstance(configured_strategy("percentile"), PercentileStrategy)


def test_unknown_strategy_is_rejected():
    with pytest.raises(ValueError):
        configured_strategy("magic")
