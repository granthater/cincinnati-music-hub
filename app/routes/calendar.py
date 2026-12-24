from datetime import timedelta
from itertools import groupby

from fastapi import APIRouter, Request

from app.listings import confirmed_shows
from app.models import Show
from app.web import DB, render, today

router = APIRouter()


def by_week(shows: list[Show]) -> list[tuple]:
    """Group date-ordered shows into (Monday, shows) pairs."""
    weeks = groupby(shows, key=lambda show: show.date - timedelta(days=show.date.weekday()))
    return [(monday, list(group)) for monday, group in weeks]


@router.get("/calendar")
def calendar(request: Request, db: DB):
    shows = db.scalars(confirmed_shows()).all()
    upcoming = [show for show in shows if show.date >= today()]
    past = [show for show in shows if show.date < today()]
    return render(
        request, "calendar.html", upcoming=by_week(upcoming), past=by_week(past)[::-1]
    )
