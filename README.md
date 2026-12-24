# Cincinnati Music Hub

A web app where Cincinnati bands, venues, and promoters find each other. Bands promote their
music and request shows; venues post open dates and choose who plays. The full specification is
in [SPEC.md](SPEC.md), and choices the spec left open are in [DECISIONS.md](DECISIONS.md).

## Local setup

You need Python 3.12. In PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload
```

On macOS or Linux, use `python3.12 -m venv .venv` and `source .venv/bin/activate`. Then open
http://localhost:8000.

The app creates and updates its database tables when it starts. In development the database is
`musichub.db` in this folder; delete that file to start over.

### Seeded accounts

`python -m app.seed` adds fake accounts, all with the password `musichub-dev`:
`admin@example.com`, `venue1@example.com` to `venue3@example.com`, and `band1@example.com` to
`band5@example.com`. It does nothing if the database already has users, and it won't run in
production.

### Making an admin

There is no admin signup. Sign up normally, then change the role in the database:

```sql
UPDATE users SET role = 'admin' WHERE email = 'you@example.com';
```

## Tests

```
pytest -q
```

Tests use an in-memory database and never touch `musichub.db`.

## Configuration

| Variable | Development default | Meaning |
| --- | --- | --- |
| `SECRET_KEY` | a fixed development key | Signs session cookies. At least 32 random characters in production. |
| `DATABASE_URL` | `sqlite:///./musichub.db` | SQLite or Postgres URL. |
| `EMAIL_BACKEND` | `log` | How email is sent. Used from milestone 6. |
| `APP_ENV` | `development` | Set to `production` to require the three above and send cookies over HTTPS only. |

## Changing the database

Edit `app/models.py`, then run `alembic revision --autogenerate -m "what changed"` and review the
new file in `app/migrations/versions/`. A test fails if the models and migrations disagree.

## Milestones

### 1. Foundation (done)
- Sign up as a band or venue, log in, and log out. Passwords are hashed with bcrypt.
- Database tables, migrations, configuration, and the seed script.

### 2. Band profiles and directory (done)
- Bands create and edit a profile at `/my/band`. New profiles are `pending` and hidden from the public.
- `/bands` lists approved bands, with genre and looking-for filters.
- Each band's page shows its whole profile and its upcoming confirmed shows.

### 3. Venue profiles and open dates (done)
- Venues create and edit a profile at `/my/venue`. New profiles are `pending`.
- Venues add, edit, and remove open dates at `/my/venue/dates`.
- `/venues` lists approved venues, and each venue's page lists its open dates.
- `/find-a-show` lists every open date at approved venues, soonest first.

### 4. Show requests (done)
- Bands with an approved profile request an open date with a message, and optionally songs or a link.
- `/my/requests` shows a band its requests and lets it withdraw pending ones.
- `/my/venue/requests` shows a venue its pending requests, to accept or decline.
- Accepting books the date, creates the show, and declines every other pending request for that date.

### 5. Calendar and admin (done)
- `/calendar` shows every confirmed show, grouped by week, with links to the band and venue.
- `/admin` is the queue of profiles waiting for approval. Admins approve, edit, or remove them.
- `/admin/profiles` lists every profile, so admins can also change approved ones or restore removed ones.
- `/admin/dates` lets admins edit or remove open dates and remove shows.

### What's left
- 6: email and deployment
