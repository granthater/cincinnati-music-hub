import threading

import pytest
from sqlalchemy.orm import sessionmaker

from app import booking
from app.db import Base, make_engine
from app.models import OpenDate, Show, ShowRequest
from tests.factories import in_days, make_band, make_date, make_request, make_venue


@pytest.fixture
def band(login, db):
    browser = login("b@example.com", "band")
    band = make_band(db, "Our Band", email="b@example.com")
    band.browser = browser
    return band


@pytest.fixture
def venue(login, db):
    browser = login("v@example.com", "venue")
    venue = make_venue(db, "Our Hall", email="v@example.com")
    venue.browser = browser
    return venue


def ask(browser, open_date, message="We'd love to play", songs=""):
    return browser.post(f"/open-dates/{open_date.id}/request", data={"message": message, "songs": songs})


def test_band_requests_a_date(band, venue, db):
    open_date = make_date(db, venue)
    assert f"/open-dates/{open_date.id}/request" in band.browser.get("/find-a-show").text
    response = ask(band.browser, open_date, songs="https://example.com/ep")
    assert response.url.path == "/my/requests"
    assert "Request sent to Our Hall." in response.text
    request = db.query(ShowRequest).one()
    assert (request.band_id, request.status) == (band.id, "pending")
    assert request.message == "We'd love to play\n\nSongs or link: https://example.com/ep"
    db.expire_all()
    assert open_date.status == "requested"
    assert "https://example.com/ep" in venue.browser.get("/my/venue/requests").text
    assert "You asked for this" in band.browser.get("/find-a-show").text


@pytest.mark.parametrize("message", ["", "   ", "x" * 2001])
def test_request_needs_a_reasonable_message(band, venue, db, message):
    assert ask(band.browser, make_date(db, venue), message).status_code == 400
    assert db.query(ShowRequest).count() == 0


@pytest.mark.parametrize("status", ["pending", "removed"])
def test_unapproved_band_cannot_request(login, venue, db, status):
    browser = login("new@example.com", "band")
    make_band(db, email="new@example.com", status=status)
    response = ask(browser, make_date(db, venue))
    assert response.status_code == 400
    assert "approval" in response.text
    assert db.query(ShowRequest).count() == 0


def test_band_without_a_profile_is_sent_to_make_one(login, venue, db):
    open_date = make_date(db, venue)
    browser = login("new@example.com", "band")
    assert browser.get(f"/open-dates/{open_date.id}/request").url.path == "/my/band"
    assert ask(browser, open_date).url.path == "/my/band"


@pytest.mark.parametrize("days,status", [(5, "booked"), (5, "closed"), (-1, "open")])
def test_unavailable_dates_cannot_be_requested(band, venue, db, days, status):
    open_date = make_date(db, venue, days, status=status)
    assert ask(band.browser, open_date).status_code == 400
    db.expire_all()
    assert db.query(ShowRequest).count() == 0
    assert open_date.status == status


def test_dates_at_a_hidden_venue_cannot_be_requested(band, db):
    open_date = make_date(db, make_venue(db, status="pending"))
    assert ask(band.browser, open_date).status_code == 404


def test_band_cannot_ask_twice_for_the_same_date_but_can_after_withdrawing(band, venue, db):
    open_date = make_date(db, venue)
    ask(band.browser, open_date)
    assert "already have a request" in ask(band.browser, open_date).text
    request = db.query(ShowRequest).one()
    band.browser.post(f"/requests/{request.id}/withdraw")
    db.expire_all()
    assert (request.status, open_date.status) == ("withdrawn", "open")
    assert "We&#39;d love" not in venue.browser.get("/my/venue/requests").text
    assert ask(band.browser, open_date).status_code == 200


def test_only_a_pending_request_can_be_withdrawn(band, venue, db):
    open_date = make_date(db, venue, status="booked")
    request = make_request(db, band, open_date, status="accepted")
    response = band.browser.post(f"/requests/{request.id}/withdraw")
    assert "Only a pending request" in response.text
    db.expire_all()
    assert (request.status, open_date.status) == ("accepted", "booked")


def test_accepting_books_the_show_and_declines_the_rest(band, venue, client, db):
    open_date = make_date(db, venue, status="requested")
    other_date = make_date(db, venue, 20, status="requested")
    winner = make_request(db, band, open_date)
    rival_band = make_band(db, "Rivals")
    loser = make_request(db, rival_band, open_date)
    withdrawn = make_request(db, make_band(db), open_date, status="withdrawn")
    elsewhere = make_request(db, rival_band, other_date)

    response = venue.browser.post(f"/requests/{winner.id}/accept")
    assert "Show booked with Our Band." in response.text
    db.expire_all()
    assert (winner.status, loser.status) == ("accepted", "declined")
    assert (withdrawn.status, elsewhere.status) == ("withdrawn", "pending")
    assert (open_date.status, other_date.status) == ("booked", "requested")
    show = db.query(Show).one()
    assert (show.show_request_id, show.date, show.venue_id, show.band_id) == (
        winner.id, open_date.date, venue.id, band.id,
    )
    assert "Our Hall" in client.get(f"/bands/{band.id}").text

    venue.browser.post(f"/requests/{loser.id}/accept")
    db.expire_all()
    assert loser.status == "declined"
    assert db.query(Show).count() == 1


