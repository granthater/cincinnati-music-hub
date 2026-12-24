# Cincinnati Music Hub: Specification

## Purpose
A web app where Cincinnati bands, venues, and promoters find each other:
bands promote their music, venues post open dates, and bands request shows.

## Users
- **Band**: a musician or group. Creates a profile, browses venues and open dates, requests shows.
- **Venue**: a bar, club, or space. Posts open dates, reviews and accepts or declines band requests.
- **Admin**: moderates profiles and posts. Can approve, edit, or remove anything.
- **Visitor**: can browse band profiles and the show calendar without an account.

## Core Concepts
- **Profile**: a band or venue page with name, bio, genre tags, city, links, and photo URL.
- **Looking-for tag**: a band can mark itself as "booking shows," "needs drummer," "needs bassist," "recording," or "collab."
- **Open date**: a date a venue has available, with optional genres wanted, pay, set length, start time, age limit, and notes.
- **Match**: an open date and a band that suit each other, with the reason shown.
- **Show request**: a band asks a venue for a specific open date, with a short message and a set of songs or a link.
- **Show**: a confirmed request, appearing on the calendar.

## Data Model
- `users`: id, email, password_hash, role (band | venue | admin), created_at
- `band_profiles`: id, user_id, name, bio, genres (comma-separated), city, links (JSON), photo_url, looking_for (comma-separated), status (pending | approved | removed)
- `venue_profiles`: id, user_id, name, address, capacity, bio, links (JSON), status (pending | approved | removed)
- `open_dates`: id, venue_id, date, genres (comma-separated), pay_type (flat | door | tips, or blank), pay_amount (dollars, or percent of the door), set_minutes, start_time, ages (all ages | 18+ | 21+, or blank), notes, status (open | requested | booked | closed)
- `show_requests`: id, band_id, open_date_id, message, status (pending | accepted | declined | withdrawn), created_at
- `shows`: id, show_request_id, date, venue_id, band_id

## Features

### 1. Accounts and auth
- Sign up as band or venue with email and password.
- Log in and log out. Passwords are hashed (bcrypt or argon2).
- Sessions use secure cookies.
- Admin role is set in the database. There is no public admin signup.

### 2. Band profiles and directory
- A band can create and edit its profile. New profiles start as `pending`.
- Directory page lists approved bands. Filter by genre and by looking-for tag.
- Profile page shows all fields and upcoming confirmed shows.

### 3. Venue accounts and open dates
- A venue can create and edit its profile. New profiles start as `pending`.
- A venue can add, edit, and remove open dates.
- Open dates list on the venue profile and on a public "Find a Show" page.

### 4. Show requests
- A band with an approved profile can request an open date with a message.
- A band can withdraw a pending request.
- Venue sees pending requests for its open dates and can accept or decline.
- Accepting a request marks the open date `booked` and creates a `show`.
- Declining marks the request `declined` and returns the open date to `open` if no other request is accepted.
- Only one request per open date can be accepted. Others on that date are declined automatically.

### 5. Show calendar
- Public page showing all confirmed shows, grouped by week, with venue and band names.
- Each entry links to the band and venue profiles.

### 6. Admin moderation
- Admin sees a queue of `pending` profiles.
- Admin can approve, remove, or edit any profile.
- Admin can remove any open date or show.

### 7. Notifications
- When a request is accepted or declined, the band gets an email.
- When a band submits a request, the venue gets an email.
- Email is sent through a pluggable backend. In development, emails are written to a log file, not sent.

### 8. Deployment
- App runs from a single command with a Dockerfile.
- Configuration comes from environment variables: `SECRET_KEY`, `DATABASE_URL`, `EMAIL_BACKEND`.
- README explains local setup, running tests, and deployment.

### 9. Matching and show pages
- Venues can fill in genres wanted, pay, set length, start time, and age limit for each open date. All are optional.
- A band sees a "Matching dates" list of open dates that share a genre with it, or are open to any genre, on nights it has no show.
- A venue sees a "Matching bands" list for each open date: approved bands marked "booking shows" that share a genre and have no show that night.
- Each suggestion shows its reason. Order never depends on popularity.
- A public About page says who runs the site and how matching works.
- Every confirmed show has a public page that previews well when its link is shared.

## Non-Goals (for this build)
- Payments or ticketing
- Real-time chat
- Mobile apps
- Social login
- Full-text search beyond simple filters

## Tech Stack
- Python 3.12
- FastAPI for routes
- SQLAlchemy with SQLite for development and tests, Postgres-compatible for production
- Jinja2 templates, plain HTML and CSS, no JavaScript framework
- pytest for tests
- Docker for deployment

## Milestones
Build in this order. Each milestone must end with passing tests, a working browser check of its features, and a README update.

1. **Foundation**: project layout, database models, migrations, config, auth (signup, login, logout), seed script with 3 fake venues, 5 fake bands, and 10 open dates.
2. **Band profiles and directory**: create, edit, view, and list band profiles with filters.
3. **Venue profiles and open dates**: create and edit venue profiles, add and remove open dates, public "Find a Show" page.
4. **Show requests**: band requests a date, venue accepts or declines, auto-decline of competing requests, withdraw flow.
5. **Calendar and admin**: public show calendar, admin moderation queue, edit and remove actions.
6. **Email and deployment**: pluggable email backend, notification triggers, Dockerfile, production config.
7. **Matching and show pages**: structured open dates, matching dates for bands and matching bands for venues, a shareable page for each show.

## Definition of Done (every milestone)
- All tests for the milestone pass, and no earlier tests break.
- Every feature in the milestone works when run in a browser.
- README has a section for the milestone.
- DECISIONS.md records any choice the spec didn't settle.
- Work is committed with a message naming the milestone.
