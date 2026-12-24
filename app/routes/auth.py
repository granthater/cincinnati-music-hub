import re
from typing import Annotated

from fastapi import APIRouter, Form, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import User
from app.security import (
    MAX_PASSWORD_BYTES,
    MIN_PASSWORD_LENGTH,
    hash_password,
    verify_password,
)
from app.web import DB, redirect, render

router = APIRouter()

EMAIL_PATTERN = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
Field = Annotated[str, Form()]


def log_in(request: Request, user: User) -> None:
    request.session.clear()
    request.session["user_id"] = user.id


@router.get("/signup")
def signup_form(request: Request):
    return render(request, "signup.html", errors=[], email="", role="")


@router.post("/signup")
def signup(request: Request, db: DB, email: Field = "", password: Field = "", role: Field = ""):
    email = email.strip().lower()
    errors = []
    if role not in ("band", "venue"):
        errors.append("Choose whether you're a band or a venue.")
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        errors.append("Enter a valid email address.")
    elif db.scalar(select(User.id).where(User.email == email)):
        errors.append("That email already has an account. Log in instead.")
    if len(password) < MIN_PASSWORD_LENGTH:
        errors.append(f"Use a password with at least {MIN_PASSWORD_LENGTH} characters.")
    elif len(password.encode()) > MAX_PASSWORD_BYTES:
        errors.append("That password is too long. Use 72 characters or fewer.")

    if not errors:
        user = User(email=email, password_hash=hash_password(password), role=role)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:  # the same email signed up a moment earlier
            db.rollback()
            errors.append("That email already has an account. Log in instead.")
        else:
            log_in(request, user)
            return redirect("/dashboard")
    return render(request, "signup.html", 400, errors=errors, email=email, role=role)


@router.get("/login")
def login_form(request: Request):
    return render(request, "login.html", errors=[], email="")


@router.post("/login")
def login(request: Request, db: DB, email: Field = "", password: Field = ""):
    email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None):
        errors = ["That email and password don't match an account."]
        return render(request, "login.html", 400, errors=errors, email=email)
    log_in(request, user)
    return redirect("/dashboard")


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return redirect("/")
