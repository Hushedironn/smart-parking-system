from datetime import datetime
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    """Registered user or parking attendant."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")  # 'user' or 'attendant'

    reservations = db.relationship("Reservation", back_populates="user", lazy=True)

    __table_args__ = (
        db.CheckConstraint("role IN ('user', 'attendant')", name="check_user_role"),
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_attendant(self) -> bool:
        return self.role == "attendant"


class Facility(db.Model):
    """Nearby parking company / facility shown on the map."""

    __tablename__ = "facilities"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    company = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    hourly_rate = db.Column(db.String(40), nullable=False, default="₹40/hr")
    operating_hours = db.Column(db.String(60), nullable=False, default="24/7 Open")

    zones = db.relationship("Zone", back_populates="facility", lazy=True, cascade="all, delete-orphan")


class Zone(db.Model):
    """Parking zone (e.g., Zone A - Main Entrance)."""

    __tablename__ = "zones"

    id = db.Column(db.Integer, primary_key=True)
    facility_id = db.Column(db.Integer, db.ForeignKey("facilities.id"), nullable=True, index=True)
    label = db.Column(db.String(80), nullable=False)

    facility = db.relationship("Facility", back_populates="zones")
    slots = db.relationship("Slot", back_populates="zone", lazy=True, cascade="all, delete-orphan")


class Slot(db.Model):
    """Individual parking slot inside a zone."""

    __tablename__ = "slots"

    id = db.Column(db.Integer, primary_key=True)
    zone_id = db.Column(db.Integer, db.ForeignKey("zones.id"), nullable=False, index=True)
    label = db.Column(db.String(30), unique=True, nullable=False)
    type = db.Column(db.String(30), nullable=False, default="Regular")
    active = db.Column(db.Boolean, nullable=False, default=True)

    zone = db.relationship("Zone", back_populates="slots")
    reservations = db.relationship("Reservation", back_populates="slot", lazy=True)

    def current_status(self, check_start: datetime = None, check_end: datetime = None) -> str:
        """
        Determine slot status for a point in time or time interval:
        - 'inactive': Slot disabled by attendant
        - 'occupied': A visit is currently active (entered_at set, exited_at is None)
        - 'reserved': An active reservation overlaps the checked time/interval
        - 'available': Otherwise
        """
        if not self.active:
            return "inactive"

        now = datetime.now()
        ref_start = check_start or now
        ref_end = check_end or now

        # Check if any reservation for this slot currently has an active visit
        for res in self.reservations:
            if res.status == "active" and res.visit is not None and res.visit.exited_at is None:
                # Only mark as occupied if checking current/overlapping time
                if check_start is None or (res.start_at < ref_end and res.end_at > ref_start):
                    return "occupied"

        # Check if any non-cancelled reservation overlaps the checked time/interval
        for res in self.reservations:
            if res.status == "active":
                if check_start is None and check_end is None:
                    if res.start_at <= now < res.end_at:
                        return "reserved"
                else:
                    if res.start_at < ref_end and res.end_at > ref_start:
                        return "reserved"

        return "available"


class Reservation(db.Model):
    """Time-bound parking slot reservation."""

    __tablename__ = "reservations"

    id = db.Column(db.Integer, primary_key=True)
    slot_id = db.Column(db.Integer, db.ForeignKey("slots.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    start_at = db.Column(db.DateTime, nullable=False, index=True)
    end_at = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="active")  # 'active', 'completed', 'cancelled'
    vehicle_number = db.Column(db.String(30), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    slot = db.relationship("Slot", back_populates="reservations")
    user = db.relationship("User", back_populates="reservations")
    visit = db.relationship("Visit", back_populates="reservation", uselist=False, lazy=True)

    __table_args__ = (
        db.CheckConstraint("status IN ('active', 'completed', 'cancelled')", name="check_reservation_status"),
        db.CheckConstraint("end_at > start_at", name="check_reservation_time_order"),
    )

    @property
    def display_category(self) -> str:
        """Human-friendly category for My Reservations: active, upcoming, completed, cancelled."""
        if self.status == "cancelled":
            return "cancelled"
        if self.status == "completed" or (self.visit and self.visit.exited_at is not None):
            return "completed"
        now = datetime.now()
        if self.visit and self.visit.exited_at is None:
            return "active"
        if self.start_at <= now < self.end_at:
            return "active"
        if self.start_at > now:
            return "upcoming"
        return "completed"

    @property
    def can_cancel(self) -> bool:
        """A reservation can be cancelled only if it is active and no visit has started."""
        return self.status == "active" and self.visit is None


class Visit(db.Model):
    """Manual vehicle entry and exit log linked to a reservation."""

    __tablename__ = "visits"

    id = db.Column(db.Integer, primary_key=True)
    reservation_id = db.Column(
        db.Integer, db.ForeignKey("reservations.id"), unique=True, nullable=False, index=True
    )
    entered_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    exited_at = db.Column(db.DateTime, nullable=True)

    reservation = db.relationship("Reservation", back_populates="visit")
