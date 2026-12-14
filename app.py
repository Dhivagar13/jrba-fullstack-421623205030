import os
import re
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

import pricing
from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
# Serverless hosts (e.g. Vercel) have a read-only app directory; only /tmp is writable there.
DATABASE_PATH = os.environ.get("DATABASE_PATH") or (
    "/tmp/arena.db" if os.environ.get("VERCEL") else "arena.db"
)
APP_ENV = os.environ.get("APP_ENV", "development")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret")

SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INT_RE = re.compile(r"^-?\d+$")

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

if APP_ENV == "production":
    app.config["SESSION_COOKIE_SECURE"] = True
    if not SECRET_KEY or SECRET_KEY == "dev-only-secret":
        raise RuntimeError("SECRET_KEY must be set in production")


def get_db():
    if DATABASE_PATH != ":memory:":
        parent = Path(DATABASE_PATH).parent
        if str(parent) not in ("", "."):
            parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


# AI-assisted (OpenCode), checked by me against Task 1 check-yourself cases
def init_db():
    schema_sql = (BASE_DIR / "schema.sql").read_text(encoding="utf-8")
    seed_sql = (BASE_DIR / "seed.sql").read_text(encoding="utf-8")
    db = get_db()
    try:
        db.executescript(schema_sql)
        db.executescript(seed_sql)
        for email, password in SEED_PASSWORDS.items():
            db.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (generate_password_hash(password), email),
            )
        db.commit()
    finally:
        db.close()


if not os.path.exists(DATABASE_PATH):
    init_db()


# AI-assisted (OpenCode), checked by me with bad-date and bad-type requests
def parse_date(value):
    if not isinstance(value, str) or not DATE_RE.match(value):
        return None
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None
    if parsed.isoformat() != value:
        return None
    return parsed


def json_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def query_int(value):
    if value is None or not INT_RE.match(value):
        return None
    return int(value)


def get_json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    return data


def public_user(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "role": row["role"],
    }


def get_current_user():
    user_id = session.get("user_id")
    if user_id is None:
        return None
    db = get_db()
    try:
        row = db.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        db.close()
    if row is None:
        return None
    return public_user(row)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_current_user() is None:
            return jsonify({"error": "Login required"}), 401
        return view(*args, **kwargs)

    return wrapped


def staff_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if user is None:
            return jsonify({"error": "Login required"}), 401
        if user["role"] != "staff":
            return jsonify({"error": "Staff only"}), 403
        return view(*args, **kwargs)

    return wrapped


def court_to_dict(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "sport": row["sport"],
        "price_per_hour": row["price_per_hour"],
    }


def booking_to_dict(row):
    booking = {
        "id": row["id"],
        "user_id": row["user_id"],
        "court_id": row["court_id"],
        "court_name": row["court_name"],
        "play_date": row["play_date"],
        "start_hour": row["start_hour"],
        "hours": row["hours"],
        "amount": row["amount"],
        "status": row["status"],
    }
    if "customer_name" in row.keys():
        booking["customer_name"] = row["customer_name"]
    return booking


BOOKING_SELECT = """
    SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
           b.play_date, b.start_hour, b.hours, b.amount, b.status
    FROM bookings AS b
    JOIN courts AS c ON c.id = b.court_id
"""

BOOKING_SELECT_WITH_CUSTOMER = """
    SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
           b.play_date, b.start_hour, b.hours, b.amount, b.status,
           u.name AS customer_name
    FROM bookings AS b
    JOIN courts AS c ON c.id = b.court_id
    JOIN users AS u ON u.id = b.user_id
"""


@app.errorhandler(404)
def handle_not_found(error):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(405)
def handle_method_not_allowed(error):
    return jsonify({"error": "Method not allowed"}), 405


@app.errorhandler(500)
def handle_internal_server_error(error):
    return jsonify({"error": "Internal server error"}), 500


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "env": APP_ENV})


