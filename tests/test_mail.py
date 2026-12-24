import logging
import smtplib

import pytest

from app import mail
from app.models import ShowRequest
from tests.factories import make_band, make_date, make_request, make_show, make_venue

SMTP_URL = "smtp://user:p%40ss@mail.example.com:2525?from=hub@example.com"
MESSAGE = mail.Message("The Hall", "owner@realplace.com", "Subject here", "Call me at me@realband.com")


def addressed(outbox):
    return sorted((m.to_email, m.subject.split(" on ")[0]) for m in outbox)


@pytest.fixture
def people(login, db):
    """A band and a venue, each with a browser."""
    band_browser, venue_browser = login("b@example.com", "band"), login("v@example.com", "venue")
    band = make_band(db, "Our Band", email="b@example.com")
    venue = make_venue(db, "Our Hall", email="v@example.com")
    return band, band_browser, venue, venue_browser


def test_new_request_emails_the_venue(people, outbox, db):
    band, browser, venue, _ = people
    open_date = make_date(db, venue)
    url = f"/open-dates/{open_date.id}/request"
    browser.post(url, data={"message": "Hello hall"})
    assert addressed(outbox) == [("v@example.com", "Our Band wants to play")]
    assert "Hello hall" in outbox[0].body
    browser.post(url, data={"message": "Again"})  # refused as a duplicate
    assert len(outbox) == 1


def test_accepting_emails_the_winner_and_everyone_declined(people, outbox, db):
    band, _, venue, browser = people
    open_date = make_date(db, venue, status="requested")
    winner = make_request(db, band, open_date)
    make_request(db, make_band(db, "Rivals", email="rival@example.com"), open_date)
    for _ in range(2):  # the second click changes nothing and sends nothing
        browser.post(f"/requests/{winner.id}/accept")
    assert addressed(outbox) == [
        ("b@example.com", "You're playing Our Hall"),
        ("rival@example.com", "Our Hall declined your request for " + outbox[1].subject.split(" for ")[1]),
    ]


def test_declining_emails_the_band(people, outbox, db):
    band, _, venue, browser = people
    request = make_request(db, band, make_date(db, venue, status="requested"))
    browser.post(f"/requests/{request.id}/decline")
    assert [(m.to_email, "declined" in m.subject) for m in outbox] == [("b@example.com", True)]


def test_withdrawing_emails_nobody(people, outbox, db):
    band, browser, venue, _ = people
    request = make_request(db, band, make_date(db, venue, status="requested"))
    browser.post(f"/requests/{request.id}/withdraw")
    assert outbox == []


def test_removing_a_date_emails_waiting_bands(people, outbox, db):
    band, _, venue, browser = people
    open_date = make_date(db, venue, status="requested")
    make_request(db, band, open_date)
    browser.post(f"/my/venue/dates/{open_date.id}/remove")
    assert [(m.to_email, "declined" in m.subject) for m in outbox] == [("b@example.com", True)]


@pytest.mark.parametrize("target", ["show", "date"])
def test_admin_removing_a_booking_emails_the_band(people, login, outbox, db, target):
    band, _, venue, _ = people
    show = make_show(db, band, venue)
    paths = {"show": f"/admin/shows/{show.id}/remove", "date": f"/admin/open-dates/{show.request.open_date_id}/remove"}
    login("admin@example.com", "admin").post(paths[target])
    assert addressed(outbox) == [("b@example.com", "Your show at Our Hall")]


def test_mail_failure_does_not_undo_the_request(people, db, monkeypatch, caplog):
    band, browser, venue, _ = people

    class Broken:
        def deliver(self, message):
            raise smtplib.SMTPRecipientsRefused({message.to_email: (550, b"no")})

    monkeypatch.setattr(mail, "backend", Broken())
    with caplog.at_level(logging.ERROR):
        response = browser.post(f"/open-dates/{make_date(db, venue).id}/request", data={"message": "Hi"})
    assert response.status_code == 200
    assert db.query(ShowRequest).count() == 1
    assert "SMTPRecipientsRefused" in caplog.text
    assert "v@example.com" not in caplog.text


def test_log_backend_writes_a_file_without_addresses(tmp_path, monkeypatch):
    log = tmp_path / "logs" / "email.log"
    monkeypatch.setattr(mail, "LOG_FILE", log)
    mail.LogBackend().deliver(MESSAGE)
    mail.LogBackend().deliver(MESSAGE)
    text = log.read_text(encoding="utf-8")
    assert text.count("Subject: Subject here") == 2
    assert "To: The Hall <o***@***>" in text
    assert "realplace" not in text and "realband" not in text


@pytest.mark.parametrize("scheme", ["smtp", "smtps"])
def test_smtp_backend_uses_tls_and_logs_in(monkeypatch, scheme):
    calls = []

    class FakeServer:
        def __init__(self, host, port, timeout, context=None):
            calls.append(("connect", host, port, context is not None))

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def starttls(self, context):
            calls.append(("starttls",))

        def login(self, user, password):
            calls.append(("login", user, password))

        def send_message(self, email):
            calls.append(("send", email["From"], email["To"], email["Subject"]))

    monkeypatch.setattr(smtplib, "SMTP", FakeServer)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeServer)
    mail.make_backend(SMTP_URL.replace("smtp:", scheme + ":")).deliver(MESSAGE)
    from_start = scheme == "smtps"
    assert calls == [
        ("connect", "mail.example.com", 2525, from_start),
        *([] if from_start else [("starttls",)]),
        ("login", "user", "p@ss"),
        ("send", "Cincinnati Music Hub <hub@example.com>", "The Hall <owner@realplace.com>", "Subject here"),
    ]


@pytest.mark.parametrize("value", ["", "sendgrid", "smtp://secret@host", "smtp://u:secret@host:bad?from=a@b.com"])
def test_bad_backend_setting_is_refused_without_repeating_it(value):
    with pytest.raises(RuntimeError) as error:
        mail.make_backend(value)
    assert "secret" not in str(error.value)
