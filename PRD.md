# Product Requirements Document (PRD): SmartPark – Smart Parking Management System

**Version:** 1.0  
**Target Audience:** First-Year B.Tech CSE Practical / Viva & Product Stakeholders  
**Repository:** `smart-parking-system/`

---

## 1. Executive Summary & Problem Statement

Urban campuses, commercial districts, and transit hubs struggle with fragmented parking visibility and double-booked spaces. **SmartPark** is a software-based, full-stack **Smart Parking Management System** that enables drivers to discover nearby parking companies on an interactive map, inspect real-time database-backed slot availability, reserve slots for specific future time intervals without double-booking, and allows parking attendants to manage slots and record manual vehicle entry and exit.

> **Scope Boundary:** SmartPark is a software demonstration. It does **not** claim or simulate physical hardware sensors, IoT devices, barriers, or automatic number plate recognition (ANPR). All slot statuses are derived strictly from relational database records and authorized user/attendant actions.

---

## 2. Goals & Non-Goals

### Goals
- Provide an interactive **Nearby Parking Companies Map** (`/map`) where drivers can compare nearby facilities and select any company to view its zones and slots.
- Display real-time, time-interval-aware slot availability across **Available**, **Reserved**, **Occupied**, and **Inactive** states.
- Enforce strict server-side reservation validation and transactional conflict prevention.
- Separate **Driver (`user`)** and **Attendant (`attendant`)** roles with backend authorization checks (`403 Forbidden` for unauthorized access).
- Provide a clearly labelled, live-database **Rule-Based Parking Support Assistant** without fabricating AI capabilities.

### Non-Goals
- Hardware sensor / IoT / camera integration.
- Automated payment gateway or dynamic surge pricing.
- Native mobile apps (responsive web application only).

---

## 3. User Personas & Roles

| Role | Identifier | Permissions & Capabilities |
|---|---|---|
| **Driver (`user`)** | `role = 'user'` | Sign up/in, browse Nearby Parking Map, filter Parking Overview, reserve available slots, view/cancel own reservations, query Parking Support Assistant. Blocked (`403`) from Attendant Console. |
| **Parking Attendant (`attendant`)** | `role = 'attendant'` | All driver views plus full **Attendant Console**: add/edit/activate/deactivate slots, search/filter all reservations, record vehicle entry (`Visit`), and record vehicle exit to release slots. |

---

## 4. Functional Requirements

### 4.1 Authentication & Access Control (`/login`, `/register`, `/logout`)
- **Password Security:** Passwords are hashed using Werkzeug `pbkdf2:sha256` (`generate_password_hash` / `check_password_hash`); plain-text passwords are never stored.
- **Session Management:** Powered by `Flask-Login`. Public self-registration (`/register`) always assigns `role = 'user'`.
- **Route Protection:** All operational routes require `@login_required`; attendant routes require `@attendant_required` (HTTP `403` on unauthorized access).

### 4.2 Nearby Parking Companies Map (`/map`, `/select-facility/<id>`)
- Displays 5 seeded nearby parking companies (`Facility` table) with coordinates, address, hourly rate, operating hours, and live slot counts (**Available**, **Reserved**, **Occupied**, **Total**).
- **Map Engine:** Uses **Google Maps JavaScript API** when `GOOGLE_MAPS_API_KEY` is configured; defaults to interactive **Leaflet.js / OpenStreetMap** out of the box with direct **"Google Maps"** directions links on every card.
- **Discovery:** Supports search by company/location, slot category filtering (`Regular`, `Two-Wheeler`, `Accessible`, `EV Charging`), and browser geolocation (**Use My Location**) to calculate distance in km.
- **Facility Selection:** Clicking **View Slots & Reserve** sets `session["selected_facility_id"]` and opens **Parking Overview** scoped to that company.

### 4.3 Parking Overview Dashboard (`/overview`)
- **Header & Switcher:** Shows active company banner with **Switch Company on Map** button, personalized greeting, current date, last updated timestamp, **Refresh**, and **Reserve a Slot** CTA.
- **5 KPI Cards:** Total Parking Slots, Available Slots, Reserved Slots, Currently Occupied, Inactive Slots (with proportional progress bars from real DB counts).
- **Filters:** Horizontal desktop / stacked mobile filter bar for **Parking Zone**, **Slot Category**, **Start Date & Time**, and **End Date & Time** (with active-filter badge).
- **Zone & Slot Layout:** Separate section per zone with availability progress bar and color-coded interactive slot cards:
  - **Green (`#DCFCE7`)**: Available — links directly to `/reserve?slot_id=<id>`.
  - **Orange (`#FFEDD5`)**: Reserved — opens status details modal.
  - **Red (`#FEE2E2`)**: Occupied — opens active visit details modal.
  - **Grey (`#E5E7EB`)**: Inactive — opens maintenance/hold details modal.
