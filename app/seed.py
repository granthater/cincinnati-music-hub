"""Fill a development database with fake data: python -m app.seed"""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal, run_migrations
from app.models import BandProfile, OpenDate, User, VenueProfile
from app.security import hash_password
from app.web import today

SEED_PASSWORD = "musichub-dev"  # fake accounts only; the seed refuses to run in production

VENUES = [
    ("The Lantern Room", "101 Example St, Northside", 180, "Brick-walled club with a low stage and a loud PA."),
    ("Riverbend Tap", "202 Example Ave, Covington", 90, "Neighborhood bar with live music on weekends."),
    ("Foundry Hall", "303 Example Pkwy, Over-the-Rhine", 450, "Converted foundry with a full light rig."),
]

BANDS = [
    ("Queen City Static", "rock,punk", "Cincinnati", "booking shows", "Three-piece garage punk, fast and short songs."),
    ("Paper Riverboats", "folk,americana", "Covington", "booking shows,needs bassist", "Porch songs with two-part harmony."),
    ("Mill Creek Drive", "indie,rock", "Cincinnati", "needs drummer,recording", "Jangly guitars and long drives home."),
    ("Velvet Incline", "soul,funk", "Newport", "booking shows,collab", "Seven-piece soul band with horns."),
    ("Night Bus 17", "electronic", "Cincinnati", "collab", "Analog synths and drum machines."),
]

# (venue number, days from today, notes)
OPEN_DATES = [
    (0, 7, "Punk or garage preferred. Door split."),
    (0, 14, "All genres. $200 flat."),
    (0, 28, "Three-band bill, door split."),
    (0, 35, ""),
    (1, 9, "Acoustic or folk. $150 plus tips."),
    (1, 16, "Any genre, two sets."),
    (1, 23, "Americana night."),
    (2, 21, "Full production. 70/30 door split."),
    (2, 42, "Soul, funk, or R&B."),
    (2, 56, "Electronic night. Capacity 450."),
]


def seed(db: Session) -> bool:
    """Add the fake data. Does nothing if the database already has users."""
    if db.scalar(select(User.id).limit(1)):
        return False
    password_hash = hash_password(SEED_PASSWORD)

    def user(email: str, role: str) -> User:
        return User(email=email, password_hash=password_hash, role=role)

    db.add(user("admin@example.com", "admin"))
    venues = [
        VenueProfile(
            user=user(f"venue{n}@example.com", "venue"),
            name=name, address=address, capacity=capacity, bio=bio,
            links=[f"https://example.com/venue{n}"], status="approved",
        )
        for n, (name, address, capacity, bio) in enumerate(VENUES, start=1)
    ]
    bands = [
        BandProfile(
            user=user(f"band{n}@example.com", "band"),
            name=name, genres=genres, city=city, looking_for=looking_for, bio=bio,
            links=[f"https://example.com/band{n}"], status="approved",
        )
        for n, (name, genres, city, looking_for, bio) in enumerate(BANDS, start=1)
    ]
    dates = [
        OpenDate(venue=venues[v], date=today() + timedelta(days=days), notes=notes)
        for v, days, notes in OPEN_DATES
    ]
    db.add_all(venues + bands + dates)
    db.commit()
    return True


def main() -> None:
    if settings.production:
        raise SystemExit("The seed script adds fake accounts, so it won't run in production.")
    run_migrations()
    with SessionLocal() as db:
        if seed(db):
            print("Added 3 venues, 5 bands, 10 open dates, and an admin.")
        else:
            print("The database already has users. Nothing was added.")


if __name__ == "__main__":
    main()
