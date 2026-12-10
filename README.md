# Aadukalam Sports Arena (JRBA)

A Flask and SQLite booking backend for the JRBA sports arena project, serving court listings, availability slots, user accounts, bookings, and staff booking views.

> Live demo: TODO - add the Render deployment URL here after deploying.

## Run locally

Requirements: Python 3.12 (or a compatible Python 3 version).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

The server listens on <http://127.0.0.1:5000/>. On first run, if the configured database file does not exist, `app.py` creates it from `schema.sql` and `seed.sql` and sets the seed users' passwords.

Seed accounts (development only):

| Email | Password | Role |
| --- | --- | --- |
| nandhini@aadukalam.in | Staff@2026 | staff |
| arun@example.com | Arun@2026 | customer |
| divya@example.com | Divya@2026 | customer |
| farhan@example.com | Farhan@2026 | customer |

## Environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `APP_ENV` | `development` | Runtime environment. Set to `production` on Render. |
| `SECRET_KEY` | `dev-only-secret` | Flask session secret. Must be set to a real secret in production; the app raises an error if it is missing or still the development default when `APP_ENV=production`. |
| `DATABASE_PATH` | `arena.db` | Path to the SQLite database file. |

Copy `.env.example` to `.env` for local reference (the app itself reads real environment variables). Never commit a real `.env` or secret.

## API endpoints

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/` | No | Serves the static front page (`static/index.html`). |
| GET | `/api/health` | No | Health check; returns `{"status": "ok", "env": ...}`. |
| GET | `/api/courts` | No | List active courts. Optional `?sport=` filter (exact, case-insensitive). |
| GET | `/api/courts/<id>` | No | Get one active court by id. Inactive or unknown ids return 404 `Court not found`. |
| GET | `/api/courts/<id>/slots?date=YYYY-MM-DD` | No | Sixteen hourly slots (06:00-21:00 start hours) with availability for a date. |
| GET | `/api/quote?court_id=<id>&date=YYYY-MM-DD&start_hour=<6-21>&hours=<1-3>` | No | Public price quote: per-hour `lines`, `subtotal`, `gst` and `total` computed by `pricing.quote`. |
| POST | `/api/auth/register` | No | Register a customer with JSON `{name, email, password}`. Always creates a `customer`. Returns 201 and logs the user in. |
| POST | `/api/auth/login` | No | Log in with JSON `{email, password}`. Unknown email and wrong password both return the same 401 error. |
| POST | `/api/auth/logout` | No | Clear the session. |
| GET | `/api/auth/me` | Customer/staff | Return the currently logged-in user, or 401 if logged out. |
| POST | `/api/bookings` | Customer/staff | Create a booking with JSON `{court_id, date, start_hour, hours}`. Any client-supplied amount is ignored; the server computes the amount with `pricing.quote`. |
| GET | `/api/bookings/mine` | Customer/staff | List the logged-in user's bookings (all statuses), sorted by date and start hour. |
| POST | `/api/bookings/<id>/cancel` | Owner or staff | Cancel a booking. Non-owners who are not staff get 403; already-cancelled bookings get 409. |
| GET | `/api/admin/bookings?date=YYYY-MM-DD` | Staff only | List all bookings for a date, including customer names, sorted by court and start hour. |

All responses are JSON. Validation failures return `{"error": "Validation failed", "details": {...}}` with a message per offending field.

## Tests

```bash
pip install -r requirements.txt
pytest -v
node --test tests/quote.test.js
```
