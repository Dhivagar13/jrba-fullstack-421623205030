import os

os.environ["DATABASE_PATH"] = "test_arena.db"

import pytest

import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def slots_by_hour(response):
    return {slot["hour"]: slot["available"] for slot in response.get_json()["slots"]}


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


# Courts


def test_list_courts(client):
    response = client.get("/api/courts")
    assert response.status_code == 200
    body = response.get_json()
    assert body["count"] == 5
    assert [court["id"] for court in body["courts"]] == [1, 2, 3, 4, 5]


def test_list_courts_filter_by_sport_badminton(client):
    response = client.get("/api/courts?sport=badminton")
    assert response.status_code == 200
    body = response.get_json()
    assert body["count"] == 2
    assert [court["id"] for court in body["courts"]] == [3, 4]
    assert all(court["sport"] == "Badminton" for court in body["courts"])


def test_list_courts_filter_by_sport_case_variant(client):
    for sport in ("Badminton", "BADMINTON"):
        response = client.get(f"/api/courts?sport={sport}")
        assert response.status_code == 200
        assert response.get_json()["count"] == 2


def test_get_court_inactive_or_unknown_returns_404(client):
    response = client.get("/api/courts/6")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Court not found"}


def test_get_court_by_id(client):
    response = client.get("/api/courts/1")
    assert response.status_code == 200
    body = response.get_json()
    assert body["id"] == 1
    assert body["name"] == "Turf A (5-a-side)"
    assert body["sport"] == "Football"
    assert body["price_per_hour"] == 1200


# Slots


def test_slots_court1_unavailable_hours(client):
    response = client.get("/api/courts/1/slots?date=2026-12-12")
    assert response.status_code == 200
    body = response.get_json()
    assert body["court_id"] == 1
    assert body["date"] == "2026-12-12"
    assert len(body["slots"]) == 16
    slots = slots_by_hour(response)
    unavailable = {hour for hour, available in slots.items() if not available}
    assert unavailable == {18, 19, 20}


def test_slots_cancelled_booking_frees_hours(client):
    response = client.get("/api/courts/2/slots?date=2026-12-13")
    assert response.status_code == 200
    slots = slots_by_hour(response)
    assert len(slots) == 16
    assert all(slots.values())


def test_slots_bad_date(client):
    response = client.get("/api/courts/1/slots?date=2026-02-30")
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == "Validation failed"
    assert "date" in body["details"]


def test_slots_missing_date(client):
    response = client.get("/api/courts/1/slots")
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == "Validation failed"
    assert "date" in body["details"]


def test_slots_unknown_court(client):
    response = client.get("/api/courts/99/slots?date=2026-12-12")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Court not found"}


# Quote endpoint


def test_quote_endpoint_slot_close_error(client):
    response = client.get(
        "/api/quote?court_id=3&date=2026-12-14&start_hour=20&hours=3"
    )
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == "Validation failed"
    assert body["details"] == {"slot": "Arena closes at 22:00"}


def test_quote_endpoint_unknown_court(client):
    response = client.get(
        "/api/quote?court_id=99&date=2026-12-14&start_hour=7&hours=1"
    )
    assert response.status_code == 404
    assert response.get_json() == {"error": "Court not found"}


def test_quote_endpoint_valid_weekday_morning(client):
    response = client.get(
        "/api/quote?court_id=3&date=2026-12-14&start_hour=7&hours=1"
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["court_id"] == 3
    assert body["date"] == "2026-12-14"
    assert body["start_hour"] == 7
    assert body["hours"] == 1
    assert body["lines"] == [{"hour": 7, "rate": 400}]
    assert body["subtotal"] == 400
    assert body["gst"] == 72
    assert body["total"] == 472


# Auth


def test_me_requires_login(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required"}


def test_register_invalid_payload(client):
    response = client.post(
        "/api/auth/register",
        json={"name": "K", "email": "bad", "password": "short"},
    )
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == "Validation failed"
    assert set(body["details"]) == {"name", "email", "password"}


def test_register_new_user_role_ignored_and_email_lowercased(client):
    response = client.post(
        "/api/auth/register",
        json={
            "name": "New User",
            "email": "NewUser@Example.COM",
            "password": "Password1",
            "role": "staff",
        },
    )
    assert response.status_code == 201
    user = response.get_json()["user"]
    assert user["role"] == "customer"
    assert user["email"] == "newuser@example.com"
    assert user["name"] == "New User"


def test_register_duplicate_email_conflict(client):
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Arun Clone",
            "email": "arun@example.com",
            "password": "Password1",
        },
    )
    assert response.status_code == 409
    assert response.get_json() == {"error": "Email already registered"}


def test_login_failures_use_same_message(client):
    wrong_password = login(client, "arun@example.com", "WrongPass1")
    assert wrong_password.status_code == 401

    unknown_email = login(client, "nobody@example.com", "Password1")
    assert unknown_email.status_code == 401

    assert wrong_password.get_json() == {"error": "Invalid email or password"}
    assert unknown_email.get_json() == wrong_password.get_json()


