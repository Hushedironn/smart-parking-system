from datetime import datetime
from functools import wraps
import math
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import text
from models import Facility, Reservation, Slot, User, Visit, Zone, db

main_bp = Blueprint("main", __name__)

SLOT_TYPES = ["Regular", "Two-Wheeler", "Accessible", "EV Charging"]


def attendant_required(f):
    """Restrict access to users with the 'attendant' role."""

    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_attendant:
            abort(403)
        return f(*args, **kwargs)

    return decorated_function


def _parse_datetime(value: str):
    """Parse HTML datetime-local string (YYYY-MM-DDTHH:MM) into naive datetime."""
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            continue
    return None


def _acquire_write_lock():
    """Acquire an immediate write lock on SQLite to prevent concurrent double-bookings."""
    dialect = db.engine.dialect.name
    if dialect == "sqlite":
        db.session.execute(text("BEGIN IMMEDIATE"))


# ---------------------------------------------------------------------------
# Authentication Routes
# ---------------------------------------------------------------------------


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.parking_map"))
    return redirect(url_for("main.login"))


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.parking_map"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            login_user(user)
            flash(f"Welcome back, {user.name}!", "success")
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/"):
                return redirect(next_page)
            return redirect(url_for("main.attendant_console" if user.is_attendant else "main.parking_map"))

        flash("Invalid email or password. Please try again.", "danger")

    return render_template("login.html")


