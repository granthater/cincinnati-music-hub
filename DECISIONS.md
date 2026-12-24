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

## Milestone 2: Band profiles and directory
- **Pending and removed profiles are visible to their owner and to admins only.** Everyone else gets a 404. A note on the page tells the owner why.
- **Editing an approved profile keeps it approved.** The spec only says new profiles start as pending, and admins can remove a profile at any time.
- **Owners can edit a removed profile but not restore it.** Only an admin can approve it again.
- **Genres are free text, saved in lowercase; looking-for tags are the spec's five.** The filters match whole tags, so "rock" doesn't match "rockabilly".
- **Links and photos must be http or https addresses.** This blocks `javascript:` links. Photos aren't uploaded because the spec stores a photo URL.

## Milestone 3: Venue profiles and open dates
- **Removing a date marks it `closed`.** The spec has that status, and the row has to stay while requests point at it. Closed dates are hidden everywhere.
- **A booked date can't be edited or removed by the venue.** A band is counting on it. Admins can remove the show.
- **A venue can post a given date once.** This stops double clicks from making duplicates. A removed date can be posted again.
- **A pending venue can post dates, but they stay hidden until it's approved.**
- **Dates in the past disappear from the lists.** Nobody can request them.
- **Added a `/venues` list.** The Users section says bands browse venues, and the features list names no page for it.

## Milestone 4: Show requests
- **Several bands can request the same date.** The spec declines the "others on that date" when one is accepted, so a date that's `requested` still takes requests.
- **Declining or withdrawing sets the date back to `open` even if other requests are pending.** That's the spec's wording: open unless another request is accepted. The other requests can still be accepted.
- **A band can have one live request per date.** It can ask again after withdrawing or being declined.
- **Songs or a link are saved at the end of the message.** The data model has one `message` column.
- **Removing a date declines its pending requests,** so no band is left waiting on a date that's gone.
- **A date with pending requests can't be moved to another day,** because bands asked for the original one. Its notes can change.
- **Requests from bands an admin removed are hidden from venues,** and they come back if the band is approved again.
- **Status changes are conditional updates in the database,** so two people clicking at once can't book a date twice.

## Milestone 5: Calendar and admin
- **Weeks start on Monday,** which keeps a Friday-to-Sunday weekend together.
- **Past shows are on the calendar in a folded section.** The spec says all confirmed shows, but upcoming ones matter most.
- **Removing a profile hides it instead of deleting it.** The spec has a `removed` status. Its shows and open dates are hidden too, and come back if an admin approves it again.
- **Removing a show declines the band's request and reopens the date,** so the venue can book someone else.
- **Removing a booked date removes its show too.** The spec lets admins remove any open date.
- **Admins can edit open dates.** The Users section says admins can "approve, edit, or remove anything". Shows can only be removed, since they just copy the accepted request.

## Milestone 6: Email and deployment
- **`EMAIL_BACKEND` holds the whole mail setup as one value,** either `log` or an `smtp://` URL. This keeps to the spec's three variables and uses no outside service or extra package.
- **SMTP always uses TLS,** so the mail password and messages aren't sent in the clear.
- **The email log masks every address, including ones typed into messages.** The working agreement says never to log email contents with real addresses.
- **Emails go out after the page responds, and a failure is logged without undoing anything.** A mail outage shouldn't cancel a booking.
- **Bands are emailed for every way a request ends up accepted or declined,** including auto-declines, a removed date, and a show an admin removed.
- **Emails say "log in" instead of linking.** The app has no setting for its public address, and trusting the one in the request would let someone forge links.
- **The container runs one process as a non-root user.** The app migrates on startup, and one process avoids two migrating at once.

## Milestone 7: Matching and show pages
- **Every new detail is optional, and no genres means any genre.** Dates posted before this change keep working without edits.
- **One amount column covers both kinds of pay:** dollars for a flat fee, the band's percent for a door split.
- **Genres match on whole tags, ignoring hyphens.** "hip-hop" matches "hip hop", but "punk rock" doesn't match "punk". The date form lists genres bands already use, so venues can pick the same words.
- **More shared genres rank first, then the soonest date or the band's name.** Nothing ranks by popularity, so new bands aren't buried.
- **A band that ever asked for a date isn't suggested for it,** even if it was declined or withdrew. It can still ask again from Find a Show.
- **Only bands marked "booking shows" are suggested to venues.** Any band can see its own matching dates, with a reminder to turn that on.
- **The lists are called "Matching dates" and "Matching bands".** Plain names say what the rule does and don't sound like an algorithm's verdict.
- **The About page's personal parts live in `app/about.py` and stay hidden in production until written,** so no placeholder or invented words can go live.
- **Show pages leave out pay and notes.** They're for fans, and the deal is between the band and venue.
- **The share preview uses the band's photo, or is text only without one.** A site-wide fallback image would need a public address setting.
- **Sharing means copying the page's address.** Share buttons would need scripts or outside services.
- **Upgrades add columns without rebuilding the table,** because SQLite can't rebuild one that show requests point at.

## Suggested later
- Password reset and email verification.
- Limiting repeated login attempts.
- A public address setting, so emails can link straight to a request.
- A way for venues and bands to cancel a confirmed show themselves. Only admins can now.
- Splitting long lists into pages.
- Venues inviting bands to a date, instead of only waiting for requests.
- Several bands on one bill, with headliner and opener slots.
- Ticket price on show pages, and genre and "this weekend" filters on the calendar.
- A featured song or video at the top of band pages.
- A weekly email of local shows.
- Letting a venue add a start time after a date is booked.
