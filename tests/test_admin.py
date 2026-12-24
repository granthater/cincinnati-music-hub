import pytest

from app.models import BandProfile, Show
from tests.factories import in_days, make_band, make_date, make_request, make_show, make_venue


@pytest.fixture
def admin(login):
    return login("admin@example.com", "admin")


def test_every_admin_page_is_closed_to_others(login, client, db):
    band, venue = make_band(db, status="pending"), make_venue(db, status="pending")
    show = make_show(db, band, venue)
    others = [login("b@example.com", "band"), login("v@example.com", "venue")]
    gets = ["", "/profiles", "/dates", "/bands/1/edit", "/venues/1/edit", "/open-dates/1/edit"]
    posts = [
        "/bands/1/approve", "/bands/1/remove", "/bands/1/edit", "/venues/1/approve",
        "/venues/1/remove", "/venues/1/edit", "/open-dates/1/edit", "/open-dates/1/remove",
        "/shows/1/remove",
    ]
    for path in gets:
        assert client.get(f"/admin{path}").url.path == "/login"
        assert [b.get(f"/admin{path}").status_code for b in others] == [403, 403]
    for path in posts:
        assert client.post(f"/admin{path}").url.path == "/login"
        assert [b.post(f"/admin{path}").status_code for b in others] == [403, 403]
    db.expire_all()
    assert (band.status, venue.status) == ("pending", "pending")
    assert db.get(Show, show.id)


def test_queue_lists_pending_profiles_only(admin, db):
    make_band(db, "New Band", status="pending")
    make_venue(db, "New Venue", status="pending")
    make_band(db, "Known Band")
    page = admin.get("/admin").text
    assert "New Band" in page and "New Venue" in page and "Known Band" not in page
    page = admin.get("/admin/profiles").text
    assert "New Band" in page and "Known Band" in page


@pytest.mark.parametrize("kind,make", [("bands", make_band), ("venues", make_venue)])
def test_approve_and_remove(admin, client, db, kind, make):
    profile = make(db, "Subject", status="pending")
    url = f"/{kind}/{profile.id}"
    assert client.get(url).status_code == 404
    assert "Approved Subject." in admin.post(f"/admin{url}/approve").text
    assert client.get(url).status_code == 200
    assert "Subject" in client.get(f"/{kind}").text
    admin.post(f"/admin{url}/remove")
    assert client.get(url).status_code == 404
    assert "Subject" not in client.get(f"/{kind}").text
    admin.post(f"/admin{url}/approve")
    assert client.get(url).status_code == 200


def test_admin_edits_any_profile_without_changing_its_owner_or_status(admin, db):
    band, venue = make_band(db, status="pending", bio="Old"), make_venue(db)
    owner = band.user_id
    assert "Old" in admin.get(f"/admin/bands/{band.id}/edit").text
    admin.post(f"/admin/bands/{band.id}/edit", data={"name": "Fixed Band"})
    admin.post(f"/admin/venues/{venue.id}/edit", data={"name": "Fixed Venue", "capacity": "50"})
    assert admin.post(f"/admin/bands/{band.id}/edit", data={"name": ""}).status_code == 400
    db.expire_all()
    assert (band.name, band.status, band.user_id) == ("Fixed Band", "pending", owner)
    assert (venue.name, venue.capacity) == ("Fixed Venue", 50)
    assert db.query(BandProfile).count() == 1


def test_admin_edits_an_open_date(admin, db):
    open_date = make_date(db, make_venue(db), 5)
    url = f"/admin/open-dates/{open_date.id}/edit"
    assert admin.get(url).status_code == 200
    response = admin.post(url, data={"date": in_days(7).isoformat(), "notes": "Tidied"})
    assert response.url.path == "/admin/dates"
    db.expire_all()
    assert (open_date.date, open_date.notes) == (in_days(7), "Tidied")


def test_admin_removes_an_open_date_and_its_requests(admin, client, db):
    open_date = make_date(db, make_venue(db), status="requested", notes="Bad post")
    request = make_request(db, make_band(db), open_date)
    assert "Bad post" in admin.get("/admin/dates").text
    admin.post(f"/admin/open-dates/{open_date.id}/remove")
    db.expire_all()
    assert (open_date.status, request.status) == ("closed", "declined")
    assert "Bad post" not in client.get("/find-a-show").text


def test_removing_a_show_reopens_the_date(admin, client, db):
    show = make_show(db, make_band(db, "Cancelled"), make_venue(db))
    request, open_date = show.request, show.request.open_date
    admin.post(f"/admin/shows/{show.id}/remove")
    db.expunge(show)
    db.expire_all()
    assert db.query(Show).count() == 0
    assert (request.status, open_date.status) == ("declined", "open")
    assert "Cancelled" not in client.get("/calendar").text


def test_removing_a_booked_date_removes_the_show(admin, db):
    show = make_show(db, make_band(db), make_venue(db))
    request, open_date = show.request, show.request.open_date
    admin.post(f"/admin/open-dates/{open_date.id}/remove")
    db.expunge(show)
    db.expire_all()
    assert db.query(Show).count() == 0
    assert (request.status, open_date.status) == ("declined", "closed")


def test_a_date_can_be_booked_again_after_its_show_is_removed(admin, login, db):
    browser = login("v@example.com", "venue")
    show = make_show(db, make_band(db), make_venue(db, email="v@example.com"))
    open_date = show.request.open_date
    admin.post(f"/admin/shows/{show.id}/remove")
    request = make_request(db, make_band(db, "Replacement"), open_date)
    browser.post(f"/requests/{request.id}/accept")
    assert [s.show_request_id for s in db.query(Show).populate_existing()] == [request.id]


def test_missing_rows_are_404(admin):
    for path in ("/bands/9/approve", "/venues/9/remove", "/open-dates/9/remove", "/shows/9/remove"):
        assert admin.post(f"/admin{path}").status_code == 404
    assert admin.post("/admin/users/1/approve").status_code in (400, 404)
