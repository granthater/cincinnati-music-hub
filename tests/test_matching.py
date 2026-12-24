from datetime import time

import pytest
from alembic import command
from sqlalchemy import text

from app.db import make_engine, migration_config, run_migrations
from app.models import OpenDate
from tests.factories import in_days, make_band, make_date, make_request, make_show, make_venue

DETAILS = {
    "genres": "Punk, Hip-Hop, punk", "pay_type": "door", "pay_amount": "70", "set_minutes": "45",
    "start_time": "20:30", "ages": "21+", "notes": "Load in at six",
}


@pytest.fixture
def venue(login, db):
    browser = login("v@example.com", "venue")
    venue = make_venue(db, "Our Hall", email="v@example.com", address="1 Example St")
    venue.browser = browser
    return venue


@pytest.fixture
def band(login, db):
    browser = login("b@example.com", "band")
    band = make_band(db, "Our Band", email="b@example.com", genres="punk,hip hop", looking_for="booking shows")
    band.browser = browser
    return band


# Structured dates


def test_date_details_are_saved_shown_and_editable(venue, client, db):
    day = {"date": in_days(5).isoformat()}
    venue.browser.post("/my/venue/dates", data=DETAILS | day)
    saved = db.query(OpenDate).one()
    assert (saved.genres, saved.pay_type, saved.pay_amount) == ("punk,hip-hop", "door", 70)
    assert (saved.set_minutes, saved.start_time, saved.ages) == (45, time(20, 30), "21+")
    for path in ("/find-a-show", f"/venues/{venue.id}"):
        page = client.get(path).text
        assert "70% of the door · 8:30 PM start · 45-minute set · 21+" in page
        assert "<li>hip-hop</li>" in page and "Load in at six" in page
    form = venue.browser.get(f"/my/venue/dates/{saved.id}").text
    assert 'value="20:30"' in form and 'value="punk, hip-hop"' in form
    venue.browser.post(f"/my/venue/dates/{saved.id}", data=day | {"pay_type": "flat", "pay_amount": "200"})
    db.expire_all()
    assert (saved.pay, saved.genres, saved.start_time, saved.ages) == ("$200 flat fee", "", None, "")


@pytest.mark.parametrize(
    "change",
    [
        {"pay_amount": "101"}, {"pay_amount": "half"}, {"pay_type": "flat", "pay_amount": "0"},
        {"pay_type": ""}, {"pay_type": "tips"}, {"set_minutes": "-5"}, {"start_time": "25:00"},
        {"start_time": "late"}, {"genres": "x" * 301},
    ],
)
def test_bad_date_details_are_explained(venue, db, change):
    data = DETAILS | {"date": in_days(5).isoformat()} | change
    response = venue.browser.post("/my/venue/dates", data=data)
    assert response.status_code == 400
    assert "Load in at six" in response.text  # what they typed is still there
    assert db.query(OpenDate).count() == 0


@pytest.mark.parametrize(
    "pay_type,amount,expected",
    [("flat", 1500, "$1,500 flat fee"), ("flat", None, "Flat fee"), ("door", None, "Door split"), ("tips", None, "Tips"), ("", None, "")],
)
def test_pay_wording(pay_type, amount, expected):
    assert OpenDate(pay_type=pay_type, pay_amount=amount).pay == expected


def test_upgrade_keeps_dates_that_already_have_requests(tmp_path):
    url = f"sqlite:///{(tmp_path / 'old.db').as_posix()}"
    command.upgrade(migration_config(url), "0001")
    engine = make_engine(url)
    with engine.begin() as db:
        for sql in (
            "INSERT INTO users VALUES (1,'v@x.com','x','venue','2026-01-01'), (2,'b@x.com','x','band','2026-01-01')",
            "INSERT INTO venue_profiles VALUES (1,1,'V','',NULL,'','[]','approved')",
            "INSERT INTO band_profiles VALUES (1,2,'B','','','','[]','','','approved')",
            "INSERT INTO open_dates (id,venue_id,date,notes,status) VALUES (1,1,'2027-01-01','Old notes','requested')",
            "INSERT INTO show_requests VALUES (1,1,1,'Hi','pending','2026-01-01')",
        ):
            db.execute(text(sql))
    run_migrations(url)
    with engine.connect() as db:
        assert db.execute(text("SELECT notes, genres, pay_type, ages, start_time FROM open_dates")).one() == ("Old notes", "", "", "", None)
        assert db.scalar(text("SELECT count(*) FROM show_requests")) == 1
    command.downgrade(migration_config(url), "0001")
    engine.dispose()


# Matching dates and bands


