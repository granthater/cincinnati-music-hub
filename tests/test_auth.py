import pytest

from app.models import User
from app.security import hash_password, verify_password

SIGNUP = {"email": "New@Example.com ", "password": "long-enough", "role": "band"}


@pytest.mark.parametrize("role", ["band", "venue"])
def test_signup_creates_user_and_logs_in(client, db, role):
    response = client.post("/signup", data=SIGNUP | {"role": role})
    assert response.url.path == "/dashboard"
    assert "new@example.com" in response.text
    user = db.query(User).one()
    assert (user.email, user.role) == ("new@example.com", role)
    assert user.password_hash.startswith("$2b$")


@pytest.mark.parametrize(
    "change",
    [
        {"role": "admin"},
        {"role": ""},
        {"email": "nope"},
        {"email": "a@b.com\nBcc: x@y.com"},
        {"password": "short"},
        {"password": "é" * 40},  # 80 bytes, past bcrypt's limit
    ],
)
def test_signup_rejects_bad_input(client, db, change):
    response = client.post("/signup", data=SIGNUP | change)
    assert response.status_code == 400
    assert 'class="errors"' in response.text
    assert db.query(User).count() == 0


def test_signup_rejects_duplicate_email(client, db):
    client.post("/signup", data=SIGNUP)
    response = client.post("/signup", data=SIGNUP | {"email": "NEW@example.com"})
    assert response.status_code == 400
    assert db.query(User).count() == 1


def test_login_and_logout(client, login):
    browser = login("a@example.com", "band")
    assert browser.get("/dashboard").status_code == 200
    browser.post("/logout")
    assert browser.get("/dashboard").url.path == "/login"


@pytest.mark.parametrize("email,password", [("a@example.com", "wrong"), ("x@example.com", "correct-horse")])
def test_login_fails_the_same_way_for_bad_email_or_password(client, login, email, password):
    login("a@example.com", "band")
    response = client.post("/login", data={"email": email, "password": password})
    assert response.status_code == 400
    assert "match an account" in response.text
    assert client.get("/dashboard").url.path == "/login"


def test_session_cookie_is_http_only_and_lax(client):
    cookie = client.post("/signup", data=SIGNUP, follow_redirects=False).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


def test_tampered_session_is_ignored(client):
    client.cookies.set("session", "eyJ1c2VyX2lkIjogMX0=.fake.signature")
    assert client.get("/dashboard").url.path == "/login"


def test_cross_site_post_is_refused(client, db):
    response = client.post("/signup", data=SIGNUP, headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403
    assert db.query(User).count() == 0


def test_password_hashing():
    hashed = hash_password("long-enough")
    assert hashed != hash_password("long-enough")  # salted
    assert verify_password("long-enough", hashed)
    assert not verify_password("other", hashed)
    assert not verify_password("long-enough", None)
    assert not verify_password("x" * 100, hashed)


def test_unknown_page_is_a_friendly_404(client):
    response = client.get("/nothing-here")
    assert response.status_code == 404
    assert "Not found" in response.text