def test_login_logout_then_me_unauthorized(client):
    response = login(client, "arun@example.com", "Arun@2026")
    assert response.status_code == 200
    assert response.get_json()["user"]["email"] == "arun@example.com"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "arun@example.com"

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200

    after_logout = client.get("/api/auth/me")
    assert after_logout.status_code == 401


# Bookings


def test_create_booking_requires_login(client):
    response = client.post(
        "/api/bookings",
        json={
            "court_id": 1,
            "date": "2026-12-12",
            "start_hour": 16,
            "hours": 2,
        },
    )
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required"}


def test_my_bookings_for_arun(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.get("/api/bookings/mine")
    assert response.status_code == 200
    body = response.get_json()
    assert body["count"] == 3
    assert [booking["id"] for booking in body["bookings"]] == [1, 4, 8]


def test_create_booking_ignores_client_amount(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post(
        "/api/bookings",
        json={
            "court_id": 1,
            "date": "2026-12-12",
            "start_hour": 16,
            "hours": 2,
            "amount": 1,
        },
    )
    assert response.status_code == 201
    body = response.get_json()
    assert body["id"] == 9
    assert body["amount"] == 3068
    assert body["court_id"] == 1
    assert body["play_date"] == "2026-12-12"
    assert body["start_hour"] == 16
    assert body["hours"] == 2
    assert body["status"] == "booked"


def test_create_booking_overlapping_slot_conflict(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post(
        "/api/bookings",
        json={
            "court_id": 1,
            "date": "2026-12-12",
            "start_hour": 19,
            "hours": 1,
        },
    )
    assert response.status_code == 409
    assert response.get_json() == {"error": "Slot already booked"}


def test_create_booking_invalid_types(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post(
        "/api/bookings",
        json={
            "court_id": "1",
            "date": "12-12-2026",
            "start_hour": 5,
            "hours": 4,
        },
    )
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == "Validation failed"
    assert set(body["details"]) == {"court_id", "date", "start_hour", "hours"}


# Cancel booking


def test_cancel_another_users_booking_forbidden(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post("/api/bookings/3/cancel")
    assert response.status_code == 403
    assert response.get_json() == {"error": "Not your booking"}


def test_cancel_already_cancelled_booking_conflict(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post("/api/bookings/8/cancel")
    assert response.status_code == 409
    assert response.get_json() == {"error": "Booking already cancelled"}


def test_cancel_missing_booking_not_found(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post("/api/bookings/999/cancel")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Booking not found"}


# Admin


def test_admin_bookings_forbidden_for_customer(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.get("/api/admin/bookings?date=2026-12-12")
    assert response.status_code == 403


def test_admin_bookings_for_staff_includes_customer_name(client):
    login(client, "nandhini@aadukalam.in", "Staff@2026")
    response = client.get("/api/admin/bookings?date=2026-12-12")
    assert response.status_code == 200
    body = response.get_json()
    assert body["count"] == len(body["bookings"])
    assert body["count"] == 4
    assert all("customer_name" in booking for booking in body["bookings"])
    assert all(booking["customer_name"] for booking in body["bookings"])


def test_admin_bookings_staff_bad_date(client):
    login(client, "nandhini@aadukalam.in", "Staff@2026")
    response = client.get("/api/admin/bookings?date=2026-02-30")
    assert response.status_code == 400
    body = response.get_json()
    assert body["error"] == "Validation failed"
    assert "date" in body["details"]


def test_peak_hours_start_at_1800():
    assert pricing.is_peak(17) is False
    assert pricing.is_peak(18) is True
    # Turf A weekday 18:00 1h: 1200 * 1.25 = 1500, GST 270, total 1770
    assert pricing.quote(1200, "2026-12-14", 18, 1)["total"] == 1770
    assert pricing.quote(1200, "2026-12-14", 18, 1)["lines"] == [{"hour": 18, "rate": 1500}]


def test_nine_pm_slot_for_one_hour_is_allowed():
    assert pricing.check_slot(21, 1) is None
    assert pricing.check_slot(20, 2) is None
    assert pricing.check_slot(20, 3) == "Arena closes at 22:00"
    # Badminton Court 2 weekday 21:00 1h: 400 peak -> 500, GST 90, total 590
    assert pricing.quote(400, "2026-12-15", 21, 1)["total"] == 590


def test_gst_rounds_to_nearest_rupee_half_up():
    # Cricket Net weekday 19:00 1h: 300 peak -> 375, GST 18% = 67.5 -> 68, total 443
    result = pricing.quote(300, "2026-12-14", 19, 1)
    assert result["lines"] == [{"hour": 19, "rate": 375}]
    assert result["subtotal"] == 375
    assert result["gst"] == 68
    assert result["total"] == 443
