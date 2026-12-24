from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import booking, mail, notifications
from app.booking import BookingError
from app.forms import BandForm, VenueForm
from app.models import BandProfile, OpenDate, Show, VenueProfile
from app.routes.bands import band_form_page
from app.routes.venues import date_form_page, save_date, venue_form_page
from app.web import DB, AdminUser, flash, redirect, render, today

router = APIRouter(prefix="/admin")

Field = Annotated[str, Form()]
Kind = Literal["bands", "venues"]
PROFILES = {"bands": BandProfile, "venues": VenueProfile}


def find(db: Session, model, row_id: int):
    row = db.get(model, row_id)
    if row is None:
        raise HTTPException(404)
    return row


def profiles(db: Session, *conditions) -> list[tuple[str, BandProfile | VenueProfile]]:
    """Bands then venues, as (kind, profile) pairs."""
    return [
        (kind, profile)
        for kind, model in PROFILES.items()
        for profile in db.scalars(
            select(model).where(*(condition(model) for condition in conditions)).order_by(model.name)
        )
    ]


@router.get("")
def queue(request: Request, db: DB, _: AdminUser):
    pending = profiles(db, lambda model: model.status == "pending")
    return render(request, "admin_queue.html", profiles=pending)


@router.get("/profiles")
def all_profiles(request: Request, db: DB, _: AdminUser):
    return render(request, "admin_profiles.html", profiles=profiles(db))


@router.get("/bands/{band_id}/edit")
def edit_band_form(request: Request, db: DB, _: AdminUser, band_id: int):
    band = find(db, BandProfile, band_id)
    return band_form_page(request, BandForm.from_profile(band), [], f"Edit {band.name}")


@router.post("/bands/{band_id}/edit")
def edit_band(
    request: Request, db: DB, _: AdminUser, band_id: int, form: Annotated[BandForm, Form()]
):
    band = find(db, BandProfile, band_id)
    errors = form.save_to(band)
    if errors:
        return band_form_page(request, form, errors, f"Edit {band.name}")
    db.commit()
    flash(request, "Profile saved.")
    return redirect(f"/bands/{band.id}")


@router.get("/venues/{venue_id}/edit")
def edit_venue_form(request: Request, db: DB, _: AdminUser, venue_id: int):
    venue = find(db, VenueProfile, venue_id)
    return venue_form_page(request, VenueForm.from_profile(venue), [], f"Edit {venue.name}")


@router.post("/venues/{venue_id}/edit")
def edit_venue(
    request: Request, db: DB, _: AdminUser, venue_id: int, form: Annotated[VenueForm, Form()]
):
    venue = find(db, VenueProfile, venue_id)
    errors = form.save_to(venue)
    if errors:
        return venue_form_page(request, form, errors, f"Edit {venue.name}")
    db.commit()
    flash(request, "Profile saved.")
    return redirect(f"/venues/{venue.id}")


# Open dates and shows


@router.get("/dates")
def dates_and_shows(request: Request, db: DB, _: AdminUser):
    dates = select(OpenDate).where(
        OpenDate.date >= today(), OpenDate.status.in_(booking.AVAILABLE)
    )
    return render(
        request,
        "admin_dates.html",
        dates=db.scalars(dates.order_by(OpenDate.date, OpenDate.id)).all(),
        shows=db.scalars(select(Show).order_by(Show.date.desc(), Show.id)).all(),
    )


@router.get("/open-dates/{date_id}/edit")
def edit_date_form(request: Request, db: DB, _: AdminUser, date_id: int):
    return date_form_page(request, find(db, OpenDate, date_id), "/admin/dates")


@router.post("/open-dates/{date_id}/edit")
def edit_date(
    request: Request, db: DB, _: AdminUser, date_id: int, date: Field = "", notes: Field = ""
):
    return save_date(request, db, find(db, OpenDate, date_id), date, notes, "/admin/dates")


@router.post("/open-dates/{date_id}/remove")
def remove_date(
    request: Request, db: DB, _: AdminUser, background: BackgroundTasks, date_id: int
):
    open_date = find(db, OpenDate, date_id)
    booked = open_date.status == "booked"
    tell = notifications.show_cancelled if booked else notifications.request_answered
    return take_down(request, db, background, booking.remove_date, open_date, tell, "Date removed.")


@router.post("/shows/{show_id}/remove")
def remove_show(
    request: Request, db: DB, _: AdminUser, background: BackgroundTasks, show_id: int
):
    show, tell = find(db, Show, show_id), notifications.show_cancelled
    return take_down(request, db, background, booking.remove_show, show, tell, "Show removed.")


def take_down(
    request: Request, db: Session, background: BackgroundTasks, action, row, tell, message: str
):
    """Run a removal, then email each affected band the message built by `tell`."""
    try:
        declined = action(db, row)
        db.commit()
        for item in declined:
            background.add_task(mail.send, tell(item))
        flash(request, message)
    except BookingError as error:
        db.rollback()
        flash(request, str(error))
    return redirect("/admin/dates")


# Approve and remove profiles. {kind} matches any word, so these stay below the routes above.


def set_status(request: Request, db: Session, kind: Kind, profile_id: int, status: str, verb: str):
    profile = find(db, PROFILES[kind], profile_id)
    back = "/admin" if profile.status == "pending" else "/admin/profiles"
    profile.status = status
    db.commit()
    flash(request, f"{verb} {profile.name}.")
    return redirect(back)


@router.post("/{kind}/{profile_id}/approve")
def approve(request: Request, db: DB, _: AdminUser, kind: Kind, profile_id: int):
    return set_status(request, db, kind, profile_id, "approved", "Approved")


@router.post("/{kind}/{profile_id}/remove")
def remove(request: Request, db: DB, _: AdminUser, kind: Kind, profile_id: int):
    return set_status(request, db, kind, profile_id, "removed", "Removed")