def test_band_sees_dates_that_suit_it(band, db):
    hall = make_venue(db, "Hall")
    make_date(db, hall, 3, notes="ANYTHING")
    make_date(db, hall, 9, genres="hip-hop,jazz", notes="MATCH")
    make_date(db, hall, 4, genres="jazz", notes="WRONG-GENRE")
    make_date(db, hall, 5, genres="punk rock", notes="PARTIAL")
    make_date(db, make_venue(db, status="pending"), 6, genres="punk", notes="HIDDEN")
    make_date(db, hall, 7, genres="punk", notes="TAKEN", status="booked")
    make_show(db, band, make_venue(db), days=8)
    make_date(db, hall, 8, genres="punk", notes="BUSY")
    make_request(db, band, make_date(db, hall, 10, genres="punk", notes="ASKED"), status="declined")
    page = band.browser.get("/my/matching-dates").text
    assert "Matches hip-hop · free that night" in page
    assert "Open to any genre · free that night" in page
    assert page.index("MATCH") < page.index("ANYTHING")  # a genre match beats an earlier date
    for hidden in ("WRONG-GENRE", "PARTIAL", "HIDDEN", "TAKEN", "BUSY", "ASKED"):
        assert hidden not in page


def test_band_is_told_how_to_get_better_matches(login, db):
    browser = login("new@example.com", "band")
    assert "Create your band profile" in browser.get("/my/matching-dates").text
    make_band(db, email="new@example.com", status="pending")
    make_date(db, make_venue(db))
    page = browser.get("/my/matching-dates").text
    assert "Add your genres" in page and "booking shows" in page and "waiting for an admin" in page
    assert "/request" not in page  # it can't ask until it's approved


def test_venue_sees_bands_that_suit_a_date(venue, band, db):
    booking = {"looking_for": "booking shows"}
    make_band(db, "Aardvark One", genres="punk", **booking)
    make_band(db, "Jazz Cats", genres="jazz", **booking)
    make_band(db, "Not Booking", genres="punk", looking_for="collab")
    make_band(db, "Pending Punks", genres="punk", status="pending", **booking)
    make_show(db, make_band(db, "Busy Band", genres="punk", **booking), make_venue(db), days=5)
    open_date = make_date(db, venue, 5, genres="punk,hip-hop")
    make_request(db, make_band(db, "Already Asked", genres="punk", **booking), open_date)
    page = venue.browser.get(f"/my/venue/dates/{open_date.id}/bands").text
    assert "Matches punk, hip-hop · free that night" in page
    assert page.index("Our Band") < page.index("Aardvark One")  # more shared genres first
    for hidden in ("Jazz Cats", "Not Booking", "Pending Punks", "Busy Band", "Already Asked"):
        assert hidden not in page


def test_matches_are_private_to_the_right_account(venue, band, login, client, db):
    open_date = make_date(db, venue)
    url = f"/my/venue/dates/{open_date.id}/bands"
    other_venue = login("v2@example.com", "venue")
    make_venue(db, email="v2@example.com")
    assert other_venue.get(url).status_code == 404
    assert band.browser.get(url).status_code == 403
    assert venue.browser.get("/my/matching-dates").status_code == 403
    assert client.get(url).url.path == "/login"


def test_no_matches_for_a_booked_date(venue, db):
    open_date = make_date(db, venue, status="booked")
    assert venue.browser.get(f"/my/venue/dates/{open_date.id}/bands").url.path == "/my/venue/dates"


# Show pages


def test_show_page_has_details_and_a_share_preview(client, db):
    band = make_band(
        db, 'The "Quotes"', genres="punk", bio="Loud.", links=["https://example.com/ep"],
        photo_url="https://example.com/p.jpg",
    )
    show = make_show(db, band, make_venue(db, "Big Hall", address="1 Example St"))
    open_date = show.request.open_date
    open_date.start_time, open_date.ages, open_date.notes = time(20), "18+", "SECRET PAY"
    open_date.pay_type, open_date.pay_amount = "flat", 975
    db.commit()
    page = client.get(f"/shows/{show.id}").text
    assert '<meta property="og:title" content="The &#34;Quotes&#34; at Big Hall">' in page
    assert '<meta property="og:image" content="https://example.com/p.jpg">' in page
    description = page.split('og:description" content="')[1].split('"')[0]
    assert description.endswith(", 8 PM · 1 Example St · punk · 18+")
    assert "Loud." in page and "https://example.com/ep" in page
    assert "SECRET PAY" not in page and "975" not in page  # the deal stays off the fans' page
    assert "already happened" not in page
    assert f"/shows/{show.id}" in client.get("/calendar").text
    assert f"/shows/{show.id}" in client.get(f"/bands/{band.id}").text


def test_show_page_without_optional_details(client, db):
    show = make_show(db, make_band(db), make_venue(db), days=-3)
    page = client.get(f"/shows/{show.id}").text
    assert "already happened" in page
    assert "og:image" not in page and "None" not in page


def test_show_page_is_404_when_missing_or_hidden(client, db):
    hidden = make_show(db, make_band(db, status="removed"), make_venue(db))
    assert client.get(f"/shows/{hidden.id}").status_code == 404
    assert client.get("/shows/999").status_code == 404


def test_band_gets_the_show_link_after_booking(venue, band, db):
    request = make_request(db, band, make_date(db, venue, status="requested"))
    venue.browser.post(f"/requests/{request.id}/accept")
    assert 'href="/shows/1"' in band.browser.get("/my/requests").text
