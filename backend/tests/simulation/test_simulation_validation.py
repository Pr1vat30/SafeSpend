"""Unit tests of the simulation input, designed with Category Partition (RNF_OP_1). No database.

Amount (RF_PRE_2) — categories:
  sign: negative | zero | positive
  decimals: 0 | 1–2 | > 2
  special values: NaN, Infinity, too large for NUMERIC(12,2)
Date (RF_PRE_2) — categories, checked against the horizon by the simulator:
  before today | today | inside | last day of the horizon | after the horizon
"""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.api.dto.simulation.schema import SimulationRequest
from app.service.simulation import messages as msg
from app.service.simulation.whatif_simulator import SimulationInputError, WhatIfSimulator

TODAY = date(2026, 11, 20)


def _request(amount: str) -> SimulationRequest:
    return SimulationRequest(amount=Decimal(amount), expense_date=TODAY, id_category=1)


@pytest.mark.parametrize("amount", ["0.01", "1", "180", "180.5", "9999999999.99"])
def test_amount_valid(amount):
    assert _request(amount).amount == Decimal(amount)


@pytest.mark.parametrize(
    ("amount", "message"),
    [
        ("0", msg.AMOUNT_NOT_POSITIVE),
        ("0.00", msg.AMOUNT_NOT_POSITIVE),
        ("-0.01", msg.AMOUNT_NOT_POSITIVE),
        ("-180", msg.AMOUNT_NOT_POSITIVE),
        ("10000000000", msg.AMOUNT_NOT_POSITIVE),
        ("180.123", msg.AMOUNT_TWO_DECIMALS),
    ],
)
def test_amount_invalid(amount, message):
    with pytest.raises(ValidationError, match=message):
        _request(amount)


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "-Infinity"])
def test_amount_not_a_number(amount):
    with pytest.raises(ValidationError):  # rejected by Pydantic before our validator
        _request(amount)


@pytest.mark.parametrize(
    ("expense_date", "horizon_days"),
    [
        (TODAY, 30),  # today
        (date(2026, 12, 5), 30),  # inside
        (date(2026, 12, 19), 30),  # last day of a 30-day horizon
        (date(2027, 2, 17), 90),  # last day of a 90-day horizon
    ],
)
def test_date_inside_the_horizon(expense_date, horizon_days):
    WhatIfSimulator._check_date(expense_date, TODAY, horizon_days)


@pytest.mark.parametrize(
    ("expense_date", "horizon_days"),
    [
        (date(2026, 11, 19), 30),  # yesterday
        (date(2026, 12, 20), 30),  # day after the horizon
        (date(2027, 2, 18), 90),
    ],
)
def test_date_outside_the_horizon(expense_date, horizon_days):
    with pytest.raises(SimulationInputError, match=msg.DATE_OUT_OF_HORIZON):
        WhatIfSimulator._check_date(expense_date, TODAY, horizon_days)


def test_scenario_is_only_in_memory():
    scenario = WhatIfSimulator.create_scenario(_request("180"))
    assert (scenario.amount, scenario.expense_date) == (Decimal("180"), TODAY)
