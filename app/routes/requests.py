from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import booking, mail, notifications
from app.booking import BookingError
from app.forms import check_length, clean_text
from app.models import OpenDate, ShowRequest, User
from app.web import DB, BandUser, VenueUser, flash, redirect, render

router = APIRouter()

Field = Annotated[str, Form()]


def find_open_date(db: Session, date_id: int) -> OpenDate:
    open_date = db.get(OpenDate, date_id)
    if open_date is None or open_date.venue.status != "approved":
        raise HTTPException(404)
    return open_date


# Bands


@router.get("/open-dates/{date_id}/request")
def request_form(request: Request, db: DB, user: BandUser, date_id: int):
    open_date = find_open_date(db, date_id)
    if user.band is None:
        flash(request, "Create your band profile before requesting shows.")
        return redirect("/my/band")
    return render(
        request, "request_form.html", open_date=open_date, message="", songs="", errors=[]
    )


@router.post("/open-dates/{date_id}/request")
def send_request(
    request: Request,
    db: DB,
    user: BandUser,
    background: BackgroundTasks,
    date_id: int,
    message: Field = "",
    songs: Field = "",
):
    open_date = find_open_date(db, date_id)
    if user.band is None:
        return redirect("/my/band")
    message, songs = clean_text(message), clean_text(songs)
    errors = [] if message else ["Write a short message to the venue."]
    errors += check_length("Message", message, 2000) + check_length("Songs or link", songs, 1000)
    if not errors:
        full_message = f"{message}\n\nSongs or link: {songs}" if songs else message
        try:
            show_request = booking.request_date(db, user.band, open_date, full_message)
            db.commit()
            background.add_task(mail.send, notifications.request_received(show_request))
            flash(request, f"Request sent to {open_date.venue.name}.")
            return redirect("/my/requests")
        except BookingError as error:
            db.rollback()
            errors = [str(error)]
    return render(
        request, "request_form.html", 400,
        open_date=open_date, message=message, songs=songs, errors=errors,
    )


@router.get("/my/requests")
def my_requests(request: Request, db: DB, user: BandUser):
    requests = []
    if user.band:
        requests = db.scalars(
            select(ShowRequest)
            .where(ShowRequest.band_id == user.band.id)
            .order_by(ShowRequest.created_at.desc(), ShowRequest.id.desc())
        ).all()
    return render(request, "my_requests.html", requests=requests)


@router.post("/requests/{request_id}/withdraw")
def withdraw(request: Request, db: DB, user: BandUser, request_id: int):
    show_request = db.get(ShowRequest, request_id)
    if show_request is None or show_request.band.user_id != user.id:
        raise HTTPException(404)
    try:
        booking.withdraw(db, show_request)
        db.commit()
        flash(request, "Request withdrawn.")
    except BookingError as error:
        db.rollback()
        flash(request, str(error))
    return redirect("/my/requests")


# Venues


@router.get("/my/venue/requests")
def venue_requests(request: Request, db: DB, user: VenueUser):
    requests = booking.pending_requests(db, user.venue.id) if user.venue else []
    return render(request, "venue_requests.html", requests=requests)


def answer(
    request: Request,
    db: Session,
    user: User,
    background: BackgroundTasks,
    request_id: int,
    action,
    message: str,
):
    show_request = db.get(ShowRequest, request_id)
    if show_request is None or show_request.open_date.venue.user_id != user.id:
        raise HTTPException(404)
    try:
        settled = action(db, show_request)
        db.commit()
        for item in settled:
            background.add_task(mail.send, notifications.request_answered(item))
        flash(request, message.format(band=show_request.band.name))
    except BookingError as error:
        db.rollback()
        flash(request, str(error))
    return redirect("/my/venue/requests")


@router.post("/requests/{request_id}/accept")
def accept(
    request: Request, db: DB, user: VenueUser, background: BackgroundTasks, request_id: int
):
    message = "Show booked with {band}."
    return answer(request, db, user, background, request_id, booking.accept, message)


@router.post("/requests/{request_id}/decline")
def decline(
    request: Request, db: DB, user: VenueUser, background: BackgroundTasks, request_id: int
):
    message = "Declined {band}."
    return answer(request, db, user, background, request_id, booking.decline, message)
