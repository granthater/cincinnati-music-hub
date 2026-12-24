"""The rules for open dates, requests, and shows. Callers commit."""
from app.models import OpenDate


def close_date(open_date: OpenDate) -> None:
    """Take a date off the calendar for good."""
    open_date.status = "closed"
