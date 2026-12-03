"""The system's reference time zone (RNF_AF_6): "today" is always the day in Europe/Rome."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")


def today_rome() -> date:
    """Today's date in Europe/Rome, the reference time zone of the system."""
    return datetime.now(ROME).date()
