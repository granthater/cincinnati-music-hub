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
| `EMAIL_BACKEND` | `log` | `log`, or an SMTP URL. See below. |
| `APP_ENV` | `development` | Set to `production` to require the three above and send cookies over HTTPS only. |

### Email

- `log` sends nothing. It writes each message to `logs/email.log` with addresses masked.
- `smtp://user:password@host:587?from=you@example.com` sends through a mail server using STARTTLS.
- `smtps://user:password@host:465?from=you@example.com` does the same over TLS from the start.

If the username or password contains characters like `@`, `/`, or `:`, percent-encode them (`@` is
`%40`).

## Deployment

Build the image, then run it with your settings:

```
docker build -t cincinnati-music-hub .
docker run -p 8000:8000 --env-file .env cincinnati-music-hub
```

The `.env` file (never commit it) looks like this:

```
SECRET_KEY=<output of: python -c "import secrets; print(secrets.token_urlsafe(48))">
DATABASE_URL=postgresql://user:password@host:5432/musichub
EMAIL_BACKEND=smtp://user:password@host:587?from=shows@example.com
```

- The image sets `APP_ENV=production`, so it won't start if one of these is missing.
- Put it behind something that provides HTTPS, such as your host's proxy. Login cookies are only
  sent over HTTPS.
- To use SQLite instead of Postgres, set `DATABASE_URL=sqlite:////srv/data/musichub.db` and add
  `-v musichub-data:/srv/data` so the data outlives the container.
- Run one container at a time. It updates the database tables when it starts.
- Sign up, then follow "Making an admin" above to create the first admin.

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

### 6. Email and deployment (done)
- A venue gets an email when a band requests a date. A band gets one when its request is accepted or declined.
- `EMAIL_BACKEND` chooses between a log file and an SMTP server.
- A Dockerfile, and a production mode that refuses to start with missing settings.

### 7. Matching and show pages (done)
- Open dates have optional genres wanted, pay, set length, start time, and age limit, alongside the notes.
- `/my/matching-dates` shows a band the open dates that suit it. Venues get a "Matching bands" button on each open date. Every suggestion says why it's there.
- Each confirmed show has a public page at `/shows/<id>`, with a preview when its link is posted. It's linked from the calendar, the band's page, and the band's requests.
- `/about` explains how matching works. **Your own words go in `app/about.py`.** Unwritten parts show a reminder in development and are left out in production.

### What's left
All seven milestones are done. Ideas for later are at the end of [DECISIONS.md](DECISIONS.md).
