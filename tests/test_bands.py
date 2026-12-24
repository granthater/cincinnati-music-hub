import pytest

from app.models import BandProfile
from tests.factories import make_band, make_show, make_venue

FORM = {
    "name": "  Mill   Creek ",
    "city": "Cincinnati",
    "genres": "Rock, Indie  Pop, rock,",
    "looking_for": ["collab", "needs drummer", "made up"],
    "bio": "Line one\r\nLine two",
    "links": "https://example.com/a\n\nhttps://example.com/b",
    "photo_url": "https://example.com/p.jpg",
}


def test_band_creates_a_pending_profile(login, client, db):
    browser = login("a@example.com", "band")
    response = browser.post("/my/band", data=FORM)
    band = db.query(BandProfile).one()
    assert response.url.path == f"/bands/{band.id}"
    assert "waiting for an admin" in response.text
    assert band.name == "Mill Creek"
    assert band.genres == "rock,indie pop"
    assert band.looking_for == "needs drummer,collab"
    assert band.bio == "Line one\nLine two"
    assert band.links == ["https://example.com/a", "https://example.com/b"]
    assert band.status == "pending"
    assert client.get(f"/bands/{band.id}").status_code == 404
    assert "Mill Creek" not in client.get("/bands").text


def test_editing_updates_the_same_profile_and_keeps_its_status(login, db):
    browser = login("a@example.com", "band")
    band = make_band(db, email="a@example.com", looking_for="collab", bio="Old bio")
    assert "Old bio" in browser.get("/my/band").text
    browser.post("/my/band", data={"name": "New Name", "status": "approved"})
    db.expire_all()
    assert db.query(BandProfile).count() == 1
    assert (band.name, band.looking_for, band.bio) == ("New Name", "", "")
    assert band.status == "approved"


def test_owner_cannot_restore_a_removed_profile(login, db):
    browser = login("a@example.com", "band")
    band = make_band(db, email="a@example.com", status="removed")
    response = browser.post("/my/band", data={"name": "Back again", "status": "approved"})
    assert "An admin removed this profile" in response.text
    db.expire_all()
    assert band.status == "removed"


@pytest.mark.parametrize(
    "change",
    [
        {"name": "  "},
        {"name": "x" * 101},
        {"links": "javascript:alert(1)"},
        {"links": "example.com"},
        {"links": "\n".join(["https://example.com"] * 11)},
        {"photo_url": "data:image/png;base64,AAAA"},
        {"photo_url": "http://["},
        {"bio": "x" * 5001},
    ],
)
def test_bad_profile_input_is_explained_and_not_saved(login, db, change):
    browser = login("a@example.com", "band")
    response = browser.post("/my/band", data=FORM | change)
    assert response.status_code == 400
    assert 'class="errors"' in response.text
    assert "Cincinnati" in response.text  # what they typed is still there
    assert db.query(BandProfile).count() == 0


def test_only_bands_can_edit_a_band_profile(login, client):
    assert client.get("/my/band").url.path == "/login"
    assert client.post("/my/band", data=FORM).url.path == "/login"
    venue = login("v@example.com", "venue")
    assert venue.get("/my/band").status_code == 403
    assert venue.post("/my/band", data=FORM).status_code == 403


def test_directory_lists_only_approved_bands(client, db):
    make_band(db, "Shown")
    make_band(db, "Waiting", status="pending")
    make_band(db, "Gone", status="removed")
    page = client.get("/bands").text
    assert "Shown" in page and "Waiting" not in page and "Gone" not in page


@pytest.mark.parametrize(
    "query,expected",
    [
        ("genre=rock", {"Alpha", "Beta"}),  # not "rockabilly"
        ("genre=ROCK", {"Alpha", "Beta"}),
        ("looking_for=collab", {"Beta", "Gamma"}),
        ("genre=rock&looking_for=collab", {"Beta"}),
        ("genre=%25", set()),  # a wildcard is just text
        ("genre=&looking_for=", {"Alpha", "Beta", "Gamma"}),
    ],
)
def test_directory_filters(client, db, query, expected):
    make_band(db, "Alpha", genres="indie,rock", looking_for="recording")
    make_band(db, "Beta", genres="rock", looking_for="booking shows,collab")
    make_band(db, "Gamma", genres="rockabilly", looking_for="collab")
    page = client.get(f"/bands?{query}").text
    assert {name for name in ("Alpha", "Beta", "Gamma") if name in page} == expected


def test_profile_shows_all_fields_and_upcoming_shows(client, db):
    band = make_band(
        db, bio="Loud & fast", genres="punk", city="Norwood", looking_for="needs bassist",
        links=["https://example.com/music"], photo_url="https://example.com/p.jpg",
    )
    make_show(db, band, make_venue(db, "Future Hall"), days=5)
    make_show(db, band, make_venue(db, "Past Hall"), days=-5)
    make_show(db, band, make_venue(db, "Removed Hall", status="removed"), days=6)
    page = client.get(f"/bands/{band.id}").text
    for text in ("Loud &amp; fast", "punk", "Norwood", "needs bassist", "https://example.com/music", "p.jpg", "Future Hall"):
        assert text in page
    assert "Past Hall" not in page and "Removed Hall" not in page


def test_admin_can_see_a_pending_profile(login, db):
    band = make_band(db, status="pending")
    assert login("admin@example.com", "admin").get(f"/bands/{band.id}").status_code == 200
    assert login("other@example.com", "band").get(f"/bands/{band.id}").status_code == 404


def test_missing_or_malformed_band_is_404(client):
    assert client.get("/bands/999").status_code == 404
    assert client.get("/bands/abc").status_code == 404


def test_html_in_a_profile_is_escaped(client, db):
    band = make_band(db, "<script>alert(1)</script>")
    assert "<script>" not in client.get(f"/bands/{band.id}").text
