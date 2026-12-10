import os

os.environ["DATABASE_PATH"] = "test_arena.db"

import pytest

import app as arena


@pytest.fixture
def client():
    arena.init_db()
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def slots_by_hour(client, court_id, date):
    response = client.get(f"/api/courts/{court_id}/slots?date={date}")
    assert response.status_code == 200
    return {slot["hour"]: slot["available"] for slot in response.get_json()["slots"]}


def test_full_customer_journey(client):
    register = client.post(
        "/api/auth/register",
        json={
            "name": "Journey User",
            "email": "journey@example.com",
            "password": "Password1",
        },
    )
    assert register.status_code == 201

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "journey@example.com"

    slots = slots_by_hour(client, 3, "2026-12-16")
    assert slots[10] is True

    booking_response = client.post(
        "/api/bookings",
        json={
            "court_id": 3,
            "date": "2026-12-16",
            "start_hour": 10,
            "hours": 2,
        },
    )
    assert booking_response.status_code == 201
    booking = booking_response.get_json()
    assert booking["amount"] == 944
    assert booking["status"] == "booked"

    slots = slots_by_hour(client, 3, "2026-12-16")
    assert slots[10] is False
    assert slots[11] is False

    mine = client.get("/api/bookings/mine")
    assert mine.status_code == 200
    assert booking["id"] in [item["id"] for item in mine.get_json()["bookings"]]

    cancel = client.post(f"/api/bookings/{booking['id']}/cancel")
    assert cancel.status_code == 200
    assert cancel.get_json()["status"] == "cancelled"

    slots = slots_by_hour(client, 3, "2026-12-16")
    assert slots[10] is True
    assert slots[11] is True

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200

    mine_after_logout = client.get("/api/bookings/mine")
    assert mine_after_logout.status_code == 401


def test_customer_cannot_cancel_anothers_booking(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post("/api/bookings/3/cancel")
    assert response.status_code == 403
    assert response.get_json() == {"error": "Not your booking"}

    login(client, "farhan@example.com", "Farhan@2026")
    mine = client.get("/api/bookings/mine")
    assert mine.status_code == 200
    farhan_booking_3 = next(
        booking for booking in mine.get_json()["bookings"] if booking["id"] == 3
    )
    assert farhan_booking_3["status"] == "booked"


def test_staff_can_cancel_and_see_admin_day(client):
    login(client, "nandhini@aadukalam.in", "Staff@2026")

    cancel = client.post("/api/bookings/3/cancel")
    assert cancel.status_code == 200
    assert cancel.get_json()["status"] == "cancelled"

    admin = client.get("/api/admin/bookings?date=2026-12-12")
    assert admin.status_code == 200
    booking_3 = next(
        booking for booking in admin.get_json()["bookings"] if booking["id"] == 3
    )
    assert booking_3["status"] == "cancelled"
    assert booking_3["customer_name"] == "Farhan S"
