"""Queries behind the public pages. Only approved profiles ever appear in them."""
from sqlalchemy import literal, select
from sqlalchemy.orm import Session, joinedload

from app.models import BandProfile, Show, VenueProfile


def has_tag(column, tag: str):
    """Match one whole tag in a comma-separated column."""
    return (literal(",") + column + literal(",")).contains(f",{tag},", autoescape=True)


def approved_bands(db: Session, genre: str = "", looking_for: str = "") -> list[BandProfile]:
    query = select(BandProfile).where(BandProfile.status == "approved").order_by(BandProfile.name)
    if genre:
        query = query.where(has_tag(BandProfile.genres, genre))
    if looking_for:
        query = query.where(has_tag(BandProfile.looking_for, looking_for))
    return list(db.scalars(query))


def genres_in_use(db: Session) -> list[str]:
    return sorted({genre for band in approved_bands(db) for genre in band.genre_list})


def confirmed_shows():
    """Shows whose band and venue are both public, soonest first. Add .where() to narrow it."""
    return (
        select(Show)
        .join(Show.band)
        .join(Show.venue)
        .where(BandProfile.status == "approved", VenueProfile.status == "approved")
        .options(joinedload(Show.band), joinedload(Show.venue))
        .order_by(Show.date, Show.id)
    )