@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.overview"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
        elif password != confirm_password:
            flash("Passwords do not match.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            user = User(name=name, email=email, role="user")
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Account created successfully! Please sign in.", "success")
            return redirect(url_for("main.login"))

    return render_template("register.html")


@main_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.login"))


# ---------------------------------------------------------------------------
# Nearby Parking Companies Map & Facility Selection
# ---------------------------------------------------------------------------


def _get_selected_facility():
    """Return the currently selected Facility from query arg or session, if any."""
    fac_id = request.args.get("facility_id", type=int)
    if fac_id:
        fac = db.session.get(Facility, fac_id)
        if fac:
            session["selected_facility_id"] = fac.id
            return fac
    sess_id = session.get("selected_facility_id")
    if sess_id:
        return db.session.get(Facility, sess_id)
    return None


@main_bp.route("/map")
@login_required
def parking_map():
    facilities = Facility.query.order_by(Facility.id).all()
    facilities_payload = []

    for fac in facilities:
        fac_slots = [s for z in fac.zones for s in z.slots]
        counts = {"total": len(fac_slots), "available": 0, "reserved": 0, "occupied": 0, "inactive": 0}
        avail_types = set()
        for s in fac_slots:
            st = s.current_status()
            counts[st] += 1
            if st == "available":
                avail_types.add(s.type)

        facilities_payload.append(
            {
                "id": fac.id,
                "name": fac.name,
                "company": fac.company,
                "address": fac.address,
                "latitude": fac.latitude,
                "longitude": fac.longitude,
                "hourly_rate": fac.hourly_rate,
                "operating_hours": fac.operating_hours,
                "zones_count": len(fac.zones),
                "counts": counts,
                "available_types": sorted(avail_types),
                "select_url": url_for("main.select_facility", facility_id=fac.id),
            }
        )

    return render_template(
        "map.html",
        facilities=facilities_payload,
        google_maps_api_key=current_app.config.get("GOOGLE_MAPS_API_KEY", ""),
        selected_facility_id=session.get("selected_facility_id"),
    )


@main_bp.route("/select-facility/<int:facility_id>")
@login_required
def select_facility(facility_id):
    fac = Facility.query.get_or_404(facility_id)
    session["selected_facility_id"] = fac.id
    flash(f"Selected parking company: {fac.name} ({fac.company}).", "info")
    return redirect(url_for("main.overview"))


@main_bp.route("/select-facility/all")
@login_required
def select_all_facilities():
    session.pop("selected_facility_id", None)
    flash("Showing all parking facilities.", "info")
    return redirect(url_for("main.overview"))


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _facility_to_dict(fac: Facility, dist_km: float = None) -> dict:
    fac_slots = [s for z in fac.zones for s in z.slots]
    counts = {"total": len(fac_slots), "available": 0, "reserved": 0, "occupied": 0, "inactive": 0}
    avail_types = set()
    for s in fac_slots:
        st = s.current_status()
        counts[st] += 1
        if st == "available":
            avail_types.add(s.type)
    data = {
        "id": fac.id,
        "name": fac.name,
        "company": fac.company,
        "address": fac.address,
        "latitude": fac.latitude,
        "longitude": fac.longitude,
        "hourly_rate": fac.hourly_rate,
        "operating_hours": fac.operating_hours,
        "zones_count": len(fac.zones),
        "counts": counts,
        "available_types": sorted(avail_types),
        "select_url": url_for("main.select_facility", facility_id=fac.id),
    }
    if dist_km is not None:
        data["distance_km"] = round(dist_km, 2)
    return data


@main_bp.route("/api/nearby-facilities", methods=["POST"])
@login_required
def api_nearby_facilities():
    """Find or provision nearby parking companies around the user's coordinates."""
    payload = request.get_json(silent=True) or {}
    try:
        lat = float(payload.get("lat"))
        lng = float(payload.get("lng"))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid latitude and longitude are required."}), 400

    area_name = (payload.get("area_name") or "Your Location").strip()[:80]
    existing = Facility.query.all()
    nearby = [f for f in existing if _haversine_km(lat, lng, f.latitude, f.longitude) <= 15.0]

    created_new = False
    if not nearby:
        created_new = True
        templates = [
            ("Central AutoPark", "SmartPark Local Partner", 0.0042, 0.0035, "₹40/hr", "24/7 Open", "L1"),
            ("MetroLot Express", "MetroPark Solutions", -0.0048, 0.0041, "₹35/hr", "06:00 AM – 11:30 PM", "L2"),
            ("GreenCharge Hub", "GreenPark EV & Mobility", 0.0031, -0.0054, "₹30/hr", "24/7 Open", "L3"),
            ("CitySquare Valet", "UrbanLot Parking Corp.", -0.0058, -0.0038, "₹50/hr", "07:00 AM – 11:00 PM", "L4"),
        ]
        # Generate unique prefix per batch so slot labels never collide
        batch_num = Facility.query.count() + 1
        for idx, (title, comp, dlat, dlng, rate, hours, code) in enumerate(templates, start=1):
            fac_name = f"{title} – {area_name} #{batch_num}"
            fac = Facility(
                name=fac_name,
                company=comp,
                address=f"Near {area_name} ({lat + dlat:.4f}, {lng + dlng:.4f})",
                latitude=lat + dlat,
                longitude=lng + dlng,
                hourly_rate=rate,
                operating_hours=hours,
            )
            db.session.add(fac)
            db.session.flush()

            z1 = Zone(facility_id=fac.id, label="Zone A - Main Bay")
            z2 = Zone(facility_id=fac.id, label="Zone B - Two-Wheeler & EV")
            db.session.add_all([z1, z2])
            db.session.flush()

            prefix = f"N{batch_num}{idx}"
            slots = [
                Slot(zone_id=z1.id, label=f"{prefix}-01", type="Regular", active=True),
                Slot(zone_id=z1.id, label=f"{prefix}-02", type="Regular", active=True),
                Slot(zone_id=z1.id, label=f"{prefix}-03", type="Accessible", active=True),
                Slot(zone_id=z2.id, label=f"{prefix}-04", type="EV Charging", active=True),
                Slot(zone_id=z2.id, label=f"{prefix}-05", type="Two-Wheeler", active=True),
                Slot(zone_id=z2.id, label=f"{prefix}-06", type="Two-Wheeler", active=True),
            ]
            db.session.add_all(slots)
        db.session.commit()
        existing = Facility.query.all()
        nearby = [f for f in existing if _haversine_km(lat, lng, f.latitude, f.longitude) <= 15.0]

    results = sorted(
        (_facility_to_dict(f, _haversine_km(lat, lng, f.latitude, f.longitude)) for f in nearby),
        key=lambda x: x["distance_km"],
    )
    return jsonify({"facilities": results, "created": created_new, "center": {"lat": lat, "lng": lng}})


# ---------------------------------------------------------------------------
# Page A: Parking Overview
# ---------------------------------------------------------------------------


@main_bp.route("/overview")
@login_required
def overview():
    zone_id = request.args.get("zone_id", type=int)
    slot_type = request.args.get("slot_type", "").strip()
    start_str = request.args.get("start_at", "").strip()
    end_str = request.args.get("end_at", "").strip()

    check_start = _parse_datetime(start_str)
    check_end = _parse_datetime(end_str)

    if (check_start and not check_end) or (check_end and not check_start):
        flash("Please provide both start and end times to filter by time interval.", "warning")
        check_start, check_end = None, None
    elif check_start and check_end and check_end <= check_start:
        flash("Interval filter ignored: End time must be later than start time.", "warning")
        check_start, check_end = None, None

    selected_facility = _get_selected_facility()
    all_facilities = Facility.query.order_by(Facility.id).all()

    zone_query = Zone.query.order_by(Zone.label)
    if selected_facility:
        zone_query = zone_query.filter_by(facility_id=selected_facility.id)
    zones = zone_query.all()
    zone_ids = [z.id for z in zones]

    all_slots = (
        Slot.query.filter(Slot.zone_id.in_(zone_ids)).order_by(Slot.label).all()
        if zone_ids
        else []
    )

    # Compute overall summary counts across all slots (for KPI cards & Chart.js)
    counts = {"total": len(all_slots), "available": 0, "reserved": 0, "occupied": 0, "inactive": 0}
    zone_chart_data = {z.label: {"available": 0, "reserved": 0, "occupied": 0, "inactive": 0} for z in zones}
    category_chart_data = {t: 0 for t in SLOT_TYPES}

    slot_statuses = {}
    slot_status_info = {}
    now = datetime.now()
    for s in all_slots:
        st = s.current_status(check_start, check_end)
        slot_statuses[s.id] = st
        counts[st] += 1
        zone_chart_data[s.zone.label][st] += 1
        category_chart_data[s.type] = category_chart_data.get(s.type, 0) + 1

        if st == "occupied":
            active_res = next(
                (r for r in s.reservations if r.status == "active" and r.visit and r.visit.exited_at is None),
                None,
            )
            slot_status_info[s.id] = (
                f"Occupied since {active_res.visit.entered_at.strftime('%d %b %H:%M')} "
                f"(until {active_res.end_at.strftime('%H:%M')})"
                if active_res
                else "Currently occupied by an active visit."
            )
        elif st == "reserved":
            ref_start = check_start or now
            ref_end = check_end or now
            res_match = next(
                (
                    r
                    for r in s.reservations
                    if r.status == "active"
                    and (
                        (check_start is None and r.start_at <= now < r.end_at)
                        or (check_start is not None and r.start_at < ref_end and r.end_at > ref_start)
                    )
                ),
                None,
            )
            slot_status_info[s.id] = (
                f"Reserved from {res_match.start_at.strftime('%d %b %H:%M')} to {res_match.end_at.strftime('%d %b %H:%M')}"
                if res_match
                else "Reserved for the selected time window."
            )
        elif st == "inactive":
            slot_status_info[s.id] = "Disabled by attendant for maintenance or operational hold."
        else:
            slot_status_info[s.id] = "Ready to reserve."

    # Apply zone & slot_type filters for visual layout
    filtered_zones = []
    for z in zones:
        if zone_id and z.id != zone_id:
            continue
        z_slots = [
            s
            for s in sorted(z.slots, key=lambda x: x.label)
            if (not slot_type or s.type == slot_type)
        ]
        z_counts = {"total": len(z_slots), "available": 0, "reserved": 0, "occupied": 0, "inactive": 0}
        for s in z_slots:
            z_counts[slot_statuses[s.id]] += 1
        if z_slots or not slot_type:
            filtered_zones.append({"zone": z, "slots": z_slots, "counts": z_counts})

    filters_active = bool(zone_id or slot_type or (check_start and check_end))

    return render_template(
        "overview.html",
        selected_facility=selected_facility,
        all_facilities=all_facilities,
        zones=zones,
        filtered_zones=filtered_zones,
        slot_statuses=slot_statuses,
        slot_status_info=slot_status_info,
        slot_types=SLOT_TYPES,
        counts=counts,
        zone_chart_data=zone_chart_data,
        category_chart_data=category_chart_data,
        selected_zone_id=zone_id,
        selected_slot_type=slot_type,
        start_at=start_str,
        end_at=end_str,
        filters_active=filters_active,
        current_date=now.strftime("%A, %d %B %Y"),
        refreshed_at=now.strftime("%d %b %Y, %I:%M:%S %p"),
    )


# ---------------------------------------------------------------------------
# Page B: Reserve Slot
# ---------------------------------------------------------------------------


@main_bp.route("/reserve", methods=["GET", "POST"])
@login_required
def reserve():
    preselected_slot_id = request.args.get("slot_id", type=int)
    selected_facility = _get_selected_facility()

    # If a specific slot was clicked, align the selected facility to that slot's facility
    if preselected_slot_id:
        clicked_slot = db.session.get(Slot, preselected_slot_id)
        if clicked_slot and clicked_slot.zone and clicked_slot.zone.facility:
            selected_facility = clicked_slot.zone.facility
            session["selected_facility_id"] = selected_facility.id

    zone_query = Zone.query.order_by(Zone.label)
    if selected_facility:
        zone_query = zone_query.filter_by(facility_id=selected_facility.id)
    zones = zone_query.all()
    zone_ids = [z.id for z in zones]
    slots = (
        Slot.query.filter(Slot.zone_id.in_(zone_ids)).order_by(Slot.label).all()
        if zone_ids
        else []
    )

    if request.method == "POST":
        slot_id = request.form.get("slot_id", type=int)
        start_str = request.form.get("start_at", "").strip()
        end_str = request.form.get("end_at", "").strip()
        vehicle_number = request.form.get("vehicle_number", "").strip().upper()

        start_at = _parse_datetime(start_str)
        end_at = _parse_datetime(end_str)
        now = datetime.now()

        # Backend validation rules
        if not slot_id:
            flash("Please select a parking slot.", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 400

        if not start_at or not end_at:
            flash("Please enter valid start and end dates and times.", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 400

        if start_at <= now:
            flash("Reservation start time must be in the future.", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 400

        if end_at <= start_at:
            flash("Reservation end time must be later than the start time.", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 400

        if not vehicle_number or len(vehicle_number) < 3:
            flash("Please enter a valid vehicle registration number (at least 3 characters).", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 400

        slot = Slot.query.get(slot_id)
        if not slot:
            flash("Selected parking slot does not exist.", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 404

        if not slot.active:
            flash(f"Slot {slot.label} is currently inactive and cannot be reserved.", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 400

        # Transactional conflict check to prevent race conditions
        try:
            _acquire_write_lock()
            conflict = Reservation.query.filter(
                Reservation.slot_id == slot.id,
                Reservation.status == "active",
                Reservation.start_at < end_at,
                Reservation.end_at > start_at,
            ).first()

            if conflict:
                db.session.rollback()
                flash(
                    f"Slot {slot.label} is unavailable for the selected interval "
                    f"(conflicts with reservation #{conflict.id} from "
                    f"{conflict.start_at.strftime('%d %b %H:%M')} to {conflict.end_at.strftime('%d %b %H:%M')}).",
                    "danger",
                )
                return render_template(
                    "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                    form_data=request.form,
                ), 409

            new_res = Reservation(
                slot_id=slot.id,
                user_id=current_user.id,
                start_at=start_at,
                end_at=end_at,
                status="active",
                vehicle_number=vehicle_number,
            )
            db.session.add(new_res)
            db.session.commit()
            flash(
                f"Reservation #{new_res.id} confirmed for slot {slot.label} ({slot.zone.label})!",
                "success",
            )
            return redirect(url_for("main.my_reservations"))
        except Exception:
            db.session.rollback()
            flash("Could not complete reservation due to a database error. Please try again.", "danger")
            return render_template(
                "reserve.html", zones=zones, slots=slots, preselected_slot_id=slot_id,
                form_data=request.form,
            ), 500

    return render_template(
        "reserve.html",
        zones=zones,
        slots=slots,
        preselected_slot_id=preselected_slot_id,
        form_data={},
    )


@main_bp.route("/api/slots-availability")
@login_required
def api_slots_availability():
    """Return slot availability for a given time interval and optional zone_id."""
    start_at = _parse_datetime(request.args.get("start_at", ""))
    end_at = _parse_datetime(request.args.get("end_at", ""))
    zone_id = request.args.get("zone_id", type=int)

    query = Slot.query.order_by(Slot.label)
    if zone_id:
        query = query.filter_by(zone_id=zone_id)

    slots = query.all()
    results = []
    for s in slots:
        if start_at and end_at and end_at > start_at:
            status = s.current_status(start_at, end_at)
        else:
            status = s.current_status()
        results.append(
            {
                "id": s.id,
                "label": s.label,
                "zone_id": s.zone_id,
                "zone_label": s.zone.label,
                "type": s.type,
                "active": s.active,
                "status": status,
            }
        )
    return jsonify({"slots": results})


# ---------------------------------------------------------------------------
# Page C: My Reservations
# ---------------------------------------------------------------------------


@main_bp.route("/my-reservations")
@login_required
def my_reservations():
    filter_cat = request.args.get("category", "all").strip().lower()
    all_res = (
        Reservation.query.filter_by(user_id=current_user.id)
        .order_by(Reservation.start_at.desc())
        .all()
    )

    grouped = {"active": [], "upcoming": [], "completed": [], "cancelled": []}
    for r in all_res:
        grouped[r.display_category].append(r)

    if filter_cat in grouped:
        displayed = grouped[filter_cat]
    else:
        displayed = all_res
        filter_cat = "all"

    return render_template(
        "my_reservations.html",
        reservations=displayed,
        grouped=grouped,
        filter_cat=filter_cat,
    )


@main_bp.route("/reservations/<int:res_id>/cancel", methods=["POST"])
@login_required
def cancel_reservation(res_id):
    res = Reservation.query.get_or_404(res_id)

    if res.user_id != current_user.id and not current_user.is_attendant:
        abort(403)

    if not res.can_cancel:
        flash(
            f"Reservation #{res.id} cannot be cancelled (status: {res.status}, visit recorded: {res.visit is not None}).",
            "danger",
        )
        return redirect(url_for("main.my_reservations")), 400

    res.status = "cancelled"
    db.session.commit()
    flash(f"Reservation #{res.id} for slot {res.slot.label} has been cancelled.", "success")
    return redirect(url_for("main.my_reservations"))


# ---------------------------------------------------------------------------
# Page D: Attendant Console
# ---------------------------------------------------------------------------


@main_bp.route("/attendant")
@attendant_required
def attendant_console():
    zones = Zone.query.order_by(Zone.label).all()
    slots = Slot.query.order_by(Slot.label).all()
    active_visits = (
        Visit.query.filter(Visit.exited_at.is_(None))
        .order_by(Visit.entered_at.desc())
        .all()
    )
    active_reservations = (
        Reservation.query.filter_by(status="active")
        .order_by(Reservation.start_at.asc())
        .all()
    )
    history_reservations = (
        Reservation.query.order_by(Reservation.created_at.desc()).limit(30).all()
    )
    slot_statuses = {s.id: s.current_status() for s in slots}
    counts = {"total": len(slots), "available": 0, "reserved": 0, "occupied": 0, "inactive": 0}
    for st in slot_statuses.values():
        counts[st] += 1

    return render_template(
        "attendant.html",
        zones=zones,
        slots=slots,
        slot_types=SLOT_TYPES,
        slot_statuses=slot_statuses,
        counts=counts,
        active_visits=active_visits,
        active_reservations=active_reservations,
        history_reservations=history_reservations,
    )


@main_bp.route("/attendant/slots/add", methods=["POST"])
@attendant_required
def attendant_add_slot():
    zone_id = request.form.get("zone_id", type=int)
    label = request.form.get("label", "").strip().upper()
    slot_type = request.form.get("type", "Regular").strip()
    active = request.form.get("active") == "on"

    if not zone_id or not label:
        flash("Zone and Slot Label are required.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    if slot_type not in SLOT_TYPES:
        flash("Invalid slot type selected.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    if Slot.query.filter_by(label=label).first():
        flash(f"Slot label '{label}' already exists.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    new_slot = Slot(zone_id=zone_id, label=label, type=slot_type, active=active)
    db.session.add(new_slot)
    db.session.commit()
    flash(f"Parking slot {new_slot.label} added successfully.", "success")
    return redirect(url_for("main.attendant_console"))


@main_bp.route("/attendant/slots/<int:slot_id>/edit", methods=["POST"])
@attendant_required
def attendant_edit_slot(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    zone_id = request.form.get("zone_id", type=int)
    label = request.form.get("label", "").strip().upper()
    slot_type = request.form.get("type", slot.type).strip()

    if not zone_id or not label:
        flash("Zone and Slot Label cannot be empty.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    existing = Slot.query.filter(Slot.label == label, Slot.id != slot.id).first()
    if existing:
        flash(f"Another slot already uses label '{label}'.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    slot.zone_id = zone_id
    slot.label = label
    if slot_type in SLOT_TYPES:
        slot.type = slot_type
    db.session.commit()
    flash(f"Slot {slot.label} updated.", "success")
    return redirect(url_for("main.attendant_console"))


@main_bp.route("/attendant/slots/<int:slot_id>/toggle", methods=["POST"])
@attendant_required
def attendant_toggle_slot(slot_id):
    slot = Slot.query.get_or_404(slot_id)
    slot.active = not slot.active
    db.session.commit()
    state_label = "active" if slot.active else "inactive"
    flash(f"Slot {slot.label} marked as {state_label}.", "info")
    return redirect(url_for("main.attendant_console"))


@main_bp.route("/attendant/visits/enter/<int:res_id>", methods=["POST"])
@attendant_required
def attendant_record_entry(res_id):
    res = Reservation.query.get_or_404(res_id)

    if res.status != "active":
        flash(f"Cannot record entry: Reservation #{res.id} is {res.status}.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    if res.visit is not None:
        flash(f"Duplicate entry blocked: Visit already recorded for Reservation #{res.id}.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    if not res.slot.active:
        flash(f"Cannot record entry: Slot {res.slot.label} is inactive.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    visit = Visit(reservation_id=res.id, entered_at=datetime.now())
    db.session.add(visit)
    db.session.commit()
    flash(
        f"Vehicle {res.vehicle_number} checked in to slot {res.slot.label} (Reservation #{res.id}).",
        "success",
    )
    return redirect(url_for("main.attendant_console"))


@main_bp.route("/attendant/visits/exit/<int:visit_id>", methods=["POST"])
@attendant_required
def attendant_record_exit(visit_id):
    visit = Visit.query.get_or_404(visit_id)

    if visit.exited_at is not None:
        flash(f"Visit #{visit.id} has already been marked as exited.", "warning")
        return redirect(url_for("main.attendant_console")), 400

    now = datetime.now()
    if now < visit.entered_at:
        flash("Invalid exit time: Exit cannot occur before vehicle entry.", "danger")
        return redirect(url_for("main.attendant_console")), 400

    visit.exited_at = now
    visit.reservation.status = "completed"
    db.session.commit()
    flash(
        f"Vehicle {visit.reservation.vehicle_number} exited slot {visit.reservation.slot.label}. "
        "Slot released for upcoming/new reservations.",
        "success",
    )
    return redirect(url_for("main.attendant_console"))


# ---------------------------------------------------------------------------
# Rule-Based Demo Parking Assistant API
# ---------------------------------------------------------------------------


@main_bp.route("/api/assistant")
@login_required
def api_assistant():
    """
    Rule-based parking assistant querying live database records.
    Explicitly labelled as rule-based (not AI-powered).
    """
    query = request.args.get("q", "").strip().lower()
    selected_facility = _get_selected_facility()
    zone_query = Zone.query.order_by(Zone.label)
    if selected_facility:
        zone_query = zone_query.filter_by(facility_id=selected_facility.id)
    zones = zone_query.all()
    zone_ids = [z.id for z in zones]
    all_slots = Slot.query.filter(Slot.zone_id.in_(zone_ids)).all() if zone_ids else []

    zone_stats = []
    type_counts = {}
    total_available = 0

    for z in zones:
        avail_in_zone = [s for s in z.slots if s.current_status() == "available"]
        zone_stats.append({"label": z.label, "available": len(avail_in_zone), "total": len(z.slots)})
        total_available += len(avail_in_zone)

    for s in all_slots:
        if s.current_status() == "available":
            type_counts[s.type] = type_counts.get(s.type, 0) + 1

    best_zone = max(zone_stats, key=lambda x: x["available"]) if zone_stats else None

    if "type" in query or "ev" in query or "two" in query or "accessible" in query:
        if type_counts:
            parts = [f"{k}: {v} available" for k, v in sorted(type_counts.items())]
            reply = "Currently available slot categories: " + ", ".join(parts) + "."
        else:
            reply = "No slots of any category are currently available right now."
    elif "how" in query or "reserve" in query or "rule" in query or "cancel" in query:
        reply = (
            "To reserve a slot: choose a zone, pick an available slot, enter a future start time "
            "and a later end time, plus your vehicle registration number. You can cancel active "
            "reservations on 'My Reservations' before vehicle entry is recorded."
        )
    elif "zone" in query or "best" in query or "where" in query or "most" in query:
        if best_zone and best_zone["available"] > 0:
            breakdown = ", ".join(f"{z['label']} ({z['available']}/{z['total']})" for z in zone_stats)
            reply = (
                f"{best_zone['label']} currently has the most available slots "
                f"({best_zone['available']} free). Breakdown: {breakdown}."
            )
        else:
            reply = "All zones are currently full or inactive right now. Try selecting a future time interval on Reserve Slot."
    else:
        if total_available > 0 and best_zone:
            type_summary = ", ".join(f"{k} ({v})" for k, v in sorted(type_counts.items()))
            reply = (
                f"There are {total_available} available slots right now. "
                f"Best zone: {best_zone['label']} with {best_zone['available']} free slots. "
                f"Available types: {type_summary}."
            )
        else:
            reply = (
                "No slots are available right now, but you can book a future time interval "
                "from the Reserve Slot page."
            )

    return jsonify(
        {
            "label": "Demo Parking Assistant – Rule-Based, Not AI Powered.",
            "reply": reply,
            "total_available": total_available,
            "best_zone": best_zone,
            "available_by_type": type_counts,
        }
    )
