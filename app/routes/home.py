from fastapi import APIRouter, Request

from app.web import AnyUser, render

router = APIRouter()


@router.get("/")
def home(request: Request):
    return render(request, "home.html")


@router.get("/dashboard")
def dashboard(request: Request, user: AnyUser):
    return render(request, "dashboard.html")
