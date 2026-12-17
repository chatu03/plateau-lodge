# Petauke Plateau Guesthouse

Django serves the guest, reception and admin pages from one SQLite database. All roles share the same reservation and reporting code. The original root HTML is a static archive. Netlify static hosting cannot serve this backend. Do not publish the workspace or private directory.

## Setup

Use Python 3.12 with a virtual environment. From the repository root run

```sh
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py test
python manage.py runserver
```

For a disposable demo only, run `python manage.py shell < seed_preview.py` after migration on an empty development database. The seed imports sample rooms and writes random guest, reception and admin credentials to .private/accounts.txt. Never seed production. Use separate storage per environment.

For a new non-demo database, use `python manage.py createsuperuser` interactively, giving the same lowercase email as both username and email. Use a unique strong password. Sign in at /auth.html, add one Lodge under /manage/desk/lodge/ and configure rooms, verified photos, rates, contact details and cancellation terms. Invite each receptionist separately under /team/. Only administrators can issue reset invitations or disable staff. Public signup always creates guests. Registration, login and reset use Django password hashing, session cookies, password validation and single-use reset links. Disable or rotate test accounts before sharing any environment.

## HTTP contract

Same-origin clients use Django session authentication. GET /auth.html before login. POST username and password to that URL using form encoding and the CSRF token from the form. For all mutations send URL-encoded fields and the latest csrftoken cookie value as X-CSRFToken. Login rotates the token. POST /accounts/logout/ to end a session. Responses on /api/ are JSON. Money is in ZMW, dates are YYYY-MM-DD in Africa/Lusaka, timestamps include an offset. Use decimal arithmetic for money.

- GET /api/rooms/ returns active rooms. For availability add start, end, guests and optionally kind, price (maximum nightly rate) and q. Checkout is exclusive.
- GET /api/bookings/ lists the signed-in guest's reservations or all reservations for staff. POST room (ID), key (fresh UUID per intent), rate (quoted decimal with two places), start, end, guests, name, email and optional notes. A new booking returns 201. Repeating the same key and request returns the existing stay. On timeout, retry with the original key. Guest bookings start Pending, staff walk-ins start Confirmed.
- GET /api/bookings/<ref>/ returns the reservation and permitted history. POST action=Request cancellation for the owner of an eligible stay. Reception and admin actions include Confirmed or Declined with reason for Pending, Cancelled with reason when policy allows, Reschedule with reason, start, end and guests for pending or confirmed stays, Update contact with name, email and notes, Check in for ready confirmed arrivals, and Check out for In house stays. Checkout marks the stay Completed and room awaiting cleaning. POST /api/ready/<room ID>/ after cleaning.
- Payment takes amount, date, method and unique reference. Refund additionally requires admin, a cancelled stay and reason. These are accounting records only. Never enter card details. Confirmed, occupied and completed stays accept receipts up to their outstanding balance. Cancellation preserves agreed_total and removes charges due.
- Admin POST /api/admin/rooms/ creates a room. POST /api/admin/rooms/<ID>/ replaces its configuration. Send number, name, kind, capacity, rate, description and amenities, plus active=on for sellable rooms. Missing active deactivates. Manage image uploads, lodge settings and team invitations with the protected Django forms under /manage/ and /team/.
- Admin GET /api/reports/ accepts inclusive start and end. The /reports/ page includes audit search and aggregate CSV. Occupancy uses stay nights divided by current active rooms × days, without historical capacity snapshots. Net receipts use transaction dates. Expected and outstanding amounts use scheduled arrivals.
- GET /api/revision/ returns a change marker. Visible pages poll every 15 seconds and on focus. Open forms retain edits and show a stale-data warning. Failed checks retry. This is polling, without WebSockets.
- Errors use error.message and error.fields. Expect 400 for validation, 401 for missing authentication, 403 for role or CSRF violations, 404 for absent or inaccessible records, 409 for conflicts and 429 for throttling. Recheck inventory after conflicts. Web pages display form errors separately.

## Consistency and operations

SQLite BEGIN IMMEDIATE serializes writers, including walk-ins and date changes. Within the transaction, active stays block a room when existing.start < requested.end and existing.end > requested.start. SQLite insert and update triggers also reject overlaps. Reinstall the guards from migration 0003 after any future SQLite table rebuild. A reschedule recalculates the total at the agreed rate. Existing holds without deadlines get one full hold period at migration. Pending holds expire on requests, including polls. Schedule `python manage.py expire_holds` every minute to record expirations during idle periods. Expired holds cannot be confirmed.

Environment variables

- LODGE_HOST sets the exact HTTPS hostname without a scheme. This enables secure cookies and the trusted CSRF origin. Local HTTP development should leave it unset.
- LODGE_SECRET_KEY supplies the Django secret from a secret manager. Local fallback is .private/key. Preserve it across restarts and never commit it.
- HOLD_MINUTES defaults to 30 for new guest holds. LOGIN_LIMIT defaults to 15 authentication POSTs per IP per minute. Other writes are limited to 120 per user per minute. Cache counters are process-local. Configure shared edge throttling and trusted client IP forwarding before scaling.
- The preview stores mail in .private/mail. Configure an authenticated transactional mail backend and verified sender in Django settings before using real invitations or password resets.

Run one application instance on a persistent local disk. Keep .private/ on a protected volume for the database, uploads and local secrets. Use a production WSGI server with desk.wsgi:application behind an HTTPS proxy that preserves the approved Host, redirects HTTP and supplies trusted HTTPS configuration. Serve only public asset paths and sanitized images. Replace development static serving and run `python manage.py check --deploy` before release. For multiple hosts move to a shared transactional database with equivalent locking and overlap constraints first. Do not point these SQLite-specific migrations at PostgreSQL unchanged.

## Migration and rollback

Stop writes. Take a consistent SQLite backup using the SQLite backup API, and back up photos and secrets separately. Rehearse on a copy. Apply `python manage.py migrate --noinput`, run checks and verify all roles before resuming traffic. On failure stop writes and restore the matching database, files and previous code together. Retain the failed database to reconcile later writes. On a disposable copy only, `python manage.py migrate desk 0001` reverses the schema but loses new fields and may fail if system events with null actors exist. Use a backup for real rollback. Neither Formspree nor browser-local legacy requests are imported automatically.
