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
