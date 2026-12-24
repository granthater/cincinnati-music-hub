from fastapi import APIRouter, Request

from app import about
from app.config import settings
from app.web import AnyUser, render

router = APIRouter()


@router.get("/")
def home(request: Request):
    return render(request, "home.html")


@router.get("/about")
def about_page(request: Request):
    return render(request, "about.html", about=about, drafting=not settings.production)


@router.get("/dashboard")
def dashboard(request: Request, user: AnyUser):
    return render(request, "dashboard.html")