@app.route("/api/courts")
def list_courts():
    sport = request.args.get("sport")
    db = get_db()
    try:
        if sport is not None:
            rows = db.execute(
                """
                SELECT id, name, sport, price_per_hour
                FROM courts
                WHERE is_active = 1 AND LOWER(sport) = LOWER(?)
                ORDER BY id ASC
                """,
                (sport,),
            ).fetchall()
        else:
            rows = db.execute(
                """
                SELECT id, name, sport, price_per_hour
                FROM courts
                WHERE is_active = 1
                ORDER BY id ASC
                """
            ).fetchall()
    finally:
        db.close()
    courts = [court_to_dict(row) for row in rows]
    return jsonify({"count": len(courts), "courts": courts})


@app.route("/api/courts/<int:court_id>")
def get_court(court_id):
    db = get_db()
    try:
        row = db.execute(
            """
            SELECT id, name, sport, price_per_hour
            FROM courts
            WHERE id = ? AND is_active = 1
            """,
            (court_id,),
        ).fetchone()
    finally:
        db.close()
    if row is None:
        return jsonify({"error": "Court not found"}), 404
    return jsonify(court_to_dict(row))


@app.route("/api/courts/<int:court_id>/slots")
def get_court_slots(court_id):
    db = get_db()
    try:
        court = db.execute(
            "SELECT id FROM courts WHERE id = ? AND is_active = 1",
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        date_value = request.args.get("date")
        parsed_date = parse_date(date_value)
        if parsed_date is None:
            return (
                jsonify(
                    {
                        "error": "Validation failed",
                        "details": {
                            "date": "date must be a valid YYYY-MM-DD date"
                        },
                    }
                ),
                400,
            )

        rows = db.execute(
            """
            SELECT start_hour, hours
            FROM bookings
            WHERE court_id = ? AND play_date = ? AND status = 'booked'
            """,
            (court_id, parsed_date.isoformat()),
        ).fetchall()
    finally:
        db.close()

    unavailable = set()
    for row in rows:
        for hour in range(row["start_hour"], row["start_hour"] + row["hours"]):
            unavailable.add(hour)

    slots = [
        {"hour": hour, "available": hour not in unavailable}
        for hour in range(6, 22)
    ]
    return jsonify(
        {
            "court_id": court_id,
            "date": parsed_date.isoformat(),
            "slots": slots,
        }
    )


# AI-assisted (OpenCode), checked by me against the Task 4 quote contract cases
@app.route("/api/quote")
def get_quote():
    details = {}

    court_id = query_int(request.args.get("court_id"))
    if court_id is None:
        details["court_id"] = "court_id must be an integer"

    date_value = request.args.get("date")
    parsed_date = parse_date(date_value)
    if parsed_date is None:
        details["date"] = "date must be a valid YYYY-MM-DD date"

    start_hour = query_int(request.args.get("start_hour"))
    if start_hour is None or not (6 <= start_hour <= 21):
        details["start_hour"] = "start_hour must be an integer between 6 and 21"

    hours = query_int(request.args.get("hours"))
    if hours is None or not (1 <= hours <= 3):
        details["hours"] = "hours must be an integer between 1 and 3"

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    play_date = parsed_date.isoformat()

    db = get_db()
    try:
        court = db.execute(
            """
            SELECT id, price_per_hour
            FROM courts
            WHERE id = ? AND is_active = 1
            """,
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        slot_message = pricing.check_slot(start_hour, hours)
        if slot_message:
            return (
                jsonify(
                    {
                        "error": "Validation failed",
                        "details": {"slot": slot_message},
                    }
                ),
                400,
            )

        quote = pricing.quote(
            court["price_per_hour"], play_date, start_hour, hours
        )
    finally:
        db.close()

    return jsonify(
        {
            "court_id": court_id,
            "date": play_date,
            "start_hour": start_hour,
            "hours": hours,
            "lines": quote["lines"],
            "subtotal": quote["subtotal"],
            "gst": quote["gst"],
            "total": quote["total"],
        }
    )


@app.route("/api/auth/register", methods=["POST"])
def register():
    data = get_json_object()
    if data is None:
        return jsonify({"error": "Request body must be JSON"}), 400

    details = {}

    name_value = data.get("name")
    name = name_value.strip() if isinstance(name_value, str) else ""
    if not isinstance(name_value, str) or not (2 <= len(name) <= 60):
        details["name"] = "Name must be between 2 and 60 characters"

    email_value = data.get("email")
    email = email_value.strip().lower() if isinstance(email_value, str) else ""
    if not isinstance(email_value, str) or not EMAIL_RE.match(email):
        details["email"] = "Email must be a valid email address"

    password = data.get("password")
    if (
        not isinstance(password, str)
        or len(password) < 8
        or not any(character.isalpha() for character in password)
        or not any(character.isdigit() for character in password)
    ):
        details["password"] = (
            "Password must be at least 8 characters and include a letter and a digit"
        )

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    password_hash = generate_password_hash(password)
    db = get_db()
    try:
        existing = db.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if existing is not None:
            return jsonify({"error": "Email already registered"}), 409
        try:
            cursor = db.execute(
                """
                INSERT INTO users (name, email, password_hash, role)
                VALUES (?, ?, ?, 'customer')
                """,
                (name, email, password_hash),
            )
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            return jsonify({"error": "Email already registered"}), 409
        user_id = cursor.lastrowid
    finally:
        db.close()

    session.clear()
    session["user_id"] = user_id
    user = {"id": user_id, "name": name, "email": email, "role": "customer"}
    return jsonify({"user": user}), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = get_json_object()
    if data is None:
        return jsonify({"error": "Request body must be JSON"}), 400

    email_value = data.get("email")
    password = data.get("password")
    if not isinstance(email_value, str) or not isinstance(password, str):
        return jsonify({"error": "Invalid email or password"}), 401

    email = email_value.strip().lower()
    db = get_db()
    try:
        row = db.execute(
            """
            SELECT id, name, email, role, password_hash
            FROM users
            WHERE email = ?
            """,
            (email,),
        ).fetchone()
    finally:
        db.close()

    if row is None:
        return jsonify({"error": "Invalid email or password"}), 401

    try:
        password_valid = check_password_hash(row["password_hash"], password)
    except (TypeError, ValueError):
        password_valid = False

    if not password_valid:
        return jsonify({"error": "Invalid email or password"}), 401

    session.clear()
    session["user_id"] = row["id"]
    return jsonify({"user": public_user(row)}), 200


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "logged out"}), 200


