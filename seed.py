from datetime import datetime, timedelta
from models import db, Facility, User, Zone, Slot, Reservation, Visit


def seed_database() -> None:
    """Insert initial demo data idempotently (safe to run multiple times)."""
    # 1. Users
    demo_users = [
        {
            "name": "Aarav Sharma",
            "email": "aarav@example.com",
            "password": "User@123",
            "role": "user",
        },
        {
            "name": "Priya Patel",
            "email": "priya@example.com",
            "password": "User@123",
            "role": "user",
        },
        {
            "name": "Vikram Singh (Attendant)",
            "email": "attendant@smartpark.local",
            "password": "Attendant@123",
            "role": "attendant",
        },
    ]

    users_by_email = {}
    for u_data in demo_users:
        user = User.query.filter_by(email=u_data["email"]).first()
        if not user:
            user = User(name=u_data["name"], email=u_data["email"], role=u_data["role"])
            user.set_password(u_data["password"])
            db.session.add(user)
            db.session.flush()
        users_by_email[u_data["email"]] = user

    # 2. Nearby Parking Companies / Facilities
    facility_specs = [
        {
            "name": "SmartPark Central Plaza",
            "company": "SmartPark Mobility Pvt. Ltd.",
            "address": "Block A, Connaught Place, New Delhi",
            "latitude": 28.6315,
            "longitude": 77.2167,
            "hourly_rate": "₹40/hr",
            "operating_hours": "24/7 Open",
        },
        {
            "name": "MetroPark Rajiv Chowk Hub",
            "company": "MetroPark Solutions",
            "address": "Gate 4, Rajiv Chowk Metro, New Delhi",
            "latitude": 28.6328,
            "longitude": 77.2197,
            "hourly_rate": "₹35/hr",
            "operating_hours": "05:30 AM – 11:30 PM",
        },
        {
            "name": "UrbanLot Janpath Tower",
            "company": "UrbanLot Parking Corp.",
            "address": "Janpath Road, Near Tolstoy Marg, New Delhi",
            "latitude": 28.6272,
            "longitude": 77.2189,
            "hourly_rate": "₹50/hr",
            "operating_hours": "24/7 Open",
        },
        {
            "name": "GreenPark Mandi House Deck",
            "company": "GreenPark EV & Mobility",
            "address": "Tansen Marg, Mandi House, New Delhi",
            "latitude": 28.6256,
            "longitude": 77.2341,
            "hourly_rate": "₹30/hr",
            "operating_hours": "06:00 AM – 11:00 PM",
        },
        {
            "name": "ApexValet Barakhamba Gate",
            "company": "ApexValet Services",
            "address": "Barakhamba Road, Commercial District, New Delhi",
            "latitude": 28.6304,
            "longitude": 77.2255,
            "hourly_rate": "₹60/hr",
            "operating_hours": "07:00 AM – 10:00 PM",
        },
    ]

    facilities_by_name = {}
    for f_data in facility_specs:
        fac = Facility.query.filter_by(name=f_data["name"]).first()
        if not fac:
            fac = Facility(**f_data)
            db.session.add(fac)
            db.session.flush()
        facilities_by_name[f_data["name"]] = fac

    # 3. Zones per Facility
    zone_specs = [
        ("SmartPark Central Plaza", "Zone A - Main Entrance"),
        ("SmartPark Central Plaza", "Zone B - Covered Deck"),
        ("SmartPark Central Plaza", "Zone C - Two-Wheeler & EV"),
        ("MetroPark Rajiv Chowk Hub", "Level 1 - Express Bay"),
        ("MetroPark Rajiv Chowk Hub", "Level 2 - EV & Two-Wheeler"),
        ("UrbanLot Janpath Tower", "Basement 1 - Executive"),
        ("UrbanLot Janpath Tower", "Basement 2 - General"),
        ("GreenPark Mandi House Deck", "Solar Canopy - EV Hub"),
        ("GreenPark Mandi House Deck", "Two-Wheeler Bay"),
        ("ApexValet Barakhamba Gate", "Podium Level"),
    ]

    zones_by_key = {}
    for fac_name, z_label in zone_specs:
        fac = facilities_by_name[fac_name]
        zone = Zone.query.filter_by(facility_id=fac.id, label=z_label).first()
        if not zone:
            zone = Zone(facility_id=fac.id, label=z_label)
            db.session.add(zone)
            db.session.flush()
        zones_by_key[(fac_name, z_label)] = zone

    # 4. Slots across all 5 companies
    slot_specs = [
        # SmartPark Central Plaza (18 slots)
        ("SmartPark Central Plaza", "Zone A - Main Entrance", "A-01", "Accessible", True),
        ("SmartPark Central Plaza", "Zone A - Main Entrance", "A-02", "Accessible", True),
        ("SmartPark Central Plaza", "Zone A - Main Entrance", "A-03", "Regular", True),
        ("SmartPark Central Plaza", "Zone A - Main Entrance", "A-04", "Regular", True),
        ("SmartPark Central Plaza", "Zone A - Main Entrance", "A-05", "Regular", True),
        ("SmartPark Central Plaza", "Zone A - Main Entrance", "A-06", "Regular", True),
        ("SmartPark Central Plaza", "Zone B - Covered Deck", "B-01", "Regular", True),
        ("SmartPark Central Plaza", "Zone B - Covered Deck", "B-02", "Regular", True),
        ("SmartPark Central Plaza", "Zone B - Covered Deck", "B-03", "Regular", True),
        ("SmartPark Central Plaza", "Zone B - Covered Deck", "B-04", "Regular", True),
        ("SmartPark Central Plaza", "Zone B - Covered Deck", "B-05", "EV Charging", True),
        ("SmartPark Central Plaza", "Zone B - Covered Deck", "B-06", "EV Charging", True),
        ("SmartPark Central Plaza", "Zone C - Two-Wheeler & EV", "C-01", "Two-Wheeler", True),
        ("SmartPark Central Plaza", "Zone C - Two-Wheeler & EV", "C-02", "Two-Wheeler", True),
        ("SmartPark Central Plaza", "Zone C - Two-Wheeler & EV", "C-03", "Two-Wheeler", True),
        ("SmartPark Central Plaza", "Zone C - Two-Wheeler & EV", "C-04", "Two-Wheeler", True),
        ("SmartPark Central Plaza", "Zone C - Two-Wheeler & EV", "C-05", "EV Charging", True),
        ("SmartPark Central Plaza", "Zone C - Two-Wheeler & EV", "C-06", "Regular", False),
        # MetroPark Rajiv Chowk Hub (6 slots)
        ("MetroPark Rajiv Chowk Hub", "Level 1 - Express Bay", "M-01", "Regular", True),
        ("MetroPark Rajiv Chowk Hub", "Level 1 - Express Bay", "M-02", "Regular", True),
        ("MetroPark Rajiv Chowk Hub", "Level 1 - Express Bay", "M-03", "Accessible", True),
        ("MetroPark Rajiv Chowk Hub", "Level 2 - EV & Two-Wheeler", "M-04", "EV Charging", True),
        ("MetroPark Rajiv Chowk Hub", "Level 2 - EV & Two-Wheeler", "M-05", "Two-Wheeler", True),
        ("MetroPark Rajiv Chowk Hub", "Level 2 - EV & Two-Wheeler", "M-06", "Two-Wheeler", True),
        # UrbanLot Janpath Tower (6 slots)
        ("UrbanLot Janpath Tower", "Basement 1 - Executive", "U-01", "Regular", True),
        ("UrbanLot Janpath Tower", "Basement 1 - Executive", "U-02", "EV Charging", True),
        ("UrbanLot Janpath Tower", "Basement 1 - Executive", "U-03", "Accessible", True),
        ("UrbanLot Janpath Tower", "Basement 2 - General", "U-04", "Regular", True),
        ("UrbanLot Janpath Tower", "Basement 2 - General", "U-05", "Regular", True),
        ("UrbanLot Janpath Tower", "Basement 2 - General", "U-06", "Regular", False),
        # GreenPark Mandi House Deck (6 slots)
        ("GreenPark Mandi House Deck", "Solar Canopy - EV Hub", "G-01", "EV Charging", True),
        ("GreenPark Mandi House Deck", "Solar Canopy - EV Hub", "G-02", "EV Charging", True),
        ("GreenPark Mandi House Deck", "Solar Canopy - EV Hub", "G-03", "Regular", True),
        ("GreenPark Mandi House Deck", "Two-Wheeler Bay", "G-04", "Two-Wheeler", True),
        ("GreenPark Mandi House Deck", "Two-Wheeler Bay", "G-05", "Two-Wheeler", True),
        ("GreenPark Mandi House Deck", "Two-Wheeler Bay", "G-06", "Two-Wheeler", True),
        # ApexValet Barakhamba Gate (4 slots)
        ("ApexValet Barakhamba Gate", "Podium Level", "X-01", "Regular", True),
        ("ApexValet Barakhamba Gate", "Podium Level", "X-02", "Regular", True),
        ("ApexValet Barakhamba Gate", "Podium Level", "X-03", "Accessible", True),
        ("ApexValet Barakhamba Gate", "Podium Level", "X-04", "EV Charging", True),
    ]

    slots_by_label = {}
    for fac_name, z_label, s_label, s_type, s_active in slot_specs:
        slot = Slot.query.filter_by(label=s_label).first()
        if not slot:
            slot = Slot(
                zone_id=zones_by_key[(fac_name, z_label)].id,
                label=s_label,
                type=s_type,
                active=s_active,
            )
            db.session.add(slot)
            db.session.flush()
        slots_by_label[s_label] = slot

    # 5. Sample Reservations & Visits (only insert if reservations table is empty)
    if Reservation.query.count() == 0:
        now = datetime.now().replace(second=0, microsecond=0)
        aarav = users_by_email["aarav@example.com"]
        priya = users_by_email["priya@example.com"]

        res_occupied = Reservation(
            slot_id=slots_by_label["A-03"].id,
            user_id=aarav.id,
            start_at=now - timedelta(hours=1),
            end_at=now + timedelta(hours=2),
            status="active",
            vehicle_number="DL-01-AB-4521",
        )
        db.session.add(res_occupied)
        db.session.flush()
        db.session.add(
            Visit(
                reservation_id=res_occupied.id,
                entered_at=now - timedelta(minutes=45),
                exited_at=None,
            )
        )

        res_occupied_2 = Reservation(
            slot_id=slots_by_label["B-02"].id,
            user_id=priya.id,
            start_at=now - timedelta(minutes=30),
            end_at=now + timedelta(hours=3),
            status="active",
            vehicle_number="MH-12-XY-8890",
        )
        db.session.add(res_occupied_2)
        db.session.flush()
        db.session.add(
            Visit(
                reservation_id=res_occupied_2.id,
                entered_at=now - timedelta(minutes=20),
                exited_at=None,
            )
        )

        # Sample occupied at MetroPark so map shows live varied counts across companies
        res_metro = Reservation(
            slot_id=slots_by_label["M-01"].id,
            user_id=priya.id,
            start_at=now - timedelta(minutes=20),
            end_at=now + timedelta(hours=2),
            status="active",
            vehicle_number="DL-03-MP-7712",
        )
        db.session.add(res_metro)
        db.session.flush()
        db.session.add(
            Visit(
                reservation_id=res_metro.id,
                entered_at=now - timedelta(minutes=15),
                exited_at=None,
            )
        )

        db.session.add(
            Reservation(
                slot_id=slots_by_label["A-04"].id,
                user_id=priya.id,
                start_at=now - timedelta(minutes=10),
                end_at=now + timedelta(hours=2),
                status="active",
                vehicle_number="KA-05-MN-1122",
            )
        )
        db.session.add(
            Reservation(
                slot_id=slots_by_label["C-01"].id,
                user_id=aarav.id,
                start_at=now - timedelta(minutes=5),
                end_at=now + timedelta(hours=1, minutes=30),
                status="active",
                vehicle_number="DL-09-TW-3310",
            )
        )
        db.session.add(
            Reservation(
                slot_id=slots_by_label["B-05"].id,
                user_id=aarav.id,
                start_at=now + timedelta(hours=4),
                end_at=now + timedelta(hours=6),
                status="active",
                vehicle_number="DL-01-EV-9001",
            )
        )

        res_completed = Reservation(
            slot_id=slots_by_label["A-05"].id,
            user_id=aarav.id,
            start_at=now - timedelta(days=1, hours=3),
            end_at=now - timedelta(days=1, hours=1),
            status="completed",
            vehicle_number="DL-01-AB-4521",
        )
        db.session.add(res_completed)
        db.session.flush()
        db.session.add(
            Visit(
                reservation_id=res_completed.id,
                entered_at=now - timedelta(days=1, hours=2, minutes=50),
                exited_at=now - timedelta(days=1, hours=1, minutes=5),
            )
        )

        db.session.add(
            Reservation(
                slot_id=slots_by_label["B-01"].id,
                user_id=aarav.id,
                start_at=now + timedelta(days=1, hours=1),
                end_at=now + timedelta(days=1, hours=3),
                status="cancelled",
                vehicle_number="DL-01-AB-4521",
            )
        )

    db.session.commit()


if __name__ == "__main__":
    from app import create_app

    app = create_app()
    with app.app_context():
        db.create_all()
        seed_database()
        print("Database seeded successfully.")
