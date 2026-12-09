# Smart Parking Management System

A full-stack, software-based **Smart Parking Management System** built with Python, Flask, SQLAlchemy, SQLite, and Bootstrap 5. Designed to be clean, modular, and easy to explain during a first-year B.Tech CSE practical and viva.

> **Important Note:** This is a software-based parking management demonstration. It does **not** use physical hardware sensors, cameras, IoT devices, or automatic number plate recognition. All parking slot status changes come strictly from database records and authorized user/attendant actions.

---

## 1. Project Introduction

Finding and managing parking spaces in campuses, malls, and office complexes is difficult without a central booking and tracking system. The **Smart Parking Management System** provides a web dashboard where drivers can check slot availability by time interval, reserve slots without double-booking, manage their reservations, and where parking attendants can manually record vehicle entry and exit.

---

## 2. Project Objectives

- Display real-time database-backed parking slot availability across zones and categories.
- Allow authenticated users to reserve an available slot for a valid future time interval.
- Prevent overlapping reservations using backend validation and database transactions.
- Allow users to view and cancel eligible reservations.
- Provide a role-protected Attendant Console to manage slots and record manual vehicle entry and exit.
- Automatically update slot availability based on reservation and visit records.

---

## 3. Features

- **Parking Overview (`/overview`)**: KPI cards (Total, Available, Reserved, Occupied, Inactive), color-coded slot layout (Green = Available, Orange = Reserved, Red = Occupied, Grey = Inactive), Zone/Category/Time-interval filters, Chart.js zone breakdown, and a manual Refresh button.
- **Reserve Slot (`/reserve`)**: Server-validated booking form with future-time checks, end-after-start validation, inactive slot blocking, overlap prevention, and live interval availability preview.
- **My Reservations (`/my-reservations`)**: Filterable view of Active, Upcoming, Completed, and Cancelled reservations with Reservation ID, timestamps, and cancellation support.
- **Attendant Console (`/attendant`)**: Role-protected dashboard to add/edit/activate/deactivate slots, record vehicle entry (with duplicate-entry prevention), record vehicle exit (with entry-before-exit validation), and view visit history.
- **Rule-Based Demo Parking Assistant (`/api/assistant`)**: Clearly labelled **"Demo Parking Assistant – Rule-Based, Not AI Powered."** Queries live SQLite availability to suggest the best zone and available slot types.

---

## 4. Technologies Used

- **Frontend**: HTML5, CSS3, JavaScript, Bootstrap 5, Bootstrap Icons, Chart.js
- **Backend**: Python 3, Flask, Flask-Login, Werkzeug (PBKDF2-SHA256 password hashing)
- **Database**: SQLite (local development) with SQLAlchemy ORM; optional PostgreSQL support via `DATABASE_URL`
- **Testing**: `pytest`
- **Production Server**: `gunicorn`

---

## 5. System Architecture

```
Browser (Bootstrap 5 + JS + Chart.js)
        │
        ▼ HTTP Requests / JSON
Flask Application (routes.py + Flask-Login)
        │
        ▼ SQLAlchemy ORM + BEGIN IMMEDIATE Locking
SQLite Database (instance/parking.db) / Optional PostgreSQL
```

---

## 6. Database Design

The application uses five relational tables defined in `models.py`:

| Table | Key Columns | Purpose |
|---|---|---|
| `users` | `id`, `name`, `email`, `password_hash`, `role` (`user` / `attendant`) | Stores authenticated drivers and attendants with hashed passwords. |
| `zones` | `id`, `label` | Groups parking slots into physical areas (e.g., Zone A, Zone B, Zone C). |
| `slots` | `id`, `zone_id` (FK), `label`, `type`, `active` | Individual parking spaces (`Regular`, `Two-Wheeler`, `Accessible`, `EV Charging`). |
| `reservations` | `id`, `slot_id` (FK), `user_id` (FK), `start_at`, `end_at`, `status`, `vehicle_number`, `created_at` | Time-bound bookings (`active`, `completed`, `cancelled`). |
| `visits` | `id`, `reservation_id` (FK, unique), `entered_at`, `exited_at` | Tracks actual manual vehicle entry and exit for a reservation. |

---

## 7. Explanation of Zones, Slots, Reservations, and Visits

- **Zone**: A named section of the parking lot (e.g., `Zone A - Main Entrance`).
- **Slot**: A specific numbered parking spot inside a zone (e.g., `A-01`). Its status is computed dynamically:
  - **Inactive**: Disabled by an attendant (`active = False`).
  - **Occupied**: Has an active visit (`entered_at` recorded, `exited_at` is `NULL`).
  - **Reserved**: Has an `active` reservation overlapping the checked time/interval.
  - **Available**: Active slot with no active visit or conflicting reservation for the checked time.
- **Reservation**: A booking for a slot during `[start_at, end_at]`.
- **Visit**: Created when an attendant clicks **Record Entry** for a valid reservation, and closed when the attendant clicks **Record Exit**.

---

## 8. User Roles and Permissions

