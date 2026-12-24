"""The rules for open dates, requests, and shows.

Status changes are conditional UPDATEs: each one names the status it expects to find. If two people
act at once, the second UPDATE matches no row and raises BookingError, so a date can't be booked
twice. Callers commit on success and roll back on BookingError.

Functions that settle requests return the ones whose band should hear about it.
"""
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import BandProfile, OpenDate, Show, ShowRequest
from app.web import today

AVAILABLE = ("open", "requested")


class BookingError(Exception):
    """The change isn't possible. The message is written for the user."""


def _move(db: Session, model, row_id: int, expected: tuple[str, ...], new: str) -> bool:
    result = db.execute(
        update(model).where(model.id == row_id, model.status.in_(expected)).values(status=new)
    )
    return result.rowcount == 1


def _decline_pending(db: Session, open_date: OpenDate) -> list[ShowRequest]:
    pending = db.scalars(
        select(ShowRequest).where(
            ShowRequest.open_date_id == open_date.id, ShowRequest.status == "pending"
        )
    ).all()
    return [r for r in pending if _move(db, ShowRequest, r.id, ("pending",), "declined")]


def pending_requests(db: Session, venue_id: int) -> list[ShowRequest]:
    """Requests waiting for this venue's answer. Bands an admin removed are left out."""
    return list(
        db.scalars(
            select(ShowRequest)
            .join(ShowRequest.open_date)
            .join(ShowRequest.band)
            .where(
                OpenDate.venue_id == venue_id,
                ShowRequest.status == "pending",
                BandProfile.status == "approved",
            )
            .order_by(OpenDate.date, ShowRequest.created_at, ShowRequest.id)
        )
    )


def requested_date_ids(band: BandProfile) -> set[int]:
    """Dates this band has a live request on."""
    return {r.open_date_id for r in band.requests if r.status in ("pending", "accepted")}


def request_date(db: Session, band: BandProfile, open_date: OpenDate, message: str) -> ShowRequest:
    if band.status != "approved":
        raise BookingError("Your profile needs an admin's approval before you can request shows.")
    if open_date.venue.status != "approved" or open_date.date < today():
        raise BookingError("That date isn't available any more.")
    # Update first: it locks the row, so two copies of the same request can't both get through.
    if not _move(db, OpenDate, open_date.id, AVAILABLE, "requested"):
        raise BookingError("That date isn't available any more.")
    db.refresh(band, ["requests"])
    if open_date.id in requested_date_ids(band):
        raise BookingError("You already have a request in for that date.")
    request = ShowRequest(band_id=band.id, open_date_id=open_date.id, message=message)
    db.add(request)
    return request


def withdraw(db: Session, request: ShowRequest) -> None:
    if not _move(db, ShowRequest, request.id, ("pending",), "withdrawn"):
        raise BookingError("Only a pending request can be withdrawn.")
    _move(db, OpenDate, request.open_date_id, ("requested",), "open")


def decline(db: Session, request: ShowRequest) -> list[ShowRequest]:
    if not _move(db, ShowRequest, request.id, ("pending",), "declined"):
        raise BookingError("That request has already been settled.")
    _move(db, OpenDate, request.open_date_id, ("requested",), "open")
    return [request]


def accept(db: Session, request: ShowRequest) -> list[ShowRequest]:
    """Book the show and decline everyone else who asked for the date."""
    open_date = request.open_date
    if open_date.date < today():
        raise BookingError("That date has passed.")
    if request.band.status != "approved" or open_date.venue.status != "approved":
        raise BookingError("Both profiles need an admin's approval before a show can be booked.")
    if not _move(db, OpenDate, open_date.id, AVAILABLE, "booked"):
        raise BookingError("That date is already booked or closed.")
    if not _move(db, ShowRequest, request.id, ("pending",), "accepted"):
        raise BookingError("That request has already been settled.")
    db.add(
        Show(
            show_request_id=request.id,
            date=open_date.date,
            venue_id=open_date.venue_id,
            band_id=request.band_id,
        )
    )
    return [request] + _decline_pending(db, open_date)


def close_date(db: Session, open_date: OpenDate) -> list[ShowRequest]:
    """Take an unbooked date down and decline whoever was waiting on it."""
    if not _move(db, OpenDate, open_date.id, AVAILABLE, "closed"):
        raise BookingError("That date has a confirmed show or is already closed.")
    return _decline_pending(db, open_date)


def _cancel_show(db: Session, show: Show) -> list[ShowRequest]:
    request = show.request
    db.delete(show)
    return [request] if _move(db, ShowRequest, request.id, ("accepted",), "declined") else []


def remove_show(db: Session, show: Show) -> list[ShowRequest]:
    """Admin only: cancel a show and put its date back up for requests."""
    open_date_id = show.request.open_date_id
    told = _cancel_show(db, show)
    _move(db, OpenDate, open_date_id, ("booked",), "open")
    return told


def remove_date(db: Session, open_date: OpenDate) -> list[ShowRequest]:
    """Admin only: take a date down even if a show is booked on it."""
    if not _move(db, OpenDate, open_date.id, ("booked",), "closed"):
        return close_date(db, open_date)
    shows = db.scalars(
        select(Show).join(Show.request).where(ShowRequest.open_date_id == open_date.id)
    ).all()
    return [request for show in shows for request in _cancel_show(db, show)]
