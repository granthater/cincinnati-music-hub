import dataclasses

import pytest

from app import about
from app.config import settings
from app.routes import home

WORDS = {
    "NAME": "Pat Example", "WHY": "Because <we> need it.\n\nReally.", "CONTACT_EMAIL": "pat@example.com",
    "HOW_IT_WAS_BUILT": "By hand and by tool.", "PROMISES": "We keep them.",
}


def fill(monkeypatch, words):
    for name in WORDS:
        monkeypatch.setattr(about, name, words.get(name, ""))


@pytest.fixture
def production(monkeypatch):
    monkeypatch.setattr(home, "settings", dataclasses.replace(settings, production=True))


def test_about_is_linked_and_explains_matching(client):
    assert 'href="/about"' in client.get("/").text
    assert "How dates and bands are matched" in client.get("/about").text


def test_unwritten_parts_are_pointed_out_in_development(client, monkeypatch):
    fill(monkeypatch, {})
    assert client.get("/about").text.count("Not written yet") == len(WORDS)


def test_unwritten_parts_are_left_out_in_production(client, monkeypatch, production):
    fill(monkeypatch, {"NAME": "  \n"})
    page = client.get("/about").text
    assert "How dates and bands are matched" in page
    for text in ("Not written yet", "Promises", "How this was built", "Get in touch"):
        assert text not in page


def test_written_parts_appear(client, monkeypatch, production):
    fill(monkeypatch, WORDS)
    page = client.get("/about").text
    for text in ("Pat Example", "Because &lt;we&gt; need it.", "By hand and by tool.", "We keep them.", "mailto:pat@example.com"):
        assert text in page
