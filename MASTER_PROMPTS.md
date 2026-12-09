# SmartPark – Master Prompts (Backend & Frontend)

---

## 1. Backend Master Prompt

```text
Act as a Senior Backend Engineer and Database Architect.

Build the complete backend and database layer for **SmartPark – Smart Parking Management System** using Python, Flask, Flask-SQLAlchemy, Flask-Login, Werkzeug, and SQLite (with optional PostgreSQL support via `DATABASE_URL`).

### Core Rules
- This is a software-based parking management demonstration. Do NOT simulate hardware sensors, cameras, IoT devices, or ANPR. All slot statuses must come strictly from database records and authorized user/attendant actions.
- Keep the code clean, modular, and easy to explain in a first-year B.Tech CSE viva.
- Hash all passwords with Werkzeug (`pbkdf2:sha256`). Never store plain-text passwords.

### 1. Project Files to Create
- `config.py`: `Config` (SQLite at `instance/parking.db`, optional `DATABASE_URL` with `postgres://` -> `postgresql://` normalization, `SECRET_KEY`, optional `GOOGLE_MAPS_API_KEY`) and `TestConfig` (`sqlite:///:memory:`, `TESTING=True`).
- `models.py`: SQLAlchemy models:
  1. `Facility` (`facilities`): `id`, `name` (unique), `company`, `address`, `latitude`, `longitude`, `hourly_rate`, `operating_hours`.
  2. `User` (`users`, `UserMixin`): `id`, `name`, `email` (unique), `password_hash`, `role` (`'user'` or `'attendant'`, CheckConstraint).
  3. `Zone` (`zones`): `id`, `facility_id` (FK -> `facilities.id`, nullable=True), `label`.
  4. `Slot` (`slots`): `id`, `zone_id` (FK -> `zones.id`), `label` (unique), `type` (`Regular`, `Two-Wheeler`, `Accessible`, `EV Charging`), `active` (Boolean). Include `current_status(check_start=None, check_end=None)` returning `'inactive'`, `'occupied'`, `'reserved'`, or `'available'`.
  5. `Reservation` (`reservations`): `id`, `slot_id` (FK), `user_id` (FK), `start_at`, `end_at`, `status` (`'active'`, `'completed'`, `'cancelled'`), `vehicle_number`, `created_at`. CheckConstraints for valid status and `end_at > start_at`. Include `display_category` (`active`, `upcoming`, `completed`, `cancelled`) and `can_cancel` (`status == 'active' and visit is None`).
  6. `Visit` (`visits`): `id`, `reservation_id` (FK, unique=True), `entered_at`, `exited_at` (nullable).
- `app.py`: Application factory `create_app(config_class=Config)` initializing `db`, `LoginManager`, `main_bp`, and 403/404 error handlers. Run on `PORT` env var (default `5050`).
- `seed.py`: Idempotent `seed_database()` inserting 2 demo users, 1 attendant, 5 nearby parking `Facility` locations with coordinates, 10 zones, 40 slots, and sample active/upcoming/completed/cancelled reservations and visits.

### 2. Required Routes & Business Logic (`routes.py`)
- **Auth:**
  - `GET/POST /login`: Authenticate user, redirect attendants to `/attendant` and normal users to `/map`.
  - `GET/POST /register`: Register a new `'user'` account (never allow self-registering as `'attendant'`).
  - `GET /logout`: Log out current user.
- **Nearby Parking Map & Facility Scoping:**
  - `GET /map` (`@login_required`): Return all facilities with live slot counts (`total`, `available`, `reserved`, `occupied`, `inactive`) and available categories.
  - `GET /select-facility/<int:facility_id>` and `GET /select-facility/all`: Store/clear `session["selected_facility_id"]` and redirect to `/overview`.
- **Parking Overview:**
  - `GET /overview` (`@login_required`): Support `zone_id`, `slot_type`, `start_at`, `end_at` filters scoped to the selected facility (if any). Compute KPI counts, per-zone counts, `zone_chart_data`, `category_chart_data`, and `slot_status_info`.
- **Reservations & Conflict Locking:**
  - `GET/POST /reserve` (`@login_required`): Enforce all backend validations:
    1. Valid `slot_id` and active slot (`slot.active == True`, else HTTP `400`).
    2. Valid `start_at` and `end_at`; `start_at > now`; `end_at > start_at` (else HTTP `400`).
    3. `vehicle_number` >= 3 characters.
    4. Execute `BEGIN IMMEDIATE` on SQLite before checking `Reservation.slot_id == slot.id AND status == 'active' AND start_at < requested_end AND end_at > requested_start`. If conflict exists, rollback and return HTTP `409`.
  - `GET /api/slots-availability` (`@login_required`): Return JSON slot availability for `start_at`, `end_at`, and optional `zone_id`.
  - `GET /my-reservations` (`@login_required`): List current user's reservations grouped by `active`, `upcoming`, `completed`, `cancelled`.
  - `POST /reservations/<int:res_id>/cancel` (`@login_required`): Allow owner or attendant to cancel only when `can_cancel` is True (else `400`/`403`).
- **Attendant Operations (`@attendant_required` returning HTTP `403` to normal users):**
  - `GET /attendant`: Render slots, KPI counts, active visits, active reservations, and recent history.
  - `POST /attendant/slots/add`, `POST /attendant/slots/<id>/edit`, `POST /attendant/slots/<id>/toggle`.
  - `POST /attendant/visits/enter/<res_id>`: Require `status == 'active'`, `slot.active == True`, and `visit is None` (prevent duplicate entry).
  - `POST /attendant/visits/exit/<visit_id>`: Require `exited_at is None` and `now >= entered_at`; set `visit.exited_at = now` and `reservation.status = 'completed'`.
