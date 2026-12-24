from datetime import date

from app.models import Show
from app.routes.calendar import by_week
from tests.factories import make_band, make_show, make_venue


def test_by_week_starts_on_monday():
    sunday, monday, tuesday = (Show(date=date(2027, 1, d)) for d in (3, 4, 5))
    assert by_week([sunday, monday, tuesday]) == [
        (date(2026, 12, 28), [sunday]),
        (date(2027, 1, 4), [monday, tuesday]),
    ]


def test_calendar_shows_confirmed_shows_with_links(client, db):
    band, venue = make_band(db, "Loud Band"), make_venue(db, "Big Hall")
    make_show(db, band, venue, days=3)
    make_show(db, band, venue, days=30)
    page = client.get("/calendar").text
    assert page.count("Week of") == 2
    assert f'<a href="/bands/{band.id}">Loud Band</a>' in page
    assert f'<a href="/venues/{venue.id}">Big Hall</a>' in page
    assert "Past shows" not in page


def test_past_shows_are_kept_separately(client, db):
    make_show(db, make_band(db, "Old News"), make_venue(db), days=-20)
    page = client.get("/calendar").text
    assert "No upcoming shows yet." in page
    assert page.index("Past shows") < page.index("Old News")


def test_shows_with_a_removed_profile_are_hidden(client, db):
    make_show(db, make_band(db, "Gone", status="removed"), make_venue(db))
    make_show(db, make_band(db, "Fine"), make_venue(db, "Shut", status="removed"))
    page = client.get("/calendar").text
    assert "Gone" not in page and "Shut" not in page
