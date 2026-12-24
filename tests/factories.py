"""Shortcuts for putting rows in the test database."""
from datetime import timedelta
from itertools import count

from app.models import BandProfile, OpenDate, Show, ShowRequest, User, VenueProfile
from app.web import today

_numbers = count(1)


def in_days(days: int):
    return today() + timedelta(days=days)


def save(db, row):
    db.add(row)
    db.commit()
    return row


def make_user(db, role, email=None):
    """Use an existing account with this email, or add one that can't log in."""
    user = email and db.query(User).filter_by(email=email).first()
    email = email or f"{role}-{next(_numbers)}@example.com"
    return user or save(db, User(email=email, role=role, password_hash="x"))


def make_band(db, name="The Testers", email=None, status="approved", **fields):
    user = make_user(db, "band", email)
    return save(db, BandProfile(user_id=user.id, name=name, status=status, **fields))


def make_venue(db, name="Test Hall", email=None, status="approved", **fields):
    user = make_user(db, "venue", email)
    return save(db, VenueProfile(user_id=user.id, name=name, status=status, **fields))


def make_date(db, venue, days=10, **fields):
    return save(db, OpenDate(venue_id=venue.id, date=in_days(days), **fields))


def make_request(db, band, open_date, **fields):
    fields.setdefault("message", "Can we play?")
    return save(db, ShowRequest(band_id=band.id, open_date_id=open_date.id, **fields))


def make_show(db, band, venue, days=10):
    open_date = make_date(db, venue, days, status="booked")
    request = make_request(db, band, open_date, status="accepted")
    return save(
        db,
        Show(show_request_id=request.id, date=open_date.date, venue_id=venue.id, band_id=band.id),
    )
