import os

# Set before the app is imported, so tests never touch the development database.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["EMAIL_BACKEND"] = "log"
os.environ.pop("APP_ENV", None)
os.environ.pop("SECRET_KEY", None)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import mail, security
from app.db import Base, get_db, make_engine
from app.main import app
from app.models import User

PASSWORD = "correct-horse"


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch):
    monkeypatch.setattr(security, "BCRYPT_ROUNDS", 4)


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """Collects the emails a test causes, instead of writing them to the log file."""
    sent = []

    class Collector:
        def deliver(self, message):
            sent.append(message)

    monkeypatch.setattr(mail, "backend", Collector())
    return sent


@pytest.fixture
def db():
    """A session on a fresh in-memory database, which the app also uses."""
    engine = make_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)

    def override():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override
    with sessions() as session:
        yield session
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def client(db):
    """A logged-out browser."""
    return TestClient(app)


@pytest.fixture
def login(db):
    """login('a@example.com', 'band') creates the user if needed and returns their browser."""

    def make(email: str, role: str) -> TestClient:
        if not db.query(User).filter_by(email=email).first():
            db.add(User(email=email, role=role, password_hash=security.hash_password(PASSWORD)))
            db.commit()
        browser = TestClient(app)
        response = browser.post("/login", data={"email": email, "password": PASSWORD})
        assert response.url.path == "/dashboard"
        return browser

    return make