def test_declining_reopens_the_date(band, venue, db):
    open_date = make_date(db, venue, status="requested")
    request = make_request(db, band, open_date)
    venue.browser.post(f"/requests/{request.id}/decline")
    db.expire_all()
    assert (request.status, open_date.status) == ("declined", "open")
    assert "declined" in band.browser.get("/my/requests").text


def test_a_request_can_still_be_accepted_after_another_is_declined(band, venue, db):
    open_date = make_date(db, venue, status="requested")
    first = make_request(db, band, open_date)
    second = make_request(db, make_band(db, "Second"), open_date)
    venue.browser.post(f"/requests/{first.id}/decline")
    venue.browser.post(f"/requests/{second.id}/accept")
    db.expire_all()
    assert (first.status, second.status, open_date.status) == ("declined", "accepted", "booked")


def test_requests_belong_to_their_band_and_venue(band, venue, login, client, db):
    request = make_request(db, band, make_date(db, venue, status="requested"))
    other_band = login("b2@example.com", "band")
    other_venue = login("v2@example.com", "venue")
    make_venue(db, email="v2@example.com")
    url = f"/requests/{request.id}"
    assert other_band.post(f"{url}/withdraw").status_code == 404
    assert other_venue.post(f"{url}/accept").status_code == 404
    assert other_venue.post(f"{url}/decline").status_code == 404
    assert band.browser.post(f"{url}/accept").status_code == 403
    assert venue.browser.post(f"{url}/withdraw").status_code == 403
    assert client.post(f"{url}/accept").url.path == "/login"
    assert "Can we play?" not in other_venue.get("/my/venue/requests").text
    db.expire_all()
    assert request.status == "pending"


def test_removed_band_disappears_from_requests_and_cannot_be_booked(venue, db):
    gone = make_band(db, "Gone", status="removed")
    request = make_request(db, gone, make_date(db, venue, status="requested"))
    assert "Gone" not in venue.browser.get("/my/venue/requests").text
    venue.browser.post(f"/requests/{request.id}/accept")
    assert db.query(Show).count() == 0


def test_past_request_can_be_declined_but_not_accepted(band, venue, db):
    request = make_request(db, band, make_date(db, venue, -1, status="requested"))
    assert "has passed" in venue.browser.post(f"/requests/{request.id}/accept").text
    venue.browser.post(f"/requests/{request.id}/decline")
    db.expire_all()
    assert request.status == "declined"


def test_removing_a_date_declines_its_requests(band, venue, db):
    open_date = make_date(db, venue, status="requested")
    request = make_request(db, band, open_date)
    venue.browser.post(f"/my/venue/dates/{open_date.id}/remove")
    db.expire_all()
    assert (open_date.status, request.status) == ("closed", "declined")


def test_a_requested_date_keeps_its_day_but_its_notes_can_change(band, venue, db):
    open_date = make_date(db, venue, 5, status="requested")
    make_request(db, band, open_date)
    url = f"/my/venue/dates/{open_date.id}"
    assert venue.browser.post(url, data={"date": in_days(6).isoformat()}).status_code == 400
    venue.browser.post(url, data={"date": in_days(5).isoformat(), "notes": "Early start"})
    db.expire_all()
    assert (open_date.date, open_date.notes) == (in_days(5), "Early start")


def test_accepting_two_requests_at_once_books_only_one(tmp_path):
    """Real threads on a real database file, both past the page's checks before either writes."""
    engine = make_engine(f"sqlite:///{(tmp_path / 'race.db').as_posix()}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    with sessions() as db:
        open_date = make_date(db, make_venue(db), status="requested")
        ids = [make_request(db, make_band(db), open_date).id for _ in range(2)]

    barrier = threading.Barrier(2)
    results = []

    def accept(request_id):
        with sessions() as db:
            request = db.get(ShowRequest, request_id)
            assert request.open_date.status == "requested"
            db.rollback()
            barrier.wait()
            try:
                booking.accept(db, request)
                db.commit()
                results.append("booked")
            except booking.BookingError:
                db.rollback()
                results.append("refused")

    threads = [threading.Thread(target=accept, args=(i,)) for i in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    assert sorted(results) == ["booked", "refused"]
    with sessions() as db:
        assert db.query(Show).count() == 1
        assert sorted(r.status for r in db.query(ShowRequest)) == ["accepted", "declined"]
        assert db.query(OpenDate).one().status == "booked"
    engine.dispose()