@app.route("/api/auth/me")
@login_required
def me():
    return jsonify({"user": get_current_user()})


@app.route("/api/bookings", methods=["POST"])
@login_required
def create_booking():
    data = get_json_object()
    if data is None:
        return jsonify({"error": "Request body must be JSON"}), 400

    details = {}

    court_id = json_int(data.get("court_id"))
    if court_id is None:
        details["court_id"] = "court_id must be an integer"

    date_value = data.get("date")
    if date_value is None:
        date_value = data.get("play_date")
    parsed_date = parse_date(date_value)
    if parsed_date is None:
        details["date"] = "date must be a valid YYYY-MM-DD date"

    start_hour = json_int(data.get("start_hour"))
    if start_hour is None or not (6 <= start_hour <= 21):
        details["start_hour"] = "start_hour must be an integer between 6 and 21"

    hours = json_int(data.get("hours"))
    if hours is None or not (1 <= hours <= 3):
        details["hours"] = "hours must be an integer between 1 and 3"

    if details:
        return jsonify({"error": "Validation failed", "details": details}), 400

    play_date = parsed_date.isoformat()
    new_end = start_hour + hours

    db = get_db()
    try:
        court = db.execute(
            """
            SELECT id, price_per_hour
            FROM courts
            WHERE id = ? AND is_active = 1
            """,
            (court_id,),
        ).fetchone()
        if court is None:
            return jsonify({"error": "Court not found"}), 404

        slot_message = pricing.check_slot(start_hour, hours)
        if slot_message:
            return (
                jsonify(
                    {
                        "error": "Validation failed",
                        "details": {"slot": slot_message},
                    }
                ),
                400,
            )

        overlap = db.execute(
            """
            SELECT id
            FROM bookings
            WHERE court_id = ?
              AND play_date = ?
              AND status = 'booked'
              AND start_hour < ?
              AND ? < start_hour + hours
            """,
            (court_id, play_date, new_end, start_hour),
        ).fetchone()
        if overlap is not None:
            return jsonify({"error": "Slot already booked"}), 409

        amount = pricing.quote(
            court["price_per_hour"], play_date, start_hour, hours
        )["total"]

        cursor = db.execute(
            """
            INSERT INTO bookings
                (user_id, court_id, play_date, start_hour, hours, amount, status)
            VALUES (?, ?, ?, ?, ?, ?, 'booked')
            """,
            (
                session["user_id"],
                court_id,
                play_date,
                start_hour,
                hours,
                amount,
            ),
        )
        booking_id = cursor.lastrowid
        db.commit()

        row = db.execute(
            BOOKING_SELECT + " WHERE b.id = ?",
            (booking_id,),
        ).fetchone()
    finally:
        db.close()

    return jsonify(booking_to_dict(row)), 201


