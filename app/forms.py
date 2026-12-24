"""Cleaning and checking what people type into profile forms."""
from datetime import date, datetime, time
from urllib.parse import urlsplit

from pydantic import BaseModel

from app.models import AGES, LOOKING_FOR, PAY_TYPES, BandProfile, OpenDate, VenueProfile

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


def parse_number(label: str, value: str, highest: int) -> tuple[int | None, list[str]]:
    """A whole number from 1 to `highest`, or None if left blank, plus any problem."""
    value = clean_line(value)
    if not value:
        return None, []
    try:
        number = int(value)
    except ValueError:
        number = 0
    if 1 <= number <= highest:
        return number, []
    return None, [f"{label} must be a whole number from 1 to {highest:,}, or blank."]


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
        capacity, problems = parse_number("Capacity", capacity_text, MAX_CAPACITY)
        errors += problems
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


def parse_time(value: str) -> time | None:
    try:
        return datetime.strptime(value.strip(), "%H:%M").time()
    except ValueError:
        return None


class DateForm(BaseModel):
    date: str = ""
    genres: str = ""
    pay_type: str = ""
    pay_amount: str = ""
    set_minutes: str = ""
    start_time: str = ""
    ages: str = ""
    notes: str = ""

    @classmethod
    def from_open_date(cls, open_date: OpenDate) -> "DateForm":
        return cls(
            date=open_date.date.isoformat(),
            genres=", ".join(open_date.genre_list),
            pay_type=open_date.pay_type,
            pay_amount=str(open_date.pay_amount or ""),
            set_minutes=str(open_date.set_minutes or ""),
            start_time=f"{open_date.start_time:%H:%M}" if open_date.start_time else "",
            ages=open_date.ages,
            notes=open_date.notes,
        )

    def parse(self) -> tuple[dict, list[str]]:
        """Column values for an OpenDate, and what's wrong with them."""
        genres = ",".join(clean_tags(self.genres))
        notes = clean_text(self.notes)
        errors = check_length("Genres", genres, 300) + check_length("Notes", notes, MAX_TEXT_LENGTH)
        day = parse_date(self.date)
        if day is None:
            errors.append("Enter a date.")
        start_time = parse_time(self.start_time)
        if self.start_time.strip() and start_time is None:
            errors.append("Enter the start time as hours and minutes, or leave it blank.")
        set_minutes, problems = parse_number("Set length", self.set_minutes, 600)
        errors += problems

        pay_type = self.pay_type if self.pay_type in PAY_TYPES else ""
        pay_amount = None
        if pay_type == "flat":
            pay_amount, problems = parse_number("A flat fee", self.pay_amount, 100_000)
            errors += problems
        elif pay_type == "door":
            pay_amount, problems = parse_number("The band's percent of the door", self.pay_amount, 100)
            errors += problems
        elif clean_line(self.pay_amount):
            errors.append("Choose a flat fee or door split to go with the amount, or clear it.")
        return {
            "date": day,
            "genres": genres,
            "pay_type": pay_type,
            "pay_amount": pay_amount,
            "set_minutes": set_minutes,
            "start_time": start_time,
            "ages": self.ages if self.ages in AGES else "",
            "notes": notes,
        }, errors
