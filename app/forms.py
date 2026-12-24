"""Cleaning and checking what people type into profile forms."""
from datetime import date
from urllib.parse import urlsplit

from pydantic import BaseModel

from app.models import LOOKING_FOR, BandProfile, VenueProfile

MAX_LINKS = 10
MAX_URL_LENGTH = 500
MAX_TEXT_LENGTH = 5000
MAX_CAPACITY = 100_000


def clean_line(value: str) -> str:
    """One line of text with tidy spacing."""
    return " ".join(value.replace("\x00", "").split())


def clean_text(value: str) -> str:
    """Several lines of text with plain newlines."""
    return value.replace("\x00", "").replace("\r\n", "\n").strip()


def clean_tags(value: str) -> list[str]:
    """'Rock,  Indie Pop, rock' becomes ['rock', 'indie pop']."""
    tags = (clean_line(tag).lower() for tag in value.split(","))
    return list(dict.fromkeys(tag for tag in tags if tag))


def is_web_url(value: str) -> bool:
    """Only http(s) links are allowed, so a profile can't carry a javascript: link."""
    try:
        parts = urlsplit(value)
        return parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        return False


def link_lines(value: str) -> list[str]:
    return [line for line in map(clean_line, value.splitlines()) if line]


def check_length(label: str, value: str, limit: int) -> list[str]:
    return [f"{label} can be at most {limit} characters."] if len(value) > limit else []


def check_name(name: str) -> list[str]:
    return ["Enter a name."] if not name else check_length("Name", name, 100)


def check_links(links: list[str]) -> list[str]:
    errors = []
    if len(links) > MAX_LINKS:
        errors.append(f"Add at most {MAX_LINKS} links.")
    if any(not is_web_url(link) or len(link) > MAX_URL_LENGTH for link in links):
        errors.append("Links must be full web addresses starting with http:// or https://, one per line.")
    return errors


class BandForm(BaseModel):
    name: str = ""
    bio: str = ""
    genres: str = ""
    city: str = ""
    links: str = ""
    photo_url: str = ""
    looking_for: list[str] = []

    @classmethod
    def from_profile(cls, band: BandProfile | None) -> "BandForm":
        if band is None:
            return cls()
        return cls(
            name=band.name,
            bio=band.bio,
            genres=", ".join(band.genre_list),
            city=band.city,
            links="\n".join(band.links),
            photo_url=band.photo_url,
            looking_for=band.looking_for_list,
        )

    def save_to(self, band: BandProfile) -> list[str]:
        """Copy the form into the profile, or return what's wrong and change nothing."""
        name, city, photo_url = map(clean_line, (self.name, self.city, self.photo_url))
        bio = clean_text(self.bio)
        genres = ",".join(clean_tags(self.genres))
        links = link_lines(self.links)
        errors = (
            check_name(name)
            + check_length("Bio", bio, MAX_TEXT_LENGTH)
            + check_length("Genres", genres, 300)
            + check_length("City", city, 100)
            + check_links(links)
        )
        if photo_url and (not is_web_url(photo_url) or len(photo_url) > MAX_URL_LENGTH):
            errors.append("The photo must be a full web address starting with http:// or https://.")
        if errors:
            return errors
        band.name, band.city, band.photo_url, band.bio = name, city, photo_url, bio
        band.genres, band.links = genres, links
        band.looking_for = ",".join(tag for tag in LOOKING_FOR if tag in self.looking_for)
        return []


class VenueForm(BaseModel):
    name: str = ""
    address: str = ""
    capacity: str = ""
    bio: str = ""
    links: str = ""

    @classmethod
    def from_profile(cls, venue: VenueProfile | None) -> "VenueForm":
        if venue is None:
            return cls()
        return cls(
            name=venue.name,
            address=venue.address,
            capacity="" if venue.capacity is None else str(venue.capacity),
            bio=venue.bio,
            links="\n".join(venue.links),
        )

    def save_to(self, venue: VenueProfile) -> list[str]:
        """Copy the form into the profile, or return what's wrong and change nothing."""
        name, address, capacity_text = map(clean_line, (self.name, self.address, self.capacity))
        bio = clean_text(self.bio)
        links = link_lines(self.links)
        errors = (
            check_name(name)
            + check_length("Address", address, 200)
            + check_length("Bio", bio, MAX_TEXT_LENGTH)
            + check_links(links)
        )
        capacity = None
        if capacity_text:
            try:
                capacity = int(capacity_text)
            except ValueError:
                capacity = 0
            if not 1 <= capacity <= MAX_CAPACITY:
                errors.append(f"Capacity must be a whole number from 1 to {MAX_CAPACITY:,}, or blank.")
        if errors:
            return errors
        venue.name, venue.address, venue.capacity = name, address, capacity
        venue.bio, venue.links = bio, links
        return []


def parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None
