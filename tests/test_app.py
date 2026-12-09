from datetime import datetime, timedelta
import pytest
from app import create_app
from config import TestConfig
from models import Reservation, Slot, User, Visit, Zone, db


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()

        # Seed minimal test fixtures
        user1 = User(name="Aarav", email="aarav@test.com", role="user")
        user1.set_password("User@123")
        user2 = User(name="Priya", email="priya@test.com", role="user")
        user2.set_password("User@123")
        attendant = User(name="Attendant", email="attendant@test.com", role="attendant")
        attendant.set_password("Attendant@123")

        zone = Zone(label="Zone A - Test")
        db.session.add_all([user1, user2, attendant, zone])
        db.session.flush()

        slot_active = Slot(zone_id=zone.id, label="A-01", type="Regular", active=True)
        slot_inactive = Slot(zone_id=zone.id, label="A-02", type="Regular", active=False)
        db.session.add_all([slot_active, slot_inactive])
        db.session.commit()

        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, email, password):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M")


def test_1_successful_reservation(app, client):
    """TEST 1: A user reserves an available slot for a valid future interval."""
    login(client, "aarav@test.com", "User@123")
    with app.app_context():
        slot = Slot.query.filter_by(label="A-01").first()
        slot_id = slot.id

    start = datetime.now() + timedelta(hours=2)
    end = start + timedelta(hours=2)

    res = client.post(
        "/reserve",
        data={
            "slot_id": slot_id,
            "start_at": fmt_dt(start),
            "end_at": fmt_dt(end),
            "vehicle_number": "DL-01-AB-1234",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"confirmed" in res.data

    with app.app_context():
        saved = Reservation.query.filter_by(slot_id=slot_id, vehicle_number="DL-01-AB-1234").first()
        assert saved is not None
        assert saved.status == "active"


def test_2_overlapping_reservation_rejected(app, client):
    """TEST 2: A second user attempts to reserve the same slot for an overlapping interval."""
    with app.app_context():
        slot = Slot.query.filter_by(label="A-01").first()
        user1 = User.query.filter_by(email="aarav@test.com").first()
        start = datetime.now() + timedelta(hours=3)
        end = start + timedelta(hours=3)
        db.session.add(
            Reservation(
                slot_id=slot.id,
                user_id=user1.id,
                start_at=start,
                end_at=end,
                status="active",
                vehicle_number="DL-01-AA-1111",
            )
        )
        db.session.commit()
        slot_id = slot.id

    login(client, "priya@test.com", "User@123")
    overlap_start = start + timedelta(hours=1)
    overlap_end = end + timedelta(hours=1)

    res = client.post(
        "/reserve",
        data={
            "slot_id": slot_id,
            "start_at": fmt_dt(overlap_start),
            "end_at": fmt_dt(overlap_end),
            "vehicle_number": "MH-12-BB-2222",
        },
    )
    assert res.status_code == 409
    assert b"unavailable for the selected interval" in res.data


def test_3_invalid_time_interval_rejected(app, client):
    """TEST 3: End time earlier than or equal to start time is rejected."""
    login(client, "aarav@test.com", "User@123")
    with app.app_context():
        slot_id = Slot.query.filter_by(label="A-01").first().id

    start = datetime.now() + timedelta(hours=4)
    invalid_end = start - timedelta(hours=1)

    res = client.post(
        "/reserve",
        data={
            "slot_id": slot_id,
            "start_at": fmt_dt(start),
            "end_at": fmt_dt(invalid_end),
            "vehicle_number": "DL-01-CC-3333",
        },
    )
    assert res.status_code == 400
    assert b"end time must be later than the start time" in res.data


def test_4_reservation_cancellation(app, client):
    """TEST 4: A user cancels an eligible reservation and status changes to cancelled."""
    with app.app_context():
        slot = Slot.query.filter_by(label="A-01").first()
        user1 = User.query.filter_by(email="aarav@test.com").first()
        start = datetime.now() + timedelta(hours=5)
        end = start + timedelta(hours=2)
        booking = Reservation(
            slot_id=slot.id,
            user_id=user1.id,
            start_at=start,
            end_at=end,
            status="active",
            vehicle_number="DL-01-DD-4444",
        )
        db.session.add(booking)
        db.session.commit()
        res_id = booking.id

    login(client, "aarav@test.com", "User@123")
    res = client.post(f"/reservations/{res_id}/cancel", follow_redirects=True)
    assert res.status_code == 200
    assert b"has been cancelled" in res.data

    with app.app_context():
        updated = db.session.get(Reservation, res_id)
        assert updated.status == "cancelled"


def test_5_unauthorized_attendant_access(client):
    """TEST 5: A normal user attempting to access attendant console is denied (403)."""
    login(client, "aarav@test.com", "User@123")
    res = client.get("/attendant")
    assert res.status_code == 403
    assert b"Access Denied" in res.data


def test_6_vehicle_entry_and_exit(app, client):
    """TEST 6: Attendant records entry, duplicate entry is blocked, and exit releases slot."""
    with app.app_context():
        slot = Slot.query.filter_by(label="A-01").first()
        user1 = User.query.filter_by(email="aarav@test.com").first()
        start = datetime.now() - timedelta(minutes=10)
        end = datetime.now() + timedelta(hours=2)
        booking = Reservation(
            slot_id=slot.id,
            user_id=user1.id,
            start_at=start,
            end_at=end,
            status="active",
            vehicle_number="DL-01-EE-5555",
        )
        db.session.add(booking)
        db.session.commit()
        res_id = booking.id
        slot_id = slot.id

    login(client, "attendant@test.com", "Attendant@123")

    # Record entry
    entry_res = client.post(f"/attendant/visits/enter/{res_id}", follow_redirects=True)
    assert entry_res.status_code == 200
    assert b"checked in" in entry_res.data

    with app.app_context():
        visit = Visit.query.filter_by(reservation_id=res_id).first()
        assert visit is not None
        assert visit.exited_at is None
        slot = db.session.get(Slot, slot_id)
        assert slot.current_status() == "occupied"
        visit_id = visit.id

    # Duplicate entry attempt must be rejected
    dup_res = client.post(f"/attendant/visits/enter/{res_id}")
    assert dup_res.status_code == 400

    # Record exit
    exit_res = client.post(f"/attendant/visits/exit/{visit_id}", follow_redirects=True)
    assert exit_res.status_code == 200
    assert b"Slot released" in exit_res.data

    with app.app_context():
        visit = db.session.get(Visit, visit_id)
        booking = db.session.get(Reservation, res_id)
        slot = db.session.get(Slot, slot_id)
        assert visit.exited_at is not None
        assert booking.status == "completed"
        assert slot.current_status() == "available"


def test_inactive_slot_reservation_rejected_and_assistant_api(app, client):
    """Extra check: Inactive slots cannot be reserved, and assistant returns rule-based label."""
    login(client, "aarav@test.com", "User@123")
    with app.app_context():
        inactive_slot = Slot.query.filter_by(label="A-02").first()
        slot_id = inactive_slot.id

    start = datetime.now() + timedelta(hours=1)
    end = start + timedelta(hours=1)
    res = client.post(
        "/reserve",
        data={
            "slot_id": slot_id,
            "start_at": fmt_dt(start),
            "end_at": fmt_dt(end),
            "vehicle_number": "DL-01-FF-6666",
        },
    )
    assert res.status_code == 400
    assert b"inactive" in res.data

    ast = client.get("/api/assistant?q=best+zone")
    assert ast.status_code == 200
    payload = ast.get_json()
    assert payload["label"] == "Demo Parking Assistant – Rule-Based, Not AI Powered."
    assert payload["total_available"] >= 1
