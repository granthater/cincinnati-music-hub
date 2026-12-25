# Working agreement for this repo

## Stack
- Python 3.12, FastAPI, SQLAlchemy, SQLite (dev/test), Jinja2 templates, pytest
- No JavaScript framework. Plain HTML and CSS only.

## Commands
- Install: `pip install -r requirements.txt`
- Run dev server: `uvicorn app.main:app --reload`
- Run tests: `pytest -q`
- Seed data: `python -m app.seed`

## Rules
- Read SPEC.md before starting any milestone. Work the milestones in order.
- Don't stop to ask questions. If the spec is ambiguous, choose the simplest option that fits the spec, record it in DECISIONS.md with a one-line reason, and continue.
- Write tests before or alongside each feature. Never mark a milestone done with failing tests.
- Run the app and check each feature's main path in a browser (or with a scripted request) before finishing a milestone.
- Passwords must be hashed. Never log passwords, session secrets, or email contents with real addresses.
- Keep the directory structure simple: `app/` for code, `app/templates/` for Jinja2, `app/static/` for CSS, `tests/` for pytest.
- Commit after each milestone with a message like `milestone 2: band profiles and directory`.
- Update README.md at the end of each milestone: what works, how to run it, and what's left.

## Scope
- Do not add features outside SPEC.md. If you think one is needed, note it in DECISIONS.md under "Suggested later."
- Do not add paid services, external APIs, or payment code.

## Status
- Milestones 1-7 are built. Next ideas are in DECISIONS.md under "Suggested later".
- Never verified: a real `docker build`, a live Postgres server, a real SMTP server.
- On Windows, uvicorn `--reload` hangs without a console; restart the server instead.
