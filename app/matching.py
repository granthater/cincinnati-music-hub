"""Matching: which open dates suit a band, and which bands suit an open date.

A match needs a shared genre, or a date open to any genre. Closer genre matches come first. Nights
the band is already booked, and dates it has already asked for, are left out.
"""
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.listings import approved_bands, available_dates
from app.models import BandProfile, OpenDate, Show, ShowRequest


@dataclass(frozen=True)
class Match:
    band: BandProfile
    open_date: OpenDate
    genres: list[str]  # the shared ones; empty when the date takes any genre

    @property
    def reason(self) -> str:
        start = f"Matches {', '.join(self.genres)}" if self.genres else "Open to any genre"
        return f"{start} · free that night"


def _key(genre: str) -> str:
    return genre.replace("-", " ")  # so "hip-hop" matches "hip hop"


def _match(band: BandProfile, open_date: OpenDate) -> Match | None:
    plays = {_key(genre) for genre in band.genre_list}
    shared = [genre for genre in open_date.genre_list if _key(genre) in plays]
    return Match(band, open_date, shared) if shared or not open_date.genres else None


def dates_for_band(db: Session, band: BandProfile) -> list[Match]:
    """Genre matches first, then dates open to anyone; soonest first within each."""
    query = available_dates().where(
        OpenDate.date.not_in(select(Show.date).where(Show.band_id == band.id)),
        OpenDate.id.not_in(select(ShowRequest.open_date_id).where(ShowRequest.band_id == band.id)),
    )
    matches = [match for date in db.scalars(query) if (match := _match(band, date))]
    return sorted(matches, key=lambda match: not match.genres)


def bands_for_date(db: Session, open_date: OpenDate) -> list[Match]:
    """Bands that are booking shows, most shared genres first, then by name."""
    busy = set(db.scalars(select(Show.band_id).where(Show.date == open_date.date)))
    asked = set(
        db.scalars(select(ShowRequest.band_id).where(ShowRequest.open_date_id == open_date.id))
    )
    matches = [
        match
        for band in approved_bands(db, looking_for="booking shows")
        if band.id not in busy | asked and (match := _match(band, open_date))
    ]
    return sorted(matches, key=lambda match: -len(match.genres))
