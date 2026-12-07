# 🍽️ DineFinder — Restaurant Search & Reservation System

A full-stack restaurant discovery and table reservation system built with **FastAPI** and vanilla **HTML/CSS/JavaScript**. It supports dual-role workflows (**Diners** and **Restaurant Owners**), real-time seat capacity tracking, business-rule enforcement, and persistent JSON storage without requiring an external database.

---

## ✨ Key Features

### 👤 For Diners (`X-Role: user`)
* **Smart Search & Filtering:** Search 50+ restaurants by name, cuisine, dietary preference (`Pure Veg` / `Veg & Non-Veg`), maximum budget, distance, and rating.
* **Bookmarks:** Save favorite restaurants to a personal shortlist and prevent duplicate bookmarks.
* **Table Reservations:** Reserve tables with automatic cost estimation (`avg_cost × members`) and real-time seat availability checks across 90-minute dining slots.
* **Rule Enforcement:**
  * Maximum of **1 active upcoming reservation** per user at a time.
  * Reservations cannot be modified or cancelled within **60 minutes** of the visit time.
  * Users with **3 cancellations** are automatically blocked from making further bookings.

### 🏪 For Restaurant Owners (`X-Role: owner`)
* **Restaurant Management:** Add new restaurants, update pricing/timings (`PATCH`), and remove listings (protected if upcoming reservations exist).
* **Owner Analytics Dashboard (`/stats`):** Track total bookings, upcoming visits, guest counts, bookmarks, most-booked restaurant, and expected revenue per venue.

---

## 🛠️ Tech Stack
* **Backend:** Python, FastAPI, Pydantic, Uvicorn
* **Frontend:** HTML5, CSS3, Vanilla JavaScript (Fetch API)
* **Storage:** Persistent JSON file storage (`owners.json`, `users.json`, `restaurants.json`, `bookmarks.json`, `reservations.json`)
* **Testing:** Automated end-to-end API verification script (`requests`)

---

## 📂 Project Structure

```text
restaurant-api/
├── main.py             # FastAPI application, Pydantic models, business rules & endpoints
├── index.html          # Single-page frontend UI for Diners and Restaurant Owners
├── test_file.py        # Automated API test checklist verifying status codes & rules
├── requirements.txt    # Python dependencies
├── .gitignore          # Excludes virtual environments, cache, and runtime JSON files
└── README.md           # Project documentation
```

---

## 🚀 How to Run the Program

### 1. Prerequisites
* **Python 3.10 or higher**

### 2. Install Dependencies
Open a terminal inside the project directory and install the required packages:

```bash
pip install -r requirements.txt
```

*(Optional)* Create and activate a virtual environment first:
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Start the Server
Run Uvicorn from the project folder:

```bash
uvicorn main:app --reload
```

* On the first startup, `main.py` automatically creates `owners.json`, `users.json`, `restaurants.json`, `bookmarks.json`, and `reservations.json` populated with starter data (5 owners, 10 users, 50 restaurants).
* If any JSON file is missing or corrupted, `load_data` safely recreates it from starter data without crashing the server.

### 4. Open Interactive API Docs (`/docs`)
Once the server displays `Uvicorn running on http://127.0.0.1:8000`:
* Open **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)** in your browser to test endpoints interactively (enter `user` or `owner` in the **`x-role`** header box on protected routes).
* Endpoints that depend on the current time accept an optional `?now=YYYY-MM-DDTHH:MM` query parameter (e.g., `?now=2026-12-05T18:30`) so time-based rules can be tested without waiting.

### 5. Run the Automated Test Suite (`test_file.py`)
1. Stop the server (`Ctrl + C`) and delete any existing runtime `.json` files (`owners.json`, `users.json`, `restaurants.json`, `bookmarks.json`, `reservations.json`) for a clean start.
2. Start the server:
   ```bash
   uvicorn main:app
   ```
3. In a second terminal, run:
   ```bash
   python test_file.py
   ```
   *(For a custom port, run `python test_file.py http://127.0.0.1:8010`.)*

### 6. Reset Data to a Clean Start
To reset everything back to the starter dataset:
1. Stop the server (`Ctrl + C`).
2. Delete `owners.json`, `users.json`, `restaurants.json`, `bookmarks.json`, and `reservations.json`.
3. Start the server again with `uvicorn main:app --reload`.

---

## ✅ Test Checklist

Begin from a **clean start** (server stopped, all 5 `.json` files deleted, server restarted). In the table below, `day1`, `day2`, `day3`, and `day4` refer to 1, 2, 3, and 4 days after today, and `now` is `today + "T10:00"`.