- **Analytics (Chart.js):** 3 real-data charts:
  1. *Parking Availability by Zone* (stacked bar)
  2. *Slot Distribution by Category* (bar)
  3. *Parking Status Distribution* (doughnut)

### 4.4 Reserve a Slot (`/reserve`, `/api/slots-availability`)
- **Two-Column Form:** Left column for Zone, Slot, live Category & Availability, and **Check Selected Window**; Right column for Start/End Date & Time, Vehicle Registration Number, live **Reservation Summary**, and **Confirm Reservation**.
- **Backend Validation Rules (7 checks):**
  1. Valid slot selected.
  2. Valid start and end datetime format.
  3. Start time strictly in the future (`start_at > now`).
  4. End time strictly later than start time (`end_at > start_at`).
  5. Vehicle registration number >= 3 characters.
  6. Slot is active (`slot.active == True`).
  7. No overlapping active reservations (`existing.start_at < requested_end AND existing.end_at > requested_start` where `status == 'active'`), enforced inside a SQLite `BEGIN IMMEDIATE` transaction lock.

### 4.5 My Reservations (`/my-reservations`, `/reservations/<id>/cancel`)
- **5 Summary Cards:** Total, Upcoming, Active, Completed, Cancelled.
- **Table & Filters:** Status filter tabs, live text search (ID, zone, slot, vehicle), date filter, **View Details** modal, and **Cancel** button (permitted only when `status == 'active'` and no `Visit` has started).

### 4.6 Attendant Console (`/attendant`)
- **Top KPIs:** Total Slots, Available, Reserved, Occupied, Active Visits.
- **Vehicle Entry & Exit:**
  - **Record Entry** (`POST /attendant/visits/enter/<res_id>`): Attendant-only; requires `active` reservation and active slot; blocks duplicate entry (`Visit.reservation_id` unique constraint + backend check).
  - **Record Exit** (`POST /attendant/visits/exit/<visit_id>`): Attendant-only; verifies `exited_at >= entered_at`; sets `visit.exited_at` and marks reservation `completed`, releasing the slot.
- **Reservation Management:** Searchable/filterable table of all reservations with **View** details modal.
- **Parking Management:** Add new slots, edit slot zone/label/category, and activate/deactivate slots with confirmation dialogs.

### 4.7 Rule-Based Parking Support Assistant (`/api/assistant`)
- Clearly labelled **"Demo Parking Assistant – Rule-Based, Not AI Powered."**
- Queries live SQLite database records (scoped to selected facility if active) to answer quick questions on the best zone, available slot categories, and booking/cancellation rules.

---

## 5. Data Model (SQLite + SQLAlchemy)

1. **`facilities`**: `id`, `name`, `company`, `address`, `latitude`, `longitude`, `hourly_rate`, `operating_hours`
2. **`users`**: `id`, `name`, `email` (unique), `password_hash`, `role` (`user` | `attendant`)
3. **`zones`**: `id`, `facility_id` (FK -> `facilities.id`, nullable), `label`
4. **`slots`**: `id`, `zone_id` (FK -> `zones.id`), `label` (unique), `type`, `active`
5. **`reservations`**: `id`, `slot_id` (FK), `user_id` (FK), `start_at`, `end_at`, `status` (`active` | `completed` | `cancelled`), `vehicle_number`, `created_at`
6. **`visits`**: `id`, `reservation_id` (FK, unique), `entered_at`, `exited_at`

---

## 6. Non-Functional Requirements

- **Tech Stack:** Python 3, Flask, Flask-SQLAlchemy, Flask-Login, SQLite (local) / PostgreSQL (optional production via `DATABASE_URL`), Bootstrap 5, Inter font, Lucide icons, Chart.js, Leaflet.js / Google Maps JS API.
- **Responsiveness:** Collapsible mobile sidebar drawer, stacked KPI/filter grids, horizontally scrollable tables.
- **Reliability:** Transactional `BEGIN IMMEDIATE` locking for reservation writes; idempotent `seed.py`.

---

## 7. Verification & Acceptance Criteria

Automated `pytest` suite (`tests/test_app.py`) validates:
1. Successful future reservation creation.
2. Overlapping reservation rejection (`HTTP 409`).
3. Invalid time interval rejection (`HTTP 400`).
4. Reservation cancellation and slot release.
5. Unauthorized attendant console access denial (`HTTP 403`).
6. Attendant vehicle entry, duplicate entry blocking, and exit releasing the slot.
7. Inactive slot reservation rejection and rule-based assistant API label verification.