- **Rule-Based Parking Support Assistant:**
  - `GET /api/assistant?q=...` (`@login_required`): Query live DB slot counts by zone and category, and return JSON with `"label": "Demo Parking Assistant – Rule-Based, Not AI Powered."` and deterministic guidance.

### 3. Automated Testing (`tests/test_app.py`)
Write `pytest` tests verifying:
1. Successful future reservation creation.
2. Overlapping reservation rejection (`409`).
3. Invalid time interval rejection (`400`).
4. Reservation cancellation.
5. Unauthorized attendant access blocked (`403`).
6. Attendant vehicle entry, duplicate entry blocking, and exit releasing the slot.
7. Inactive slot reservation rejection and rule-based assistant API label.
```

---

## 2. Frontend Master Prompt

```text
Act as an Expert UI/UX Designer and Senior Frontend Developer.

Design and build a modern, commercial SaaS-style frontend for **SmartPark – Smart Parking Management System** using HTML5, CSS3, JavaScript, Bootstrap 5, Inter typography, Lucide icons, Chart.js, and Leaflet.js / Google Maps JavaScript API.

### 1. Design System & Brand Identity (`static/css/style.css`)
- **Color Palette:**
  - Primary Dark Navy: `#14213D` (sidebar, auth backdrop)
  - Secondary Blue: `#2563EB` (active nav, primary CTAs)
  - Canvas Background: `#F5F7FB`
  - Card Surface: `#FFFFFF` with `1px solid #E2E8F0` border and subtle shadow
  - Status Colors:
    - Available: Soft Green (`#DCFCE7` bg / `#15803D` text)
    - Reserved: Soft Orange (`#FFEDD5` bg / `#C2410C` text)
    - Occupied: Soft Red (`#FEE2E2` bg / `#B91C1C` text)
    - Inactive: Soft Grey (`#E5E7EB` bg / `#4B5563` text)
  - Typography: `Inter`, Main Text `#172033`, Secondary Text `#64748B`.
- **Responsive Layout:** Fixed/sticky dark navy sidebar (`252px`) on desktop that collapses into a mobile slide-over drawer with backdrop on tablets/phones. Prevent horizontal overflow.

### 2. Shared Shell (`templates/base.html` & `static/js/script.js`)
- Sidebar sections:
  - **Workspace:** Nearby Parking Map (`/map`), Parking Overview (`/overview`), Reserve a Slot (`/reserve`), My Reservations (`/my-reservations`).
  - **Administration** (visible only to attendants): Attendant Console (`/attendant`).
  - **Footer:** User profile card with avatar initial, name, role badge, and Sign Out button.
- Micro-interactions in `script.js`: Initialize Lucide icons and Bootstrap tooltips, handle mobile sidebar drawer, show confirmation dialogs (`data-confirm`) and button loading spinners on critical actions, and wire up the live Assistant fetch calls.

### 3. Pages to Build
1. **Auth Pages (`login.html`, `register.html`, `error.html`):**
   - Centered white card on `#14213D` background with SmartPark logo mark, clean inputs, flash alerts, and a Demo Credentials helper card on login.
2. **Nearby Parking Companies Map (`map.html`):**
   - Header with search bar, slot category filter, **Use My Location** button (browser Geolocation + Haversine distance in km), and **View All Facilities** button.
   - Two-column layout: Interactive Map (Google Maps JS API when `GOOGLE_MAPS_API_KEY` is provided; Leaflet.js + OpenStreetMap fallback with direct **"Open in Google Maps"** links) + scrollable list of nearby parking company cards showing live Available/Reserved/Occupied counts, hourly rate, operating hours, and **View Slots & Reserve** CTA.
3. **Parking Overview (`overview.html`):**
   - Active Company banner with **Switch Company on Map** button.
   - Dashboard header with welcome message, current date, last updated timestamp, **Refresh**, and **Reserve a Slot** button.
   - 5 KPI cards (Total, Available, Reserved, Occupied, Inactive) with icons and proportional progress bars.
   - Horizontal filter bar (Zone, Category, Start Date/Time, End Date/Time, Apply, Reset, active-filter badge).
   - Zone sections with availability progress bars and interactive slot cards (Available cards link to `/reserve?slot_id=...`; Reserved/Occupied/Inactive cards open a status details modal).
   - Dedicated **Parking Analytics** section with 3 responsive Chart.js charts (Availability by Zone, Distribution by Category, Status Distribution).
   - Sticky **Parking Support Assistant** chat widget with 3 quick-question buttons, input form, response area, and the required badge: `"Demo Parking Assistant – Rule-Based, Not AI Powered."`
4. **Reserve a Slot (`reserve.html`):**
   - Two-column booking form: Left column for Zone filter, Slot selector, live Category & Availability badges, and **Check Selected Window** (`/api/slots-availability`); Right column for Start/End `datetime-local` inputs, Vehicle Number, live **Reservation Summary** box, and **Confirm Reservation** button.
5. **My Reservations (`my_reservations.html`):**
   - 5 summary KPI cards (Total, Upcoming, Active, Completed, Cancelled), status filter tabs, live client-side search + date filter, table with **View Details** modal, **Cancel** button where permitted, and empty state.
6. **Attendant Console (`attendant.html`):**
   - 5 top KPI cards (Total, Available, Reserved, Occupied, Active Visits).
   - Side-by-side **Active Visits (Record Exit)** and **Active Reservations (Record Entry)** tables with confirmation dialogs.
   - Searchable/filterable **Reservation Management & Visit History** table with details modal.
   - **Parking Management** section with Add Slot form, All Slots table, Edit Slot modal, and Activate/Deactivate toggle buttons.
```
