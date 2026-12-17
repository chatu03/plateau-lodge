# Petauke Plateau Guesthouse

Run the role-aware site with Python 3.12 in a virtual environment. The original top-level HTML is retained as a static snapshot. Static Netlify hosting alone does not run the dashboards.

```sh
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py shell < seed_preview.py
python manage.py runserver
python manage.py test
```

Seed only an empty development database. The command generates three random test credentials in .private/accounts.txt and imports the existing sample inventory. Never publish the project root as a static directory. Keep .private outside any public file server. The local password reset and invitation outbox is .private/mail. For an unseeded installation use createsuperuser with a lowercase email as username, then configure one Lodge record and rooms before enabling reservations.

## Shared service

Django serves HTML forms with session cookies and CSRF tokens. The Phase 5 API specification was unavailable. These routes are a provisional server contract, with no separate JSON API.

- GET /rooms.html accepts start, end, guests, kind, price and q. Dates are Lusaka calendar dates, checkout exclusive.
- POST /auth.html signs in. Adding ?signup registers guests only. /dashboard/ resolves permissions on every request. Only superusers manage inventory, staff and reports. The Reception group grants operations access to this one property.
- POST /reserve/<room ID>/ accepts dates, guests, name, email, notes, displayed rate and a unique UUID key. SQLite immediate transactions serialize inventory checks. Pending and confirmed stays and in-house guests block those nights. Walk-ins are confirmed by staff.
- GET or POST /stay/<reference>/ displays or updates a stay. Guests are scoped to ownership and may request cancellation under the configured policy. Staff can correct contacts, record receipts and change eligible states. Refund entries require admin and cancellation. No funds move.
- /ready/<room ID>/ handles POST cleaning completion. /team/ controls reception access. /manage/ provides room galleries and property settings. /reports/ supports date ranges and aggregate CSV. Occupancy uses current active capacity for the whole range, without a historical inventory ledger.

## Before production

Replace sample photos, prices, room numbers and policies with approved content. Configure transactional email, trusted HTTPS hosts and secure cookies, authentication rate limits, backups, production static/media serving and a production WSGI server. Replace the development SQLite locking strategy with transactional database locking if scaling. Preview changes are independent of the old Formspree and localStorage booking records. No legacy bookings were imported.
