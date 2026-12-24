"""Sending email through the backend named by EMAIL_BACKEND.

    log                                             write to logs/email.log, send nothing
    smtp://user:password@host:587?from=a@b.com      send, upgrading to TLS with STARTTLS
    smtps://user:password@host:465?from=a@b.com     send over TLS from the start
"""
import logging
import re
import smtplib
import ssl
from dataclasses import dataclass
from email.headerregistry import Address
from email.message import EmailMessage
from pathlib import Path
from typing import Protocol
from urllib.parse import parse_qs, unquote, urlsplit

from app.config import settings
from app.models import utcnow

logger = logging.getLogger("uvicorn.error")

LOG_FILE = Path("logs/email.log")
EMAIL_ADDRESS = re.compile(r"([^\s@<>,;:]?)[^\s@<>,;:]*@[^\s@<>,;:]+")


@dataclass(frozen=True)
class Message:
    to_name: str
    to_email: str
    subject: str
    body: str


class Backend(Protocol):
    def deliver(self, message: Message) -> None: ...


class LogBackend:
    """Writes messages to a file, with every email address masked."""

    def deliver(self, message: Message) -> None:
        text = (
            f"--- {utcnow():%Y-%m-%d %H:%M:%S} UTC\n"
            f"To: {message.to_name} <{message.to_email}>\n"
            f"Subject: {message.subject}\n\n{message.body}\n\n"
        )
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as file:
            file.write(EMAIL_ADDRESS.sub(r"\1***@***", text))


class SmtpBackend:
    def __init__(self, url: str):
        parts = urlsplit(url)
        sender = parse_qs(parts.query).get("from", [""])[0]
        if not parts.hostname or "@" not in sender:
            raise ValueError
        self.sender = Address("Cincinnati Music Hub", addr_spec=sender)
        self.tls_from_start = parts.scheme == "smtps"
        self.host = parts.hostname
        self.port = parts.port or (465 if self.tls_from_start else 587)
        self.username = unquote(parts.username or "")
        self.password = unquote(parts.password or "")

    def deliver(self, message: Message) -> None:
        email = EmailMessage()
        email["From"] = self.sender
        email["To"] = Address(message.to_name, addr_spec=message.to_email)
        email["Subject"] = message.subject
        email.set_content(message.body)
        tls = ssl.create_default_context()
        if self.tls_from_start:
            server = smtplib.SMTP_SSL(self.host, self.port, timeout=15, context=tls)
        else:
            server = smtplib.SMTP(self.host, self.port, timeout=15)
        with server:
            if not self.tls_from_start:
                server.starttls(context=tls)
            if self.username:
                server.login(self.username, self.password)
            server.send_message(email)


def make_backend(value: str) -> Backend:
    if value == "log":
        return LogBackend()
    if value.startswith(("smtp://", "smtps://")):
        try:
            return SmtpBackend(value)
        except Exception:
            pass  # the error could quote the password, so it's replaced by the one below
    raise RuntimeError(
        "EMAIL_BACKEND must be 'log' or 'smtp://user:password@host:587?from=you@example.com'"
    ) from None


backend = make_backend(settings.email_backend)


def send(message: Message) -> None:
    """Runs after the response has gone out. A mail problem never undoes a booking."""
    try:
        backend.deliver(message)
    except Exception as error:
        # Only the type: SMTP errors can contain addresses.
        logger.error("Email could not be sent (%s)", type(error).__name__)
