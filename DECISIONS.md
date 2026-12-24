# Decisions

Choices the spec didn't settle, each with its reason.

## Milestone 1: Foundation
- **The app migrates its database on startup.** The agreed commands have no migration step, and deployment has to be a single command.
- **Added an `APP_ENV` variable.** Secure-only cookies break plain-HTTP local development in some browsers, so something has to say which mode the app is in. In production it also refuses to start without the three spec variables.
- **Sessions are signed cookies holding only the user id.** The data model has no sessions table. Cookies are HttpOnly and SameSite=Lax, and last 14 days.
- **Cross-site form posts are refused** using SameSite cookies plus the browser's `Sec-Fetch-Site` header, which avoids a token in every form.
- **Passwords are 8 characters to 72 bytes.** bcrypt can't use more than 72 bytes, so longer ones are rejected rather than silently cut.
- **Signing up logs you in.** The spec doesn't ask for email verification.
- **The seed also adds an admin account.** Moderation can't be tried locally without one. The seed refuses to run in production.
- **Each account has at most one profile.** The data model links a profile to one user, and "its profile" is singular.
- **Links are stored as a JSON list of URLs.** It's the simplest shape that fits "links (JSON)".
- **"Today" means today in Cincinnati,** whatever timezone the server uses.

## Suggested later
- Password reset and email verification.
- Limiting repeated login attempts.
