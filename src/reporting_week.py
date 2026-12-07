"""The last completed Saturday–Friday reporting period (local calendar dates)."""
from datetime import date, timedelta


def previous_week(today: date) -> date:
    return today - timedelta(days=(today.weekday() - 5) % 7 + 7)
