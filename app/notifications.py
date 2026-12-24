"""The emails the app sends about show requests."""
from app.mail import Message
from app.models import ShowRequest
from app.web import long_date


def request_received(request: ShowRequest) -> Message:
    venue, band = request.open_date.venue, request.band
    date = long_date(request.open_date.date)
    return Message(
        to_name=venue.name,
        to_email=venue.user.email,
        subject=f"{band.name} wants to play on {date}",
        body=(
            f"{band.name} asked to play {venue.name} on {date}.\n\n"
            f"Their message:\n\n{request.message}\n\n"
            "Log in to Cincinnati Music Hub to accept or decline."
        ),
    )


def _to_band(request: ShowRequest, subject: str, body: str) -> Message:
    return Message(request.band.name, request.band.user.email, subject, body)


def request_answered(request: ShowRequest) -> Message:
    venue, date = request.open_date.venue.name, long_date(request.open_date.date)
    if request.status == "accepted":
        return _to_band(
            request,
            f"You're playing {venue} on {date}",
            f"{venue} accepted your request for {date}. "
            "The show is on the Cincinnati Music Hub calendar.",
        )
    return _to_band(
        request,
        f"{venue} declined your request for {date}",
        f"{venue} won't be booking you for {date}. "
        "Log in to Cincinnati Music Hub to find other open dates.",
    )


def show_cancelled(request: ShowRequest) -> Message:
    venue, date = request.open_date.venue.name, long_date(request.open_date.date)
    return _to_band(
        request,
        f"Your show at {venue} on {date} was removed",
        f"An admin removed your show at {venue} on {date} from Cincinnati Music Hub, "
        "so your request is now declined.",
    )
