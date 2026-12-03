"""Check of the assistant's answers before they are shown (RNF_AF_7, RNF_AF_5).

Every numeric value of the text (amount, date, percentage) must appear in the results of the
functions invoked for this answer. Recognised formats:
- dates: 30/11/2026, 30/11, 2026-11-30, "30 novembre 2026", "30 novembre";
- numbers: 180, 180,00, 1.234,56, 180.5, -50 (signs are ignored: "saldo negativo di 50 €").
A bare day ("dopo lo stipendio del 27", SC_RF_PRE_5) and a bare year are accepted when they
belong to a date of the results.
"""

import re
from collections.abc import Iterable, Mapping
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

_MONTHS = {
    name: number
    for number, name in enumerate(
        (
            "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre "
            "novembre dicembre"
        ).split(),
        start=1,
    )
}
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_SLASH_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")
_TEXT_DATE = re.compile(
    r"\b(\d{1,2})°?\s+(" + "|".join(_MONTHS) + r")(?:\s+(\d{4}))?\b", re.IGNORECASE
)
_NUMBER = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?")
_THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+")


class AllowedValues:
    """Numbers and dates found in the function results of one answer."""

    def __init__(self, payloads: Iterable[Mapping[str, Any]]):
        self.numbers: set[Decimal] = set()
        self.dates: set[date] = set()
        for payload in payloads:
            self._collect(payload)
        self.day_months = {(d.day, d.month) for d in self.dates}
        # A bare day or year of a known date ("lo stipendio del 27").
        self.numbers |= {Decimal(d.day) for d in self.dates} | {Decimal(d.year) for d in self.dates}

    def _collect(self, value: Any) -> None:
        if isinstance(value, Mapping):
            for item in value.values():
                self._collect(item)
        elif isinstance(value, list | tuple):
            for item in value:
                self._collect(item)
        elif isinstance(value, bool):
            return
        elif isinstance(value, int | float | Decimal):
            self.numbers.add(abs(Decimal(str(value))))
        elif isinstance(value, str):
            if _ISO_DATE.fullmatch(value):
                try:
                    self.dates.add(date.fromisoformat(value))
                except ValueError:
                    pass
            else:
                number = _to_decimal(value)
                if number is not None:
                    self.numbers.add(abs(number))


def unverified_values(text: str, allowed: AllowedValues) -> list[str]:
    """The values of `text` that do not appear in the results (empty list: answer verified)."""
    wrong: list[str] = []
    remaining = text

    def check_dates(pattern: re.Pattern, parse) -> None:
        nonlocal remaining
        for match in pattern.finditer(remaining):
            if not parse(match):
                wrong.append(match.group(0))
        remaining = pattern.sub(" ", remaining)

    check_dates(_ISO_DATE, lambda m: _known_date(allowed, m[1], m[2], m[3]))
    check_dates(_SLASH_DATE, lambda m: _known_date(allowed, m[3], m[2], m[1]))
    check_dates(_TEXT_DATE, lambda m: _known_date(allowed, m[3], _MONTHS[m[2].lower()], m[1]))

    for match in _NUMBER.finditer(remaining):
        number = _to_decimal(match.group(0))
        if number is None or abs(number) not in allowed.numbers:
            wrong.append(match.group(0))
    return wrong


def _known_date(allowed: AllowedValues, year, month, day) -> bool:
    try:
        day, month = int(day), int(month)
        if year is None:
            return (day, month) in allowed.day_months
        year = int(year)
        return date(year + 2000 if year < 100 else year, month, day) in allowed.dates
    except ValueError:
        return False


def _to_decimal(token: str) -> Decimal | None:
    token = token.strip()
    if "," in token:
        token = token.replace(".", "").replace(",", ".")
    elif _THOUSANDS.fullmatch(token):
        token = token.replace(".", "")
    try:
        number = Decimal(token)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None
