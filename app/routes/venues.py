from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import booking, mail, notifications
from app.booking import BookingError
from app.forms import MAX_TEXT_LENGTH, VenueForm, check_length, clean_text, parse_date
from app.listings import approved_venues, available_dates
from app.models import OpenDate, VenueProfile
from app.web import DB, VenueUser, can_view, flash, redirect, render, today

router = APIRouter()

Field = Annotated[str, Form()]


def request_buttons(request: Request) -> dict:
    """Which dates get a request button. Visitors get one too; it takes them to log in."""
    user = request.state.user
    band = user.band if user else None
    return {
        "can_request": user is None or user.role == "band",
        "requested_ids": booking.requested_date_ids(band) if band else set(),
    }


@router.get("/venues")
def directory(request: Request, db: DB):
    return render(request, "venues.html", venues=approved_venues(db))


@router.get("/venues/{venue_id}")
def venue_page(request: Request, db: DB, venue_id: int):
    venue = db.get(VenueProfile, venue_id)
    if venue is None or not can_view(request, venue):
        raise HTTPException(404)
    dates = db.scalars(available_dates().where(OpenDate.venue_id == venue.id)).all()
    return render(request, "venue.html", venue=venue, dates=dates, **request_buttons(request))


@router.get("/find-a-show")
def find_a_show(request: Request, db: DB):
    dates = db.scalars(available_dates()).all()
    return render(request, "find_a_show.html", dates=dates, **request_buttons(request))


def venue_form_page(request: Request, form: VenueForm, errors: list[str], heading: str):
    status = 400 if errors else 200
    return render(request, "venue_form.html", status, form=form, errors=errors, heading=heading)


def own_heading(venue: VenueProfile | None) -> str:
    return "Edit your venue profile" if venue else "Create your venue profile"


@router.get("/my/venue")
def edit_form(request: Request, user: VenueUser):
    form = VenueForm.from_profile(user.venue)
    return venue_form_page(request, form, [], own_heading(user.venue))


@router.post("/my/venue")
def save(request: Request, db: DB, user: VenueUser, form: Annotated[VenueForm, Form()]):
    heading = own_heading(user.venue)
    venue = user.venue or VenueProfile(user_id=user.id, status="pending")
    errors = form.save_to(venue)
    if errors:
        return venue_form_page(request, form, errors, heading)
    db.add(venue)
    db.commit()
    flash(request, "Profile saved.")
    return redirect(f"/venues/{venue.id}")


# Open dates


def dates_page(request: Request, db: Session, venue: VenueProfile, date="", notes="", errors=()):
    dates = db.scalars(
        select(OpenDate)
        .where(
            OpenDate.venue_id == venue.id,
            OpenDate.status != "closed",
            OpenDate.date >= today(),
        )
        .order_by(OpenDate.date, OpenDate.id)
    ).all()
    return render(
        request, "my_dates.html", 400 if errors else 200,
        venue=venue, dates=dates, date=date, notes=notes, errors=errors, today=today(),
    )


def check_date(db: Session, venue: VenueProfile, date_text: str, notes: str, current=None):
    """Return the parsed date and a list of problems. `current` is the date being edited."""
    errors = check_length("Notes", notes, MAX_TEXT_LENGTH)
    date = parse_date(date_text)
    if date is None:
        errors.append("Enter a date.")
    elif current is not None and date == current.date:
        pass
    elif date < today():
        errors.append("Choose today or a later date.")
    elif db.scalar(
        select(OpenDate.id).where(
            OpenDate.venue_id == venue.id, OpenDate.date == date, OpenDate.status != "closed"
        )
    ):
        errors.append("You already posted that date.")
    if current is not None and date != current.date:
        if any(r.open_date_id == current.id for r in booking.pending_requests(db, venue.id)):
            errors.append("Bands have asked for this date. Answer their requests before moving it.")
    return date, errors


def own_date(db: Session, user, date_id: int) -> OpenDate:
    """One of this venue's own dates."""
    open_date = db.get(OpenDate, date_id)
    if open_date is None or user.venue is None or open_date.venue_id != user.venue.id:
        raise HTTPException(404)
    return open_date


@router.get("/my/venue/dates")
def my_dates(request: Request, db: DB, user: VenueUser):
    if user.venue is None:
        flash(request, "Create your venue profile before posting dates.")
        return redirect("/my/venue")
    return dates_page(request, db, user.venue)


@router.post("/my/venue/dates")
def add_date(request: Request, db: DB, user: VenueUser, date: Field = "", notes: Field = ""):
    if user.venue is None:
        return redirect("/my/venue")
    notes = clean_text(notes)
    parsed, errors = check_date(db, user.venue, date, notes)
    if errors:
        return dates_page(request, db, user.venue, date, notes, errors)
    db.add(OpenDate(venue_id=user.venue.id, date=parsed, notes=notes))
    db.commit()
    flash(request, "Date added.")
    return redirect("/my/venue/dates")


def date_form_page(request: Request, open_date: OpenDate, back: str):
    if open_date.status in ("booked", "closed"):
        flash(request, "That date can't be changed any more.")
        return redirect(back)
    return render(
        request, "date_form.html", back=back,
        date=open_date.date.isoformat(), notes=open_date.notes, errors=[], today=today(),
    )


def save_date(request: Request, db: Session, open_date: OpenDate, date: str, notes: str, back: str):
    if open_date.status in ("booked", "closed"):
        flash(request, "That date can't be changed any more.")
        return redirect(back)
    notes = clean_text(notes)
    parsed, errors = check_date(db, open_date.venue, date, notes, open_date)
    if errors:
        return render(
            request, "date_form.html", 400,
            back=back, date=date, notes=notes, errors=errors, today=today(),
        )
    open_date.date, open_date.notes = parsed, notes
    db.commit()
    flash(request, "Date saved.")
    return redirect(back)


@router.get("/my/venue/dates/{date_id}")
def edit_date_form(request: Request, db: DB, user: VenueUser, date_id: int):
    return date_form_page(request, own_date(db, user, date_id), "/my/venue/dates")


@router.post("/my/venue/dates/{date_id}")
def edit_date(
    request: Request, db: DB, user: VenueUser, date_id: int, date: Field = "", notes: Field = ""
):
    return save_date(request, db, own_date(db, user, date_id), date, notes, "/my/venue/dates")


@router.post("/my/venue/dates/{date_id}/remove")
def remove_date(
    request: Request, db: DB, user: VenueUser, background: BackgroundTasks, date_id: int
):
    open_date = own_date(db, user, date_id)
    try:
        declined = booking.close_date(db, open_date)
        db.commit()
        for item in declined:
            background.add_task(mail.send, notifications.request_answered(item))
        flash(request, "Date removed.")
    except BookingError as error:
        db.rollback()
        flash(request, str(error))
    return redirect("/my/venue/dates")
