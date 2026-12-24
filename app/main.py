"""The FastAPI application."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.db import run_migrations
from app.routes import admin, auth, bands, calendar, home, requests, venues
from app.web import LoginRequired, flash, load_user, redirect, render


@asynccontextmanager
async def lifespan(_app: FastAPI):
    run_migrations()
    yield


app = FastAPI(
    title="Cincinnati Music Hub",
    lifespan=lifespan,
    dependencies=[Depends(load_user)],
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="session",
    max_age=14 * 24 * 60 * 60,
    same_site="lax",
    https_only=settings.production,
)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

for module in (home, auth, bands, venues, requests, calendar, admin):
    app.include_router(module.router)


ERROR_MESSAGES = {
    403: ("Not allowed", "Your account can't do that."),
    404: ("Not found", "That page doesn't exist, or it isn't public."),
}


@app.exception_handler(HTTPException)
def http_error(request: Request, exc: HTTPException):
    title, message = ERROR_MESSAGES.get(
        exc.status_code, ("Something went wrong", "That request couldn't be handled.")
    )
    return render(request, "error.html", exc.status_code, title=title, message=message)


@app.exception_handler(RequestValidationError)
def bad_request(request: Request, _exc: RequestValidationError):
    return http_error(request, HTTPException(404 if request.method == "GET" else 400))


@app.exception_handler(LoginRequired)
def login_required(request: Request, _exc: LoginRequired):
    flash(request, "Log in to continue.")
    return redirect("/login")
