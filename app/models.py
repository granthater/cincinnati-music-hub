"""Database tables, as laid out in SPEC.md."""
import datetime as dt

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, ForeignKey, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

LOOKING_FOR = ["booking shows", "needs drummer", "needs bassist", "recording", "collab"]
AGES = ["all ages", "18+", "21+"]
PAY_TYPES = {"flat": "Flat fee", "door": "Door split", "tips": "Tips"}


def one_of(column: str, *values: str) -> CheckConstraint:
    allowed = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=f"ck_{column}")


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def split_tags(value: str) -> list[str]:
    return [tag for tag in value.split(",") if tag]


class User(Base):
    __tablename__ = "users"
    __table_args__ = (one_of("role", "band", "venue", "admin"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    band: Mapped["BandProfile | None"] = relationship(back_populates="user")
    venue: Mapped["VenueProfile | None"] = relationship(back_populates="user")


class BandProfile(Base):
    __tablename__ = "band_profiles"
    __table_args__ = (one_of("status", "pending", "approved", "removed"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    bio: Mapped[str] = mapped_column(Text, default="")
    genres: Mapped[str] = mapped_column(String(300), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    links: Mapped[list] = mapped_column(JSON, default=list)
    photo_url: Mapped[str] = mapped_column(String(500), default="")
    looking_for: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)

    user: Mapped[User] = relationship(back_populates="band")
    requests: Mapped[list["ShowRequest"]] = relationship(back_populates="band")
    shows: Mapped[list["Show"]] = relationship(back_populates="band", order_by="Show.date")

    @property
    def genre_list(self) -> list[str]:
        return split_tags(self.genres)

    @property
    def looking_for_list(self) -> list[str]:
        return split_tags(self.looking_for)


class VenueProfile(Base):
    __tablename__ = "venue_profiles"
    __table_args__ = (one_of("status", "pending", "approved", "removed"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(String(200), default="")
    capacity: Mapped[int | None]
    bio: Mapped[str] = mapped_column(Text, default="")
    links: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)

    user: Mapped[User] = relationship(back_populates="venue")
    open_dates: Mapped[list["OpenDate"]] = relationship(
        back_populates="venue", order_by="OpenDate.date"
    )
    shows: Mapped[list["Show"]] = relationship(back_populates="venue", order_by="Show.date")


class OpenDate(Base):
    __tablename__ = "open_dates"
    __table_args__ = (one_of("status", "open", "requested", "booked", "closed"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    venue_id: Mapped[int] = mapped_column(ForeignKey("venue_profiles.id"), index=True)
    date: Mapped[dt.date] = mapped_column(Date, index=True)
    genres: Mapped[str] = mapped_column(String(300), default="")  # blank means any
    pay_type: Mapped[str] = mapped_column(String(20), default="")
    pay_amount: Mapped[int | None]  # dollars for a flat fee, percent for a door split
    set_minutes: Mapped[int | None]
    start_time: Mapped[dt.time | None] = mapped_column(Time)
    ages: Mapped[str] = mapped_column(String(20), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")

    venue: Mapped[VenueProfile] = relationship(back_populates="open_dates")
    requests: Mapped[list["ShowRequest"]] = relationship(
        back_populates="open_date", order_by="ShowRequest.created_at"
    )

    @property
    def genre_list(self) -> list[str]:
        return split_tags(self.genres)

    @property
    def pay(self) -> str:
        if self.pay_amount and self.pay_type == "flat":
            return f"${self.pay_amount:,} flat fee"
        if self.pay_amount and self.pay_type == "door":
            return f"{self.pay_amount}% of the door"
        return PAY_TYPES.get(self.pay_type, "")


class ShowRequest(Base):
    __tablename__ = "show_requests"
    __table_args__ = (one_of("status", "pending", "accepted", "declined", "withdrawn"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    band_id: Mapped[int] = mapped_column(ForeignKey("band_profiles.id"), index=True)
    open_date_id: Mapped[int] = mapped_column(ForeignKey("open_dates.id"), index=True)
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    band: Mapped[BandProfile] = relationship(back_populates="requests")
    open_date: Mapped[OpenDate] = relationship(back_populates="requests")
    show: Mapped["Show | None"] = relationship(back_populates="request")


class Show(Base):
    __tablename__ = "shows"

    id: Mapped[int] = mapped_column(primary_key=True)
    show_request_id: Mapped[int] = mapped_column(ForeignKey("show_requests.id"), unique=True)
    date: Mapped[dt.date] = mapped_column(Date, index=True)
    venue_id: Mapped[int] = mapped_column(ForeignKey("venue_profiles.id"), index=True)
    band_id: Mapped[int] = mapped_column(ForeignKey("band_profiles.id"), index=True)

    request: Mapped[ShowRequest] = relationship(back_populates="show")
    venue: Mapped[VenueProfile] = relationship(back_populates="shows")
    band: Mapped[BandProfile] = relationship(back_populates="shows")
