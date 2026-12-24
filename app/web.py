"""Helpers shared by the routes: rendering, flash messages, the current user."""
from datetime import date, datetime, time
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BandProfile, User, VenueProfile

DB = Annotated[Session, Depends(get_db)]

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def today() -> date:
    """Today's date in Cincinnati, whatever the server's clock is set to."""
    return datetime.now(ZoneInfo("America/New_York")).date()


def long_date(value: date) -> str:
    return f"{value:%A, %B} {value.day}, {value.year}"


def clock(value: time) -> str:
    minutes = f":{value.minute:02}" if value.minute else ""
    return f"{value.hour % 12 or 12}{minutes} {'AM' if value.hour < 12 else 'PM'}"


templates.env.filters["long_date"] = long_date
templates.env.filters["clock"] = clock


def render(request: Request, template: str, status_code: int = 200, **context):
    context["flashes"] = request.session.pop("flashes", [])
    return templates.TemplateResponse(request, template, context, status_code=status_code)


def flash(request: Request, message: str) -> None:
    request.session["flashes"] = request.session.get("flashes", []) + [message]


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def load_user(request: Request, db: DB) -> None:
    """Runs before every route: rejects cross-site form posts, then looks up the login."""
    if request.method == "POST" and request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403)
    user_id = request.session.get("user_id")
    request.state.user = db.get(User, user_id) if user_id else None


def can_view(request: Request, profile: BandProfile | VenueProfile) -> bool:
    """Approved profiles are public. Others are visible to their owner and to admins."""
    user = request.state.user
    return profile.status == "approved" or bool(
        user and (user.role == "admin" or user.id == profile.user_id)
    )


class LoginRequired(Exception):
    pass


def require_role(*roles: str):
    def dependency(request: Request) -> User:
        user = request.state.user
        if user is None:
            raise LoginRequired
        if roles and user.role not in roles:
            raise HTTPException(403)
        return user

    return dependency


AnyUser = Annotated[User, Depends(require_role())]
BandUser = Annotated[User, Depends(require_role("band"))]
VenueUser = Annotated[User, Depends(require_role("venue"))]
AdminUser = Annotated[User, Depends(require_role("admin"))]