| Capability | User (`role='user'`) | Attendant (`role='attendant'`) |
|---|---|---|
| View Parking Overview & Assistant | Yes | Yes |
| Reserve & Cancel Own Reservations | Yes | Yes |
| Access Attendant Console (`/attendant`) | **Denied (403)** | Yes |
| Add / Edit / Toggle Parking Slots | **Denied (403)** | Yes |
| Record Vehicle Entry & Exit | **Denied (403)** | Yes |

---

## 9. Reservation Conflict Logic

Two reservations overlap if and only if:

```python
existing_start < requested_end AND existing_end > requested_start
```

- Cancelled reservations (`status == 'cancelled'`) are ignored during conflict checks.
- On SQLite, `BEGIN IMMEDIATE` is executed before checking and inserting a reservation so two concurrent requests cannot double-book the same slot.

---

## 10. AI-Assisted Feature Explanation

This project uses **Option B: Rule-Based Demonstration** (no external AI API key is required).

- It is explicitly labelled in the UI and API response as:
  **"Demo Parking Assistant – Rule-Based, Not AI Powered."**
- When a user clicks a quick-topic button or types a question, `/api/assistant` queries the live database to count available slots per zone and per category and returns deterministic, accurate guidance.

---

## 11. Installation Instructions

```bash
cd smart-parking-system
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

---

## 12. Setup Instructions

1. (Optional) Copy `.env.example` to `.env` and set a custom `SECRET_KEY`.
2. Initialize and seed the database (see Section 13).
3. Start the development server:

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## 13. Seed Database Instructions

Run the idempotent seed script (safe to run multiple times without creating duplicate records):

```bash
python seed.py
```

This creates 3 zones, 18 parking slots across 4 categories, 2 demo user accounts, 1 attendant account, and sample active, upcoming, completed, and cancelled reservations/visits.

---

## 14. Demo Login Credentials

> **Security Note:** Change these default demo passwords before deploying to a public environment.

| Role | Name | Email | Password |
|---|---|---|---|
| User | Aarav Sharma | `aarav@example.com` | `User@123` |
| User | Priya Patel | `priya@example.com` | `User@123` |
| Attendant | Vikram Singh | `attendant@smartpark.local` | `Attendant@123` |

---

## 15. Test Cases and Actual Results

Run the automated test suite with:

```bash
python -m pytest -v
```

| Test Case | Description | Expected Result | Actual Result |
|---|---|---|---|
| TEST 1 | Successful Reservation (`test_1_successful_reservation`) | Valid future booking saved with status `active` | **PASSED** |
| TEST 2 | Overlapping Reservation (`test_2_overlapping_reservation_rejected`) | Second user booking overlapping interval rejected (`409`) | **PASSED** |
| TEST 3 | Invalid Time Interval (`test_3_invalid_time_interval_rejected`) | End time <= start time rejected (`400`) | **PASSED** |
| TEST 4 | Reservation Cancellation (`test_4_reservation_cancellation`) | Eligible reservation status changed to `cancelled` | **PASSED** |
| TEST 5 | Unauthorized Attendant Access (`test_5_unauthorized_attendant_access`) | Normal user accessing `/attendant` receives `403` | **PASSED** |
| TEST 6 | Vehicle Entry and Exit (`test_6_vehicle_entry_and_exit`) | Entry creates visit, duplicate entry blocked (`400`), exit releases slot | **PASSED** |
| Extra | Inactive Slot & Assistant API (`test_inactive_slot_reservation_rejected_and_assistant_api`) | Inactive slot rejected (`400`), assistant returns rule-based label | **PASSED** |

All **7/7** tests passed.

---

## 16. Deployment Instructions (Render)

### Why SQLite Has Persistence Limitations on Render
Free/standard Render web services use an **ephemeral filesystem**, meaning a local SQLite file (`instance/parking.db`) is reset whenever the service restarts or redeploys.
- **For reliable production persistence**, attach a **Render Managed PostgreSQL** database and set the `DATABASE_URL` environment variable (already supported in `config.py`).
- Alternatively, attach a **Render Persistent Disk** mounted to `/opt/render/project/src/instance` if you want to keep SQLite.

### Steps to Deploy on Render
1. Push this repository to GitHub.
2. In the [Render Dashboard](https://dashboard.render.com/), click **New +** -> **Blueprint** (to use `render.yaml`) or **Web Service**.
3. Set Build Command: `pip install -r requirements.txt`
4. Set Start Command: `gunicorn app:app`
5. Add Environment Variables:
   - `SECRET_KEY`: a strong random string
   - `DATABASE_URL`: (optional) your Render PostgreSQL Internal Database URL (if using PostgreSQL, also add `psycopg2-binary` to `requirements.txt`).
6. After the first deploy, open the Render **Shell** tab and run:
   ```bash
   python seed.py
   ```

---

## 17. Project Limitations

- No physical IoT sensors, barriers, or ANPR cameras; entry/exit relies on attendant manual input.
- No online payment gateway or automated billing calculation.
- Single-facility scope (no multi-building campus selector).

---

## 18. Future Enhancements

- Fee calculation based on parked duration and slot category.
- QR code generation for each reservation to speed up attendant check-in.
- Automated email/SMS reminders before reservation start/expiry.
- Multi-campus support and PostgreSQL migration scripts via Flask-Migrate.
