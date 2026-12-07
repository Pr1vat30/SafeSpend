"""Strategy Pattern of the variable-expense forecast (SDD 5.1, RNF_MA_2).

Every algorithm implements ForecastStrategy; the one used by the ForecastEngine is chosen with
the FORECAST_STRATEGY setting (default: percentile, RF_PRE_1).
"""

from abc import ABC, abstractmethod
from decimal import ROUND_HALF_UP, Decimal


class ForecastStrategy(ABC):
    @abstractmethod
    def estimate(self, daily_expenses: list[Decimal]) -> Decimal:
        """Estimate daily spending for one category from its observed daily totals."""
        ...


class PercentileStrategy(ForecastStrategy):
    def estimate(self, daily_expenses: list[Decimal]) -> Decimal:
        if not daily_expenses:
            raise ValueError("At least one observed day is required.")

        ordered = sorted(daily_expenses)
        position = Decimal("0.75") * (len(ordered) - 1)

        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        fraction = position - lower

        estimate = ordered[lower] + fraction * (ordered[upper] - ordered[lower])
        return estimate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


STRATEGIES: dict[str, type[ForecastStrategy]] = {"percentile": PercentileStrategy}


def configured_strategy(name: str) -> ForecastStrategy:
    """The strategy named by the configuration; adding an algorithm means adding it here."""
    try:
        return STRATEGIES[name]()
    except KeyError:
        raise ValueError(f"Unknown forecast strategy: {name!r}") from None