| # | Request (method, path, role, body) | State needed | Expected status | Expected reply or effect |
|---|---|---|---|---|
| 1 | `GET /health` (no role) | Clean start | `200` | `{"status": "ok"}` |
| 2 | `GET /restaurants` (no role) | Clean start | `200` | Returns 10 restaurants (default `limit=10`) |
| 3 | `GET /restaurants?limit=100` (no role) | Clean start | `200` | Returns all 50 starter restaurants |
| 4 | `GET /restaurants?food_type=Pure%20Veg&max_cost=150` (no role) | Clean start | `200` | Returns 4 Pure Veg restaurants costing `<= 150` |
| 5 | `GET /restaurants?cuisine=sushi` and `GET /restaurants?sort_by=rating&limit=1` (no role) | Clean start | `200` | Finds `East - The Oterra` (id `25`); top rated is `Racerista Cafe` (id `41`, rating `4.8`) |
| 6 | `GET /restaurants/1` (no role) | Clean start | `200` | Returns `Aahaar Veg` with `seating_capacity: 45` |
| 7 | `GET /restaurants/999` (no role) | Restaurant 999 absent | `404` | `"Restaurant not found"` |
| 8 | `POST /signup` (no role), body `{"role":"user","name":"Riya Verma","email":"riya@example.com","phone":"+91 98765 55555"}` | Clean start | `201` | Creates user with `id: 11`, `role: "user"` |
| 9 | `POST /signup` (no role), body `{"role":"user","name":"Riya V","email":"RIYA@example.com"}` | User `riya@example.com` exists | `409` | Rejects duplicate email (case-insensitive) for same role |
| 10 | `POST /signup` (no role), body `{"role":"user","name":"Other","email":"other@example.com","phone":"+91 98765 55555"}` | Phone already registered | `409` | Rejects duplicate user phone number |
| 11 | `POST /signup` (no role), body `{"role":"owner","name":"Riya Owner","email":"riya@example.com"}` | Email only used as `user` | `201` | Creates owner with `id: 6`, `role: "owner"` |
| 12 | `POST /signup` (no role), body `{"role":"user","name":"Bad Email","email":"not-an-email"}` | Any | `422` | Validation error on invalid email pattern |
| 13 | `GET /login?email=riya@example.com` (no `X-Role` header) | Any | `401` | Missing `X-Role` header rejected |
| 14 | `GET /login?email=riya@example.com` (`X-Role: admin`) | Any | `401` | Unknown role rejected |
| 15 | `GET /login?email=riya@example.com` (`X-Role: user`) | User 11 exists | `200` | Returns user profile with `id: 11` |
| 16 | `GET /login?email=nobody@example.com` (`X-Role: user`) | Email unregistered | `404` | `"No user with this email"` |
| 17 | `GET /home?person_id=1` (`X-Role: user`) | User 1 exists | `200` | Returns welcome message, bookmark count, upcoming booking, and 5 `top_rated` venues |
| 18 | `GET /home?person_id=1` (`X-Role: owner`) | Owner 1 exists | `200` | Returns welcome message, list of 10 owned restaurants, and upcoming reservation count |
| 19 | `POST /restaurants` (no role & `X-Role: user`), valid body | Any | `401` / `403` | `401` without header; `403` when called as `user` |
| 20 | `POST /restaurants` (`X-Role: owner`), body `{"owner_id":1,"name":"Spice Route Bistro","distance_km":0.9,"avg_cost":400,"food_type":"Veg & Non-Veg","cuisines":"North Indian, Mughlai","timings":"11:00 AM - 11:00 PM","seating_capacity":50}` | Owner 1 exists | `201` | Creates restaurant with `id: 51`, `rating: 0`, `review_count: 0` |
| 21 | `POST /restaurants` (`X-Role: owner`), same body (`name: "Spice Route Bistro"`) | Restaurant 51 exists | `409` | `"A restaurant with this name already exists"` |
| 22 | `POST /restaurants` (`X-Role: owner`), body with `owner_id: 99` | Owner 99 absent | `404` | `"Owner not found"` |
| 23 | `POST /restaurants` (`X-Role: owner`), invalid `avg_cost: 0`, `timings: "9am to 10pm"`, or `seating_capacity: 0` | Any | `422` | Pydantic `Field(...)` validation fails |
| 24 | `PATCH /restaurants/51?owner_id=1` (`X-Role: owner`), body `{"avg_cost": 450}` | Restaurant 51 owned by 1 | `200` | Updates `avg_cost` to `450` and saves to `restaurants.json` |
| 25 | `PATCH /restaurants/51?owner_id=2` (`X-Role: owner`) & `PATCH /restaurants/51?owner_id=1` (`X-Role: user`) | Restaurant 51 owned by 1 | `403` | Blocks non-owning owner (`403`) and `user` role (`403`) |
| 26 | `PATCH /restaurants/51?owner_id=1` (`X-Role: owner`), body `{"name": "Aahaar Veg"}` | Restaurant 1 named `Aahaar Veg` | `409` | Rejects rename to an existing restaurant's name |
| 27 | `GET /owners/1/restaurants` and `GET /owners/1` (`X-Role: owner`) | Owner 1 has 11 venues | `200` | Returns all 11 restaurants of owner 1; returns owner 1 profile |
| 28 | `POST /bookmarks` (`X-Role: owner`), body `{"user_id":1,"restaurant_id":1}` | Any | `403` | Owners cannot create bookmarks |
| 29 | `POST /bookmarks` (`X-Role: user`), body `{"user_id":1,"restaurant_id":1}` | User 1 & Restaurant 1 exist | `201` | Creates bookmark `id: 1` with `restaurant_name: "Aahaar Veg"` |
| 30 | `POST /bookmarks` (`X-Role: user`), body `{"user_id":1,"restaurant_id":1}` | Bookmark already exists | `409` | `"This restaurant is already bookmarked"` |
| 31 | `GET /users/1/bookmarks` (`X-Role: user`), then `DELETE /bookmarks/1?user_id=2` (`X-Role: user`), then `DELETE /bookmarks/1?user_id=1` (`X-Role: user`) | Bookmark 1 owned by user 1 | `200` / `403` / `204` | Lists 1 bookmark (`200`), blocks user 2 (`403`), deletes for user 1 (`204`) |
| 32 | `POST /reservations?now=<day1>T20:00` (`X-Role: user`), booking at `<day1>` `19:30` | Visit time in the past | `400` | `"The visit time is in the past"` |
| 33 | `POST /reservations?now=<now>` (`X-Role: user`), restaurant 2 (`12:00 PM - 11:00 PM`) at `10:00`, or restaurant 1 with `cuisine_preference: "Sushi"` | Restaurant closed / cuisine unsupported | `409` | Refuses closed-hour booking (`409`) and unsupported cuisine (`409`) |
| 34 | `POST /reservations?now=<now>` (`X-Role: user`), body `{"user_id":1,"restaurant_id":1,"visit_date":"<day1>","visit_time":"19:30","members":4,"cuisine_preference":"South Indian"}` | User 1 has 0 active bookings | `201` | Creates reservation `id: 1` with `cost_per_person: 175`, `estimated_cost: 700` |
| 35 | `POST /reservations?now=<now>` (`X-Role: user`), second booking for `user_id: 1` on `<day2>` | User 1 holds 1 active booking | `409` | Enforces 1 active reservation limit per user |
| 36 | `POST /reservations?now=<now>` (`X-Role: user`), user 2 books 12 seats at restaurant 21 (capacity 15) at `19:00` (`201`), then user 3 tries 5 seats at `19:45` (`409`) | Restaurant 21 has 15 seats | `201` / `409` | First booking succeeds (`201`); overlapping 90-min slot leaves only 3 free seats so 5 seats fails (`409`) |
| 37 | `PATCH /reservations/1?user_id=1&now=<day1>T18:45` (`X-Role: user`), body `{"members": 2}` | Within 60-min cutoff (`45 mins` left) | `409` | Refuses change inside the last 60 minutes before visit |
| 38 | `PATCH /reservations/1?user_id=1&now=<now>` (`X-Role: user`), body `{"members": 2}` | More than 60 mins before visit | `200` | Updates `members` to `2` and recalculates `estimated_cost` to `350` |
| 39 | `GET /reservations/1/summary?now=<now>` (`X-Role: owner`), `GET /restaurants/1/reservations?owner_id=1` (`X-Role: owner`), and `GET /users/1/reservations?status=upcoming&now=<now>` (`X-Role: user`) | Reservation 1 exists | `200` | Returns booking summary (`state: "upcoming"`), restaurant's bookings list, and user's upcoming list |
| 40 | `DELETE /restaurants/1?owner_id=1&now=<now>` (`X-Role: owner`) and `DELETE /users/1?now=<now>` (`X-Role: user`) | Upcoming reservation 1 active | `409` | Protects active restaurant (`409`) and active user (`409`) from deletion |
| 41 | `DELETE /reservations/1?user_id=1&now=<day1>T19:00` (`409`), then cancel 3 bookings in time (`204` each), check `GET /users/1` (`cancellations: 3`), then attempt 4th booking (`409`) | User 1 reaches 3 cancellations | `409` / `204` / `409` | Blocks late cancel (`409`); allows 3 timely cancels (`204`); blocks 4th booking (`409`) |
| 42 | `GET /stats?owner_id=3&now=<now>` (`X-Role: owner`), delete unused restaurant 51 & user 11 (`204`), then restart server without deleting `.json` files and call `GET /restaurants?limit=100` & `GET /users/2/reservations` (`X-Role: user`) | Owner 3 has user 2's booking at venue 21 | `200` / `204` / `200` | Stats show `total_reservations: 1`, `total_guests: 12`, `expected_revenue: 1500`; deletions return `204`; all saved data survives restart |