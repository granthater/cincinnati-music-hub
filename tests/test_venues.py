import pytest

from app.models import OpenDate, VenueProfile
from tests.factories import in_days, make_date, make_venue

FORM = {"name": "New Room", "address": "1 Example St", "capacity": "120", "bio": "Small.", "links": "https://example.com/v"}


@pytest.fixture
def venue(login, db):
    """An approved venue, with its owner's browser as venue.browser."""
    browser = login("v@example.com", "venue")
    venue = make_venue(db, "Our Hall", email="v@example.com")
    venue.browser = browser
    return venue


def test_venue_creates_a_pending_profile(login, client, db):
    response = login("v@example.com", "venue").post("/my/venue", data=FORM)
    venue = db.query(VenueProfile).one()
    assert response.url.path == f"/venues/{venue.id}"
    assert (venue.name, venue.address, venue.capacity, venue.status) == ("New Room", "1 Example St", 120, "pending")
    assert venue.links == ["https://example.com/v"]
    assert client.get(f"/venues/{venue.id}").status_code == 404
    assert "New Room" not in client.get("/venues").text


def test_venue_edits_its_profile(venue, client, db):
    assert "Our Hall" in venue.browser.get("/my/venue").text
    venue.browser.post("/my/venue", data=FORM | {"capacity": ""})
    db.expire_all()
    assert db.query(VenueProfile).count() == 1
    assert (venue.name, venue.capacity, venue.status) == ("New Room", None, "approved")
    page = client.get(f"/venues/{venue.id}").text
    assert "New Room" in page and "1 Example St" in page and "https://example.com/v" in page


@pytest.mark.parametrize(
    "change", [{"name": ""}, {"capacity": "lots"}, {"capacity": "0"}, {"capacity": "9" * 30}, {"links": "ftp://x.com"}]
)
def test_bad_venue_input_is_not_saved(login, db, change):
    response = login("v@example.com", "venue").post("/my/venue", data=FORM | change)
    assert response.status_code == 400
    assert db.query(VenueProfile).count() == 0


def test_bands_cannot_use_venue_pages(login):
    band = login("b@example.com", "band")
    for path in ("/my/venue", "/my/venue/dates"):
        assert band.get(path).status_code == 403
        assert band.post(path, data=FORM).status_code == 403


def test_posting_dates_needs_a_profile_first(login, db):
    browser = login("v@example.com", "venue")
    assert browser.get("/my/venue/dates").url.path == "/my/venue"
    browser.post("/my/venue/dates", data={"date": in_days(5).isoformat()})
    assert db.query(OpenDate).count() == 0


def test_added_date_appears_publicly(venue, client):
    response = venue.browser.post("/my/venue/dates", data={"date": in_days(5).isoformat(), "notes": "Door split"})
    assert "Date added." in response.text
    for path in (f"/venues/{venue.id}", "/find-a-show"):
        assert "Door split" in client.get(path).text


@pytest.mark.parametrize("date", ["", "soon", "2020-01-01", "2026-02-31"])
def test_bad_dates_are_rejected(venue, db, date):
    assert venue.browser.post("/my/venue/dates", data={"date": date}).status_code == 400
    assert db.query(OpenDate).count() == 0


def test_same_date_cannot_be_posted_twice(venue, db):
    data = {"date": in_days(5).isoformat()}
    venue.browser.post("/my/venue/dates", data=data)
    assert venue.browser.post("/my/venue/dates", data=data).status_code == 400
    date = db.query(OpenDate).one()
    venue.browser.post(f"/my/venue/dates/{date.id}/remove")
    assert venue.browser.post("/my/venue/dates", data=data).status_code == 200  # free again


def test_edit_date(venue, db):
    open_date = make_date(db, venue, 5, notes="Old notes")
    make_date(db, venue, 6)
    url = f"/my/venue/dates/{open_date.id}"
    assert "Old notes" in venue.browser.get(url).text
    assert venue.browser.post(url, data={"date": in_days(6).isoformat()}).status_code == 400
    venue.browser.post(url, data={"date": in_days(8).isoformat(), "notes": "New notes"})
    db.expire_all()
    assert (open_date.date, open_date.notes) == (in_days(8), "New notes")


def test_removed_date_disappears(venue, client, db):
    open_date = make_date(db, venue, notes="Going away")
    venue.browser.post(f"/my/venue/dates/{open_date.id}/remove")
    db.expire_all()
    assert open_date.status == "closed"
    assert "Going away" not in client.get("/find-a-show").text
    assert "Going away" not in venue.browser.get("/my/venue/dates").text


def test_booked_date_cannot_be_changed_or_removed(venue, db):
    open_date = make_date(db, venue, 5, status="booked")
    url = f"/my/venue/dates/{open_date.id}"
    venue.browser.post(url, data={"date": in_days(9).isoformat()})
    venue.browser.post(f"{url}/remove")
    db.expire_all()
    assert (open_date.date, open_date.status) == (in_days(5), "booked")


def test_venue_cannot_touch_another_venues_dates(venue, db):
    other = make_date(db, make_venue(db, "Other"), notes="Theirs")
    url = f"/my/venue/dates/{other.id}"
    assert venue.browser.get(url).status_code == 404
    assert venue.browser.post(url, data={"date": in_days(9).isoformat()}).status_code == 404
    assert venue.browser.post(f"{url}/remove").status_code == 404


def test_find_a_show_lists_only_dates_a_band_can_ask_for(client, db):
    hall = make_venue(db)
    make_date(db, hall, 0, notes="Tonight")
    make_date(db, hall, 3, notes="Popular", status="requested")
    make_date(db, hall, -1, notes="Yesterday")
    make_date(db, hall, 4, notes="Taken", status="booked")
    make_date(db, hall, 5, notes="Shut", status="closed")
    make_date(db, make_venue(db, "Unapproved", status="pending"), 6, notes="Hidden")
    page = client.get("/find-a-show").text
    assert page.index("Tonight") < page.index("Popular")
    for text in ("Yesterday", "Taken", "Shut", "Hidden"):
        assert text not in page


def test_venue_directory_lists_only_approved_venues(client, db):
    make_venue(db, "Shown")
    make_venue(db, "Waiting", status="pending")
    page = client.get("/venues").text
    assert "Shown" in page and "Waiting" not in page
