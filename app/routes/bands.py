from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request

from app.forms import BandForm, clean_line
from app.listings import approved_bands, confirmed_shows, genres_in_use
from app.matching import dates_for_band
from app.models import LOOKING_FOR, BandProfile, Show
from app.web import DB, BandUser, can_view, flash, redirect, render, today

router = APIRouter()


@router.get("/bands")
def directory(request: Request, db: DB, genre: str = "", looking_for: str = ""):
    genre = clean_line(genre).lower()
    if looking_for not in LOOKING_FOR:
        looking_for = ""
    return render(
        request,
        "bands.html",
        bands=approved_bands(db, genre, looking_for),
        genres=genres_in_use(db),
        looking_for_options=LOOKING_FOR,
        genre=genre,
        looking_for=looking_for,
    )


@router.get("/bands/{band_id}")
def band_page(request: Request, db: DB, band_id: int):
    band = db.get(BandProfile, band_id)
    if band is None or not can_view(request, band):
        raise HTTPException(404)
    upcoming = confirmed_shows().where(Show.band_id == band.id, Show.date >= today())
    return render(request, "band.html", band=band, shows=db.scalars(upcoming).all())


def band_form_page(request: Request, form: BandForm, errors: list[str], heading: str):
    return render(
        request,
        "band_form.html",
        400 if errors else 200,
        form=form,
        errors=errors,
        heading=heading,
        looking_for_options=LOOKING_FOR,
    )


def own_heading(band: BandProfile | None) -> str:
    return "Edit your band profile" if band else "Create your band profile"


@router.get("/my/band")
def edit_form(request: Request, user: BandUser):
    return band_form_page(request, BandForm.from_profile(user.band), [], own_heading(user.band))


@router.post("/my/band")
def save(request: Request, db: DB, user: BandUser, form: Annotated[BandForm, Form()]):
    heading = own_heading(user.band)
    band = user.band or BandProfile(user_id=user.id, status="pending")
    errors = form.save_to(band)
    if errors:
        return band_form_page(request, form, errors, heading)
    db.add(band)
    db.commit()
    flash(request, "Profile saved.")
    return redirect(f"/bands/{band.id}")


@router.get("/my/matching-dates")
def matching_dates(request: Request, db: DB, user: BandUser):
    matches = dates_for_band(db, user.band) if user.band else []
    reasons = {match.open_date.id: match.reason for match in matches}
    return render(request, "matching_dates.html", band=user.band, matches=matches, reasons=reasons)