@app.route("/api/bookings/mine")
@login_required
def my_bookings():
    db = get_db()
    try:
        rows = db.execute(
            BOOKING_SELECT
            + """
            WHERE b.user_id = ?
            ORDER BY b.play_date ASC, b.start_hour ASC, b.id ASC
            """,
            (session["user_id"],),
        ).fetchall()
    finally:
        db.close()

    bookings = [booking_to_dict(row) for row in rows]
    return jsonify({"count": len(bookings), "bookings": bookings})


@app.route("/api/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    db = get_db()
    try:
        row = db.execute(
            BOOKING_SELECT + " WHERE b.id = ?",
            (booking_id,),
        ).fetchone()
        if row is None:
            return jsonify({"error": "Booking not found"}), 404

        current_user = get_current_user()
        if (
            row["user_id"] != session["user_id"]
            and current_user["role"] != "staff"
        ):
            return jsonify({"error": "Not your booking"}), 403

        if row["status"] == "cancelled":
            return jsonify({"error": "Booking already cancelled"}), 409

        db.execute(
            "UPDATE bookings SET status = 'cancelled' WHERE id = ?",
            (booking_id,),
        )
        db.commit()

        updated_row = db.execute(
            BOOKING_SELECT + " WHERE b.id = ?",
            (booking_id,),
        ).fetchone()
    finally:
        db.close()

    return jsonify(booking_to_dict(updated_row)), 200


@app.route("/api/admin/bookings")
@staff_required
def admin_bookings():
    date_value = request.args.get("date")
    parsed_date = parse_date(date_value)
    if parsed_date is None:
        return (
            jsonify(
                {
                    "error": "Validation failed",
                    "details": {
                        "date": "date must be a valid YYYY-MM-DD date"
                    },
                }
            ),
            400,
        )

    db = get_db()
    try:
        rows = db.execute(
            BOOKING_SELECT_WITH_CUSTOMER
            + """
            WHERE b.play_date = ?
            ORDER BY b.court_id ASC, b.start_hour ASC, b.id ASC
            """,
            (parsed_date.isoformat(),),
        ).fetchall()
    finally:
        db.close()

    bookings = [booking_to_dict(row) for row in rows]
    return jsonify({"count": len(bookings), "bookings": bookings})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
