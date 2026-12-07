"""
main.py  -  Restaurant Reservation API  (a COMPLETE small project)
==================================================================
WHAT THIS PROGRAM IS
    A system where USERS search restaurants, bookmark favourites and reserve a
    table, and where restaurant OWNERS manage their own restaurants and see how
    many bookings they get. It has:
      * five kinds of data (MODELS):  owners, users, restaurants, bookmarks, reservations
      * two ROLES:                    owner and user
      * business RULES:               one booking at a time, a 1-hour cancel cut-off,
                                      opening hours, free seats, cancellation limit ...
      * data that SURVIVES a restart: five JSON files, no database
    Uses: dictionaries, lists, loops, functions, API endpoints, Pydantic models,
    status codes, file handling and exception handling.

HOW TO RUN IT
    1. Install once:      pip install -r requirements.txt
    2. Start the server:  uvicorn main:app --reload
    3. Open Web UI:       http://127.0.0.1:8000/
       Open API Docs:     http://127.0.0.1:8000/docs
    4. The first start creates owners.json, users.json, restaurants.json,
       bookmarks.json and reservations.json next to this file. To start again
       from scratch: stop the server, delete the five files, start the server.

HOW THE ROLES WORK (a simple stand-in for a real login)
    Every request may carry a HEADER named X-Role. Its value is either
        owner   (runs restaurants: adds, changes and deletes his own restaurants,
                 sees the bookings and the report of his restaurants)
        user    (searches, bookmarks, reserves, changes and cancels reservations)
    In /docs, every endpoint that needs a role shows an "x-role" box. Type the
    role there. After sign-up, the id you get back is what you send as
    user_id / owner_id, so the server knows WHICH user or owner is calling.
        no header, or an unknown role    ->  401 (we do not know who you are)
        a known role that is not allowed ->  403 (we know you, but you may not)

THE RULES OF THIS RESTAURANT SYSTEM
    * A user may hold only 1 upcoming reservation at a time.
    * A reservation cannot be changed or cancelled in the last 60 minutes
      before the visit (and not after it).
    * A user who cancelled 3 reservations is blocked from booking again.
    * The visit time must be in the future and inside the restaurant's timings.
    * The party must fit into the seats still free at that restaurant (a
      reservation uses its seats for 90 minutes).
    * The cuisine preference must be served by the restaurant.
    * The same restaurant cannot be bookmarked twice by the same user.
    * An owner may change or delete only his OWN restaurants (403), and not a
      restaurant that still has upcoming reservations (409).
    * A user with an upcoming reservation cannot delete their account (409).
    * Sign-up needs a name and a valid e-mail; the same e-mail cannot sign up
      twice for the same role.

TESTING HELP
    Some endpoints accept an optional ?now=YYYY-MM-DDTHH:MM (for example
    ?now=2026-12-05T18:30). It makes the server PRETEND that this is the
    current date and time, so that the "last 60 minutes" rule, upcoming and
    past reservations can be tested without waiting.
"""

# Standard library imports for JSON storage, file paths, date/time math, and type hints
import json
import os
from datetime import date, datetime, timedelta
from typing import Literal

# FastAPI framework imports for routing, headers, error responses, CORS, and serving index.html
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

# Pydantic imports for automatic request/response validation
from pydantic import BaseModel, Field

# Initialize the FastAPI application with metadata shown in /docs
app = FastAPI(
    title="Restaurant Reservation API",
    description="A complete example project: owners, users, restaurants, bookmarks, "
                "reservations, two roles, rules and data saved in JSON files.",
    version="1.0",
)

# Enable Cross-Origin Resource Sharing (CORS) so index.html can call the API
# even when opened directly as a local file or from another port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================================================================
# SECTION 1 - SETTINGS
# Business rule thresholds live in ONE place as named constants.
# To change a rule across the entire app, edit one line here.
# =====================================================================
MAX_ACTIVE_RESERVATIONS = 1   # Maximum upcoming reservations one user may hold at once
CHANGE_CUTOFF_MINUTES = 60    # Cutoff window (in minutes) before visit when edits/cancels lock
MAX_CANCELLATIONS = 3         # Total cancellations allowed before a user is blocked from booking
SLOT_MINUTES = 90             # Duration (in minutes) that a reservation occupies restaurant seats
TOP_RATED_COUNT = 5           # Number of top-rated restaurants shown on the user home feed


# =====================================================================
# SECTION 2 - STORAGE (file handling)
# One JSON file per entity type. The same load_data and save_data helper
# functions manage reading and writing all five JSON files.
# =====================================================================

# RESTAURANT_DATA env var allows tests to redirect storage; defaults to this script's folder
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FOLDER = os.environ.get("RESTAURANT_DATA", BASE_DIR)

OWNERS_FILE = os.path.join(DATA_FOLDER, "owners.json")
USERS_FILE = os.path.join(DATA_FOLDER, "users.json")
RESTAURANTS_FILE = os.path.join(DATA_FOLDER, "restaurants.json")
BOOKMARKS_FILE = os.path.join(DATA_FOLDER, "bookmarks.json")
RESERVATIONS_FILE = os.path.join(DATA_FOLDER, "reservations.json")

# Default starter owners seeded on first startup
STARTER_OWNERS = [
    {"id": 1, "name": "Suresh Babu", "email": "suresh.babu@example.com"},
    {"id": 2, "name": "Lakshmi Menon", "email": "lakshmi.menon@example.com"},
    {"id": 3, "name": "Imran Khan", "email": "imran.khan@example.com"},
    {"id": 4, "name": "Deepa Krishnan", "email": "deepa.krishnan@example.com"},
    {"id": 5, "name": "Harish Gowda", "email": "harish.gowda@example.com"},
]

# Default starter diners seeded on first startup (each starts with 0 cancellations)
STARTER_USERS = [
    {"id": 1, "name": "Aarav Sharma", "phone": "+91 98765 43210", "email": "aarav.sharma@example.com", "cancellations": 0},
    {"id": 2, "name": "Priya Nair", "phone": "+91 98765 43211", "email": "priya.nair@example.com", "cancellations": 0},
    {"id": 3, "name": "Rohan Mehta", "phone": "+91 98765 43212", "email": "rohan.mehta@example.com", "cancellations": 0},
    {"id": 4, "name": "Ananya Iyer", "phone": "+91 98765 43213", "email": "ananya.iyer@example.com", "cancellations": 0},
    {"id": 5, "name": "Vikram Singh", "phone": "+91 98765 43214", "email": "vikram.singh@example.com", "cancellations": 0},
    {"id": 6, "name": "Sneha Reddy", "phone": "+91 98765 43215", "email": "sneha.reddy@example.com", "cancellations": 0},
    {"id": 7, "name": "Karthik Rao", "phone": "+91 98765 43216", "email": "karthik.rao@example.com", "cancellations": 0},
    {"id": 8, "name": "Meera Gupta", "phone": "+91 98765 43217", "email": "meera.gupta@example.com", "cancellations": 0},
    {"id": 9, "name": "Arjun Das", "phone": "+91 98765 43218", "email": "arjun.das@example.com", "cancellations": 0},
    {"id": 10, "name": "Divya Patel", "phone": "+91 98765 43219", "email": "divya.patel@example.com", "cancellations": 0},
]

# 50 starter restaurants near IIITB. Owners 1..5 own 10 restaurants each (IDs 1-10, 11-20, etc.).
# avg_cost is in INR per person; timings is either "HH:MM AM - HH:MM PM" or "Open 24 Hrs".
STARTER_RESTAURANTS = [
    {"id": 1, "owner_id": 1, "name": "Aahaar Veg", "rating": 4.2, "review_count": 1166, "distance_km": 0.2, "avg_cost": 175, "food_type": "Pure Veg", "cuisines": "South Indian, North Indian, Fast Food, Chinese", "timings": "06:45 AM - 11:30 PM", "seating_capacity": 45, "online_menu": "Available (Magicpin)", "offers": "15% cashback on Magicpin vouchers"},
    {"id": 2, "owner_id": 1, "name": "Indian Grill House", "rating": 3.9, "review_count": 5700, "distance_km": 0.3, "avg_cost": 600, "food_type": "Veg & Non-Veg", "cuisines": "BBQ, North Indian, Mughlai, Chinese", "timings": "12:00 PM - 11:00 PM", "seating_capacity": 90, "online_menu": "Available (Zomato)", "offers": "15% off on Zomato Gold table booking"},
    {"id": 3, "owner_id": 1, "name": "Thalassery Restaurant", "rating": 4, "review_count": 18100, "distance_km": 0.38, "avg_cost": 450, "food_type": "Veg & Non-Veg", "cuisines": "Kerala, Seafood, Malabar, Biryani", "timings": "07:00 AM - 11:00 PM", "seating_capacity": 100, "online_menu": "Available (Swiggy)", "offers": "10% instant discount via Swiggy Dineout"},
    {"id": 4, "owner_id": 1, "name": "Village Restaurant", "rating": 3.8, "review_count": 4200, "distance_km": 0.4, "avg_cost": 550, "food_type": "Veg & Non-Veg", "cuisines": "North Indian, South Indian, Indo-Chinese", "timings": "11:30 AM - 11:00 PM", "seating_capacity": 100, "online_menu": "Available (Swiggy)", "offers": "Bank card discount up to ₹100 on delivery"},
    {"id": 5, "owner_id": 1, "name": "Moriz Restaurant", "rating": 3.9, "review_count": 23000, "distance_km": 0.5, "avg_cost": 525, "food_type": "Veg & Non-Veg", "cuisines": "Arabian, Mughlai, Kerala, Chinese", "timings": "11:30 AM - 11:30 PM", "seating_capacity": 140, "online_menu": "Available (Justdial)", "offers": "10-15% off on online delivery orders"},
    {"id": 6, "owner_id": 1, "name": "Neeladri Kitchen", "rating": 4.1, "review_count": 114, "distance_km": 0.5, "avg_cost": 200, "food_type": "Veg & Non-Veg", "cuisines": "South Indian, North Indian, Biryani, Rolls", "timings": "08:00 AM - 11:00 PM", "seating_capacity": 35, "online_menu": "Available (Magicpin)", "offers": "10% Magicpin voucher savings"},
    {"id": 7, "owner_id": 1, "name": "Mayuri Restaurant & Kitchen", "rating": 4, "review_count": 5200, "distance_km": 0.5, "avg_cost": 350, "food_type": "Veg & Non-Veg", "cuisines": "Andhra, Biryani, South Indian, North Indian", "timings": "11:30 AM - 11:00 PM", "seating_capacity": 75, "online_menu": "Available (Swiggy)", "offers": "10% instant card discount on Swiggy"},
    {"id": 8, "owner_id": 1, "name": "IDC Kitchen (Itly Dosa Coffee)", "rating": 4.3, "review_count": 3500, "distance_km": 0.6, "avg_cost": 150, "food_type": "Pure Veg", "cuisines": "South Indian (Idli, Dosa, Filter Coffee)", "timings": "06:30 AM - 10:30 PM", "seating_capacity": 30, "online_menu": "Available (Swiggy)", "offers": "Up to 15% pro discount on Swiggy"},
    {"id": 9, "owner_id": 1, "name": "A2B - Adyar Ananda Bhavan", "rating": 4.1, "review_count": 15500, "distance_km": 0.6, "avg_cost": 250, "food_type": "Pure Veg", "cuisines": "South Indian, Sweets, North Indian, Chaat", "timings": "07:00 AM - 10:30 PM", "seating_capacity": 110, "online_menu": "Available (Magicpin)", "offers": "10% cashback via Magicpin"},
    {"id": 10, "owner_id": 1, "name": "Barbeque Nation", "rating": 4.3, "review_count": 12000, "distance_km": 0.7, "avg_cost": 875, "food_type": "Veg & Non-Veg", "cuisines": "Barbecue Buffet, Kebabs, North Indian, Desserts", "timings": "12:00 PM - 11:00 PM", "seating_capacity": 190, "online_menu": "Available (Official App)", "offers": "Early bird buffet discount & student offer"},
    {"id": 11, "owner_id": 2, "name": "Mani's Dum Biryani", "rating": 4.5, "review_count": 8900, "distance_km": 0.75, "avg_cost": 225, "food_type": "Veg & Non-Veg", "cuisines": "Biryani, Mughlai, Kebabs", "timings": "11:00 AM - 11:00 PM", "seating_capacity": 40, "online_menu": "Available (Website/App)", "offers": "10% flat off on website/app orders"},
    {"id": 12, "owner_id": 2, "name": "Kapoor's Cafe", "rating": 4.3, "review_count": 7100, "distance_km": 0.8, "avg_cost": 350, "food_type": "Pure Veg", "cuisines": "Punjabi, Parathas, North Indian, Lassi", "timings": "08:00 AM - 11:00 PM", "seating_capacity": 60, "online_menu": "Available (Swiggy)", "offers": "10% off via Swiggy Dineout"},
    {"id": 13, "owner_id": 2, "name": "Anjappar Chettinad Restaurant", "rating": 4.1, "review_count": 4800, "distance_km": 0.8, "avg_cost": 250, "food_type": "Veg & Non-Veg", "cuisines": "Chettinad, South Indian, Seafood", "timings": "11:30 AM - 11:00 PM", "seating_capacity": 80, "online_menu": "Available (District)", "offers": "Table reservation promo deals"},
    {"id": 14, "owner_id": 2, "name": "Hyderabadi Spice", "rating": 4.4, "review_count": 6200, "distance_km": 0.85, "avg_cost": 200, "food_type": "Veg & Non-Veg", "cuisines": "Hyderabadi Biryani, Kebabs, Mughlai", "timings": "11:30 AM - 11:30 PM", "seating_capacity": 50, "online_menu": "Available (Swiggy)", "offers": "Flat ₹50 off on delivery"},
    {"id": 15, "owner_id": 2, "name": "Sector 144 Rooftop Pub & Kitchen", "rating": 4.7, "review_count": 5000, "distance_km": 0.85, "avg_cost": 900, "food_type": "Veg & Non-Veg", "cuisines": "Continental, North Indian, Asian, Cocktails", "timings": "12:00 PM - 01:00 AM", "seating_capacity": 180, "online_menu": "Available (Zomato)", "offers": "15% off on Zomato Gold table booking"},
    {"id": 16, "owner_id": 2, "name": "Kritunga Restaurant", "rating": 4.2, "review_count": 3800, "distance_km": 0.9, "avg_cost": 250, "food_type": "Veg & Non-Veg", "cuisines": "Rayalaseema, Andhra, Biryani, Spicy Meals", "timings": "11:30 AM - 11:00 PM", "seating_capacity": 90, "online_menu": "Available (Swiggy)", "offers": "Dineout booking discounts"},
    {"id": 17, "owner_id": 2, "name": "Just Fresh Point", "rating": 4.3, "review_count": 2000, "distance_km": 0.9, "avg_cost": 150, "food_type": "Pure Veg", "cuisines": "Fast Food, Street Food, Sweets, Snacks", "timings": "08:00 AM - 10:00 PM", "seating_capacity": 25, "online_menu": "Available (Swiggy)", "offers": "Combo snack offers on Swiggy"},
    {"id": 18, "owner_id": 2, "name": "Shoyal Veg Restaurant", "rating": 4.3, "review_count": 463, "distance_km": 0.9, "avg_cost": 550, "food_type": "Pure Veg", "cuisines": "Rajasthani, North Indian, Thalis", "timings": "08:00 AM - 11:00 PM", "seating_capacity": 50, "online_menu": "Available (Swiggy)", "offers": "10% flat discount on dine-in"},
    {"id": 19, "owner_id": 2, "name": "Sri Matha Sagar", "rating": 3.9, "review_count": 3100, "distance_km": 0.95, "avg_cost": 175, "food_type": "Pure Veg", "cuisines": "South Indian, Tiffins, North Indian, Meals", "timings": "06:30 AM - 10:30 PM", "seating_capacity": 60, "online_menu": "Available (Justdial)", "offers": "In-store tiffin combo offers"},
    {"id": 20, "owner_id": 2, "name": "California Burrito", "rating": 4.4, "review_count": 4100, "distance_km": 1, "avg_cost": 300, "food_type": "Veg & Non-Veg", "cuisines": "Mexican, Burritos, Tacos, Rice Bowls", "timings": "11:00 AM - 11:00 PM", "seating_capacity": 35, "online_menu": "Available (Official App)", "offers": "Free chips/drink on app registration"},
    {"id": 21, "owner_id": 3, "name": "Samosa Party", "rating": 4.5, "review_count": 2800, "distance_km": 1, "avg_cost": 125, "food_type": "Pure Veg", "cuisines": "Street Food, Chai, Samosas, Snacks", "timings": "08:00 AM - 10:00 PM", "seating_capacity": 15, "online_menu": "Available (Swiggy)", "offers": "Tea & Samosa combo saver passes"},
    {"id": 22, "owner_id": 3, "name": "Truffles", "rating": 4.5, "review_count": 18400, "distance_km": 1.05, "avg_cost": 350, "food_type": "Veg & Non-Veg", "cuisines": "Burgers, American, Pasta, Bakery, Shakes", "timings": "11:00 AM - 11:00 PM", "seating_capacity": 120, "online_menu": "Available (Zomato)", "offers": "Student & delivery app promos"},
    {"id": 23, "owner_id": 3, "name": "Meghana Foods", "rating": 4.5, "review_count": 21000, "distance_km": 1.1, "avg_cost": 300, "food_type": "Veg & Non-Veg", "cuisines": "Andhra Biryani, Spicy Chicken, Seafood", "timings": "11:30 AM - 11:00 PM", "seating_capacity": 150, "online_menu": "Available (Swiggy)", "offers": "Special party combo packs"},
    {"id": 24, "owner_id": 3, "name": "Alloro - The Oterra", "rating": 4.3, "review_count": 1800, "distance_km": 1.1, "avg_cost": 750, "food_type": "Veg & Non-Veg", "cuisines": "Italian Fine Dining, Wood-fired Pizza, Wine", "timings": "12:30 PM - 11:00 PM", "seating_capacity": 80, "online_menu": "Available (Hotel Site)", "offers": "Hotel guest privileges & card discounts"},
    {"id": 25, "owner_id": 3, "name": "East - The Oterra", "rating": 4.2, "review_count": 1500, "distance_km": 1.15, "avg_cost": 700, "food_type": "Veg & Non-Veg", "cuisines": "Pan-Asian, Dim Sum, Sushi, Wok Bowls", "timings": "12:30 PM - 11:00 PM", "seating_capacity": 75, "online_menu": "Available (Hotel Site)", "offers": "Corporate group dining packages"},
    {"id": 26, "owner_id": 3, "name": "New Punjabi Food Corner", "rating": 4.1, "review_count": 16500, "distance_km": 1.2, "avg_cost": 275, "food_type": "Veg & Non-Veg", "cuisines": "Punjabi, North Indian, Tandoori, Thalis", "timings": "11:00 AM - 11:00 PM", "seating_capacity": 45, "online_menu": "Available (Swiggy)", "offers": "Daily North Indian thali discounts"},
    {"id": 27, "owner_id": 3, "name": "Swagath Restaurant", "rating": 4, "review_count": 2300, "distance_km": 1.2, "avg_cost": 250, "food_type": "Veg & Non-Veg", "cuisines": "South Indian, Coastal, Seafood, Neer Dosa", "timings": "07:00 AM - 10:30 PM", "seating_capacity": 65, "online_menu": "Available (Swiggy)", "offers": "10% Swiggy delivery discount"},
    {"id": 28, "owner_id": 3, "name": "Delhi Base Sri Food Court", "rating": 4.1, "review_count": 19400, "distance_km": 1.25, "avg_cost": 175, "food_type": "Pure Veg", "cuisines": "North Indian, Parathas, Chole Bhature, Snacks", "timings": "08:00 AM - 10:00 PM", "seating_capacity": 50, "online_menu": "Available (Justdial)", "offers": "Meal box combo deals"},
    {"id": 29, "owner_id": 3, "name": "Rajasthani Charbuja Restaurant", "rating": 4.1, "review_count": 7300, "distance_km": 1.25, "avg_cost": 200, "food_type": "Pure Veg", "cuisines": "Rajasthani Unlimited Thali, North Indian", "timings": "11:00 AM - 10:30 PM", "seating_capacity": 40, "online_menu": "Available (Justdial)", "offers": "Group thali discount packages"},
    {"id": 30, "owner_id": 3, "name": "JMR Thottimane Hotel", "rating": 4.6, "review_count": 212, "distance_km": 1.3, "avg_cost": 250, "food_type": "Veg & Non-Veg", "cuisines": "Karavali, Mangalorean Seafood, South Indian", "timings": "07:30 AM - 10:30 PM", "seating_capacity": 40, "online_menu": "Available (Justdial)", "offers": "Daily fish lunch thali offers"},
    {"id": 31, "owner_id": 4, "name": "The Spicy Aroma & Ponchobyanjon", "rating": 4.3, "review_count": 289, "distance_km": 1.3, "avg_cost": 375, "food_type": "Veg & Non-Veg", "cuisines": "Authentic Bengali, Seafood, Mustard Fish", "timings": "10:00 AM - 11:00 PM", "seating_capacity": 35, "online_menu": "Available (Swiggy)", "offers": "Flat 10% off on online delivery"},
    {"id": 32, "owner_id": 4, "name": "Brews N Bites", "rating": 4.1, "review_count": 12000, "distance_km": 1.35, "avg_cost": 250, "food_type": "Veg & Non-Veg", "cuisines": "Chinese, Fast Food, Cafe, Beverages", "timings": "11:00 AM - 10:30 PM", "seating_capacity": 30, "online_menu": "Available (Swiggy)", "offers": "Beverage & starter combo passes"},
    {"id": 33, "owner_id": 4, "name": "Burger King", "rating": 4.2, "review_count": 8500, "distance_km": 1.35, "avg_cost": 200, "food_type": "Veg & Non-Veg", "cuisines": "Burgers, Fast Food, Whoppers, Fries", "timings": "10:00 AM - 01:00 AM", "seating_capacity": 60, "online_menu": "Available (BK App)", "offers": "King Value deals on official app"},
    {"id": 34, "owner_id": 4, "name": "KFC", "rating": 4.1, "review_count": 11200, "distance_km": 1.4, "avg_cost": 300, "food_type": "Veg & Non-Veg", "cuisines": "Fried Chicken, Burgers, Wings, Fast Food", "timings": "10:00 AM - 01:00 AM", "seating_capacity": 70, "online_menu": "Available (KFC App)", "offers": "Wednesday Bucket savings offers"},
    {"id": 35, "owner_id": 4, "name": "Nandhana Palace", "rating": 4.2, "review_count": 9800, "distance_km": 1.4, "avg_cost": 300, "food_type": "Veg & Non-Veg", "cuisines": "Andhra Meals, Biryani, Spicy Chicken Curry", "timings": "11:30 AM - 11:00 PM", "seating_capacity": 110, "online_menu": "Available (Swiggy)", "offers": "Corporate thali meal passes"},
    {"id": 36, "owner_id": 4, "name": "Cayuro Biryani", "rating": 3.8, "review_count": 450, "distance_km": 1.45, "avg_cost": 225, "food_type": "Veg & Non-Veg", "cuisines": "Biryani, South Indian Kebabs, Rice Bowls", "timings": "11:00 AM - 10:30 PM", "seating_capacity": 20, "online_menu": "Available (Swiggy)", "offers": "Online delivery cashback deals"},
    {"id": 37, "owner_id": 4, "name": "Royal Restaurant", "rating": 4, "review_count": 21, "distance_km": 1.45, "avg_cost": 150, "food_type": "Veg & Non-Veg", "cuisines": "North Indian, Chinese, Daily Meals", "timings": "07:00 AM - 08:30 PM", "seating_capacity": 30, "online_menu": "Available (Justdial)", "offers": "Budget thali specials"},
    {"id": 38, "owner_id": 4, "name": "Food Bae", "rating": 4, "review_count": 850, "distance_km": 1.5, "avg_cost": 250, "food_type": "Veg & Non-Veg", "cuisines": "Asian, Momos, Noodle Bowls, Chinese", "timings": "11:30 AM - 11:00 PM", "seating_capacity": 25, "online_menu": "Available (Swiggy)", "offers": "Flat 20% off on Swiggy orders"},
    {"id": 39, "owner_id": 4, "name": "New Andhra Kitchen & Curries", "rating": 4.1, "review_count": 1400, "distance_km": 1.5, "avg_cost": 175, "food_type": "Veg & Non-Veg", "cuisines": "Andhra Curries, Rice Bowls, Biryani", "timings": "11:00 AM - 10:30 PM", "seating_capacity": 25, "online_menu": "Available (Swiggy)", "offers": "Curry & rice combo savings"},
    {"id": 40, "owner_id": 4, "name": "7 Days Restaurant", "rating": 4, "review_count": 3100, "distance_km": 1.55, "avg_cost": 200, "food_type": "Veg & Non-Veg", "cuisines": "North Indian, Chinese, Daily Thalis", "timings": "11:00 AM - 11:00 PM", "seating_capacity": 40, "online_menu": "Available (Justdial)", "offers": "Student thali packages"},
    {"id": 41, "owner_id": 5, "name": "Racerista Cafe", "rating": 4.8, "review_count": 320, "distance_km": 1.6, "avg_cost": 300, "food_type": "Veg & Non-Veg", "cuisines": "Italian, Continental, Gourmet Coffee, Pasta", "timings": "11:00 AM - 11:00 PM", "seating_capacity": 30, "online_menu": "Available (Swiggy)", "offers": "Coffee & pasta combo deals"},
    {"id": 42, "owner_id": 5, "name": "Sundown Nirantara Resort", "rating": 4.1, "review_count": 124, "distance_km": 1.6, "avg_cost": 750, "food_type": "Veg & Non-Veg", "cuisines": "Multi-Cuisine, Garden Dining, Resort Buffet", "timings": "Open 24 Hrs", "seating_capacity": 120, "online_menu": "Available (Justdial)", "offers": "Resort dining package vouchers"},
    {"id": 43, "owner_id": 5, "name": "Protein Chef", "rating": 4.3, "review_count": 1100, "distance_km": 1.65, "avg_cost": 275, "food_type": "Veg & Non-Veg", "cuisines": "Healthy, Diet Food, High-Protein Bowls", "timings": "08:00 AM - 10:30 PM", "seating_capacity": 20, "online_menu": "Available (Swiggy)", "offers": "Monthly diet subscription plans"},
    {"id": 44, "owner_id": 5, "name": "Millet Express", "rating": 4.2, "review_count": 890, "distance_km": 1.7, "avg_cost": 200, "food_type": "Pure Veg", "cuisines": "Millet Tiffins, Healthy South Indian, Dosa", "timings": "07:00 AM - 10:00 PM", "seating_capacity": 25, "online_menu": "Available (Swiggy)", "offers": "Health pack discount passes"},
    {"id": 45, "owner_id": 5, "name": "Great Indian Khichdi by Eatfit", "rating": 4.4, "review_count": 4200, "distance_km": 1.7, "avg_cost": 180, "food_type": "Pure Veg", "cuisines": "Comfort Food, Khichdi, Healthy Thalis", "timings": "08:00 AM - 11:00 PM", "seating_capacity": 15, "online_menu": "Available (Eatfit App)", "offers": "Eatfit Cash & loyalty savings"},
    {"id": 46, "owner_id": 5, "name": "Bhimavaram Foods", "rating": 4.2, "review_count": 1600, "distance_km": 1.75, "avg_cost": 250, "food_type": "Veg & Non-Veg", "cuisines": "Andhra Seafood, Biryani, Spicy Meals", "timings": "11:30 AM - 10:30 PM", "seating_capacity": 45, "online_menu": "Available (Justdial)", "offers": "Weekend fish meal specials"},
    {"id": 47, "owner_id": 5, "name": "Paratha Box", "rating": 4.3, "review_count": 1300, "distance_km": 1.8, "avg_cost": 175, "food_type": "Pure Veg", "cuisines": "Stuffed Parathas, Lassi, North Indian Snacks", "timings": "08:00 AM - 11:00 PM", "seating_capacity": 20, "online_menu": "Available (Swiggy)", "offers": "Combo paratha box offers"},
    {"id": 48, "owner_id": 5, "name": "Avoke - The Avocado Cafe", "rating": 4.5, "review_count": 780, "distance_km": 1.85, "avg_cost": 350, "food_type": "Veg & Non-Veg", "cuisines": "Gourmet Avocado Bowls, Smoothies, Cafe", "timings": "09:00 AM - 10:00 PM", "seating_capacity": 25, "online_menu": "Available (Swiggy)", "offers": "10% off student ID discount"},
    {"id": 49, "owner_id": 5, "name": "Little Italy Kitchen", "rating": 4.3, "review_count": 2400, "distance_km": 1.9, "avg_cost": 500, "food_type": "Pure Veg", "cuisines": "Italian, Gourmet Wood-fired Pizza, Pasta", "timings": "12:00 PM - 11:00 PM", "seating_capacity": 60, "online_menu": "Available (Swiggy)", "offers": "Gourmet pizza discount deals"},
    {"id": 50, "owner_id": 5, "name": "Fruitoholic", "rating": 4.4, "review_count": 950, "distance_km": 1.95, "avg_cost": 125, "food_type": "Pure Veg", "cuisines": "Fresh Juices, Fruit Bowls, Smoothies, Salads", "timings": "07:00 AM - 11:00 PM", "seating_capacity": 15, "online_menu": "Available (Swiggy)", "offers": "Healthy combo subscription cards"},
]


def save_data(path, data):
    """Persist an in-memory Python list to disk as formatted UTF-8 JSON."""
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


def load_data(path, starter):
    """Read a list from a JSON file. If missing or damaged, recreate it from `starter`."""
    if not os.path.exists(path):
        starting_list = [dict(item) for item in starter]
        save_data(path, starting_list)
        return starting_list
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
            if not isinstance(data, list):
                raise ValueError("Expected a JSON list")
            return data
    except (json.JSONDecodeError, OSError, ValueError):
        starting_list = [dict(item) for item in starter]
        save_data(path, starting_list)
        return starting_list

# Load all five datasets into memory once at startup; mutations write back to disk immediately
owners = load_data(OWNERS_FILE, STARTER_OWNERS)
users = load_data(USERS_FILE, STARTER_USERS)
restaurants = load_data(RESTAURANTS_FILE, STARTER_RESTAURANTS)
bookmarks = load_data(BOOKMARKS_FILE, [])
reservations = load_data(RESERVATIONS_FILE, [])


# =====================================================================
# SECTION 3 - MODELS (Pydantic)
# "*In" schemas validate incoming JSON request bodies.
# "*Out" schemas shape and filter outgoing JSON responses.
# =====================================================================
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"                     # Basic user@domain.tld check
TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"                       # 24-hour clock "HH:MM" (00:00..23:59)
TIMINGS_PATTERN = (r"^(Open 24 Hrs|(0[1-9]|1[0-2]):[0-5]\d (AM|PM) - "
                   r"(0[1-9]|1[0-2]):[0-5]\d (AM|PM))$")          # e.g., "06:45 AM - 11:30 PM"


class SignupIn(BaseModel):
    """Payload required to register a new diner ('user') or manager ('owner')."""
    role: Literal["user", "owner"] = Field(examples=["user"])
    name: str = Field(min_length=2, max_length=60, examples=["Meera Nair"])
    email: str = Field(pattern=EMAIL_PATTERN, examples=["meera@example.com"])
    phone: str = Field(default="", max_length=20, examples=["+91 98765 40000"])


class PersonOut(BaseModel):
    """Returned after successful sign-up or login."""
    id: int
    role: str
    name: str
    email: str


class UserOut(BaseModel):
    """Public profile representation of a diner."""
    id: int
    name: str
    phone: str
    email: str
    cancellations: int


class OwnerOut(BaseModel):
    """Public profile representation of a restaurant owner."""
    id: int
    name: str
    email: str


class RestaurantIn(BaseModel):
    """Payload required when an owner creates a new restaurant listing."""
    owner_id: int = Field(gt=0, examples=[1])
    name: str = Field(min_length=1, max_length=100, examples=["Spice Garden"])
    distance_km: float = Field(ge=0, le=50, examples=[0.8])
    avg_cost: int = Field(gt=0, le=10000, examples=[300])
    food_type: Literal["Pure Veg", "Veg & Non-Veg"] = Field(examples=["Pure Veg"])
    cuisines: str = Field(min_length=2, max_length=150, examples=["South Indian, Chinese"])
    timings: str = Field(pattern=TIMINGS_PATTERN, examples=["11:00 AM - 10:30 PM"])
    seating_capacity: int = Field(ge=1, le=1000, examples=[40])
    online_menu: str = Field(default="Not available", max_length=100)
    offers: str = Field(default="", max_length=300)


class RestaurantUpdate(BaseModel):
    """Partial update payload (PATCH) for modifying an existing restaurant."""
    name: str | None = Field(default=None, min_length=1, max_length=100)
    distance_km: float | None = Field(default=None, ge=0, le=50)
    avg_cost: int | None = Field(default=None, gt=0, le=10000)
    food_type: Literal["Pure Veg", "Veg & Non-Veg"] | None = None
    cuisines: str | None = Field(default=None, min_length=2, max_length=150)
    timings: str | None = Field(default=None, pattern=TIMINGS_PATTERN)
    seating_capacity: int | None = Field(default=None, ge=1, le=1000)
    online_menu: str | None = Field(default=None, max_length=100)
    offers: str | None = Field(default=None, max_length=300)


class RestaurantOut(BaseModel):
    """Complete restaurant record returned by search and detail endpoints."""
    id: int
    owner_id: int
    name: str
    rating: float
    review_count: int
    distance_km: float
    avg_cost: int
    food_type: str
    cuisines: str
    timings: str
    seating_capacity: int
    online_menu: str
    offers: str


class BookmarkIn(BaseModel):
    """Payload to save a restaurant to a user's bookmarks."""
    user_id: int = Field(gt=0, examples=[1])
    restaurant_id: int = Field(gt=0, examples=[1])


class BookmarkOut(BaseModel):
    """Bookmark response enriched dynamically with `restaurant_name`."""
    id: int
    user_id: int
    restaurant_id: int
    restaurant_name: str
    saved_on: str


class ReservationIn(BaseModel):
    """Payload to book a table at a restaurant."""
    user_id: int = Field(gt=0, examples=[1])
    restaurant_id: int = Field(gt=0, examples=[1])
    visit_date: date = Field(examples=["2026-12-05"])
    visit_time: str = Field(pattern=TIME_PATTERN, examples=["19:30"])
    members: int = Field(ge=1, le=50, examples=[4])
    cuisine_preference: str = Field(default="any", min_length=2, max_length=60, examples=["Chinese"])


class ReservationUpdate(BaseModel):
    """Partial update payload (PATCH) for modifying an existing reservation."""
    visit_date: date | None = None
    visit_time: str | None = Field(default=None, pattern=TIME_PATTERN)
    members: int | None = Field(default=None, ge=1, le=50)
    cuisine_preference: str | None = Field(default=None, min_length=2, max_length=60)


class ReservationOut(BaseModel):
    """Stored reservation record with locked-in per-person and total cost."""
    id: int
    user_id: int
    restaurant_id: int
    visit_date: str
    visit_time: str
    members: int
    cuisine_preference: str
    cost_per_person: int
    estimated_cost: int


# =====================================================================
# SECTION 4 - HELPER FUNCTIONS
# Shared lookup, time-calculation, and business-rule validators used
# across multiple endpoints to avoid duplicating logic.
# =====================================================================
def check_role(x_role, allowed):
    """Verify the X-Role header is valid (401) and authorized for the route (403)."""
    if x_role not in ("owner", "user"):
        raise HTTPException(status_code=401,
                            detail="Send the header X-Role with the value owner or user")
    if x_role not in allowed:
        raise HTTPException(status_code=403,
                            detail="The role '" + x_role + "' is not allowed to do this")


def find_owner(owner_id):
    """Look up an owner by ID or raise 404."""
    for owner in owners:
        if owner["id"] == owner_id:
            return owner
    raise HTTPException(status_code=404, detail="Owner not found")


def find_user(user_id):
    """Look up a user by ID or raise 404."""
    for user in users:
        if user["id"] == user_id:
            return user
    raise HTTPException(status_code=404, detail="User not found")


def find_restaurant(restaurant_id):
    """Look up a restaurant by ID or raise 404."""
    for restaurant in restaurants:
        if restaurant["id"] == restaurant_id:
            return restaurant
    raise HTTPException(status_code=404, detail="Restaurant not found")


def find_bookmark(bookmark_id):
    """Look up a bookmark by ID or raise 404."""
    for bookmark in bookmarks:
        if bookmark["id"] == bookmark_id:
            return bookmark
    raise HTTPException(status_code=404, detail="Bookmark not found")


def find_reservation(reservation_id):
    """Look up a reservation by ID or raise 404."""
    for reservation in reservations:
        if reservation["id"] == reservation_id:
            return reservation
    raise HTTPException(status_code=404, detail="Reservation not found")


def next_id(items):
    """Generate the next sequential integer ID (max existing ID + 1)."""
    return max([item["id"] for item in items], default=0) + 1


def pick_now(now):
    """Return the simulated `now` timestamp if provided, otherwise real current local time."""
    if now is None:
        return datetime.now().replace(second=0, microsecond=0)
    return now.replace(tzinfo=None)  # Strip timezone info for consistent naive comparison


def visit_datetime(date_text, time_text):
    """Combine 'YYYY-MM-DD' and 'HH:MM' strings into a Python datetime object."""
    return datetime.fromisoformat(date_text + "T" + time_text)


def reservation_datetime(reservation):
    """Extract the scheduled visit datetime from a reservation dictionary."""
    return visit_datetime(reservation["visit_date"], reservation["visit_time"])


def is_upcoming(reservation, now):
    """Return True if the reservation's visit time is at or after `now`."""
    return reservation_datetime(reservation) >= now


def minutes_of_day(time_text):
    """Convert 24-hour 'HH:MM' text into total minutes elapsed since midnight (0..1439)."""
    hour, minute = time_text.split(":")
    return int(hour) * 60 + int(minute)


def clock_to_minutes(text):
    """Convert 12-hour 'HH:MM AM/PM' text into minutes elapsed since midnight."""
    clock, half = text.split(" ")
    hour, minute = clock.split(":")
    hour = int(hour) % 12  # Normalize 12 AM -> 0 and 12 PM -> 0 before adding 12 for PM
    if half == "PM":
        hour = hour + 12
    return hour * 60 + int(minute)


def is_open_at(restaurant, minutes):
    """Check whether `minutes` falls inside the restaurant's operating window,
    including 'Open 24 Hrs' and schedules extending past midnight (e.g., 01:00 AM)."""
    if restaurant["timings"] == "Open 24 Hrs":
        return True
    parts = restaurant["timings"].split(" - ")
    opens = clock_to_minutes(parts[0])
    closes = clock_to_minutes(parts[1])
    if opens < closes:
        return opens <= minutes < closes
    return minutes >= opens or minutes < closes  # Overnight schedule crossing midnight


def upcoming_reservations_of_user(user_id, now):
    """Count how many active upcoming reservations a specific user currently holds."""
    count = 0
    for reservation in reservations:
        if reservation["user_id"] == user_id and is_upcoming(reservation, now):
            count = count + 1
    return count


def upcoming_reservations_of_restaurant(restaurant_id, now):
    """Count how many active upcoming reservations exist at a specific restaurant."""
    count = 0
    for reservation in reservations:
        if reservation["restaurant_id"] == restaurant_id and is_upcoming(reservation, now):
            count = count + 1
    return count


def seats_taken(restaurant_id, date_text, minutes, skip_id=None):
    """Calculate total seats occupied at `restaurant_id` on `date_text` within
    +/- SLOT_MINUTES (90 mins) of `minutes`. `skip_id` excludes a reservation
    being edited so it doesn't block its own seat allocation."""
    taken = 0
    for reservation in reservations:
        if reservation["id"] == skip_id:
            continue
        if reservation["restaurant_id"] != restaurant_id or reservation["visit_date"] != date_text:
            continue
        gap = abs(minutes_of_day(reservation["visit_time"]) - minutes)
        if gap < SLOT_MINUTES:
            taken = taken + reservation["members"]
    return taken


def check_visit_rules(restaurant, date_text, time_text, members, cuisine, now, skip_id=None):
    """Validate booking constraints shared by POST and PATCH /reservations:
    1) Visit must not be in the past (400)
    2) Restaurant must be open at that hour (409)
    3) Requested cuisine must be served unless 'any' (409)
    4) Enough unreserved seats must remain in the 90-minute window (409)"""
    if visit_datetime(date_text, time_text) < now:
        raise HTTPException(status_code=400, detail="The visit time is in the past")
    minutes = minutes_of_day(time_text)
    if not is_open_at(restaurant, minutes):
        raise HTTPException(status_code=409,
                            detail=restaurant["name"] + " is closed at that time (open: "
                            + restaurant["timings"] + ")")
    if cuisine.lower() != "any" and cuisine.lower() not in restaurant["cuisines"].lower():
        raise HTTPException(status_code=409,
                            detail=restaurant["name"] + " does not serve '" + cuisine + "'")
    free = restaurant["seating_capacity"] - seats_taken(restaurant["id"], date_text, minutes, skip_id)
    if members > free:
        raise HTTPException(status_code=409,
                            detail="Only " + str(max(free, 0)) + " seats are free at that time")


def check_not_too_late(reservation, now):
    """Enforce the 60-minute lock window before visit time for edits and cancellations."""
    time_left = reservation_datetime(reservation) - now
    if time_left < timedelta(minutes=CHANGE_CUTOFF_MINUTES):
        raise HTTPException(status_code=409,
                            detail="Too late: a reservation cannot be changed or cancelled in the last "
                            + str(CHANGE_CUTOFF_MINUTES) + " minutes before the visit")


def check_own_reservation(reservation, user_id):
    """Ensure a user can only modify or cancel their own reservation (403 otherwise)."""
    if reservation["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="This reservation belongs to another user")


def check_own_restaurant(restaurant, owner_id):
    """Ensure an owner can only modify, inspect bookings for, or delete their own restaurant."""
    if restaurant["owner_id"] != owner_id:
        raise HTTPException(status_code=403, detail="This restaurant belongs to another owner")


def bookmark_view(bookmark):
    """Attach the restaurant's current name dynamically when returning a bookmark."""
    view = dict(bookmark)
    view["restaurant_name"] = find_restaurant(bookmark["restaurant_id"])["name"]
    return view


# Sort-key extractors for /restaurants query sorting
def rating_key(restaurant):
    return restaurant["rating"]


def cost_key(restaurant):
    return restaurant["avg_cost"]


def distance_key(restaurant):
    return restaurant["distance_km"]


# =====================================================================
# SECTION 5 - ENDPOINTS
# Standard flow: (1) check role -> (2) validate rules -> (3) mutate
# in-memory list -> (4) persist to JSON file -> (5) return response.
# =====================================================================

# ---------- frontend & health (no role needed) ----------
@app.get("/", include_in_schema=False)
def serve_frontend():
    """Serve index.html at the root URL so the web UI works out of the box."""
    index_path = os.path.join(BASE_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "DineFinder API is running. Visit /docs for API documentation."}


@app.get("/health", tags=["system"], summary="Is the server alive?")
def health():
    """Simple health-check endpoint."""
    return {"status": "ok"}


# ---------- sign-up, login, home ----------
@app.post("/signup", status_code=201, response_model=PersonOut, tags=["account"],
          summary="Sign up as a user or an owner (no role needed)")
def signup(body: SignupIn):
    """Register a new user or owner; rejects duplicate emails per role and duplicate phones."""
    email = body.email.lower()
    if body.role == "owner":
        for owner in owners:
            if owner["email"] == email:
                raise HTTPException(status_code=409, detail="This email is already registered as an owner")
        person = {"id": next_id(owners), "name": body.name, "email": email}
        owners.append(person)
        save_data(OWNERS_FILE, owners)
    else:
        for user in users:
            if user["email"] == email:
                raise HTTPException(status_code=409, detail="This email is already registered as a user")
            if body.phone != "" and user["phone"] == body.phone:
                raise HTTPException(status_code=409, detail="This phone number is already registered")
        person = {"id": next_id(users), "name": body.name, "phone": body.phone,
                  "email": email, "cancellations": 0}
        users.append(person)
        save_data(USERS_FILE, users)
    return {"id": person["id"], "role": body.role, "name": person["name"], "email": person["email"]}


@app.get("/login", response_model=PersonOut, tags=["account"],
         summary="Log in with your e-mail (owner or user)")
def login(email: str, x_role: str | None = Header(default=None)):
    """Look up an existing account by email within the role specified in X-Role."""
    check_role(x_role, ["owner", "user"])
    people = owners if x_role == "owner" else users
    for person in people:
        if person["email"] == email.lower():
            return {"id": person["id"], "role": x_role, "name": person["name"], "email": person["email"]}
    raise HTTPException(status_code=404, detail="No " + x_role + " with this email")


@app.get("/home", tags=["account"], summary="Home page, different for each role (owner or user)")
def home(person_id: int, now: datetime | None = None, x_role: str | None = Header(default=None)):
    """Return a personalized dashboard summary tailored to either a diner or an owner."""
    check_role(x_role, ["owner", "user"])
    current = pick_now(now)
    if x_role == "user":
        user = find_user(person_id)
        saved = sum(1 for b in bookmarks if b["user_id"] == person_id)
        next_visit = None
        for reservation in reservations:
            if reservation["user_id"] == person_id and is_upcoming(reservation, current):
                next_visit = reservation
        top = sorted(restaurants, key=rating_key, reverse=True)[:TOP_RATED_COUNT]
        return {"role": "user", "welcome": "Welcome, " + user["name"],
                "bookmarks": saved, "upcoming_reservation": next_visit, "top_rated": top}

    owner = find_owner(person_id)
    mine = []
    upcoming = 0
    for restaurant in restaurants:
        if restaurant["owner_id"] == person_id:
            mine.append(restaurant["name"])
            upcoming = upcoming + upcoming_reservations_of_restaurant(restaurant["id"], current)
    return {"role": "owner", "welcome": "Welcome, " + owner["name"],
            "restaurants": mine, "upcoming_reservations": upcoming}


# ---------- restaurants ----------
@app.get("/restaurants", response_model=list[RestaurantOut], tags=["restaurants"],
         summary="Search restaurants (no role needed)")
def list_restaurants(name: str | None = None, cuisine: str | None = None,
                     food_type: Literal["Pure Veg", "Veg & Non-Veg"] | None = None,
                     max_cost: int | None = None, min_rating: float = 0,
                     max_distance: float | None = None,
                     sort_by: Literal["rating", "cost", "distance"] | None = None,
                     limit: int = Query(default=10, ge=1, le=100)):
    """Filter, sort, and limit the list of restaurants based on optional query parameters."""
    result = []
    for restaurant in restaurants:
        if name is not None and name.lower() not in restaurant["name"].lower():
            continue
        if cuisine is not None and cuisine.lower() not in restaurant["cuisines"].lower():
            continue
        if food_type is not None and restaurant["food_type"] != food_type:
            continue
        if max_cost is not None and restaurant["avg_cost"] > max_cost:
            continue
        if restaurant["rating"] < min_rating:
            continue
        if max_distance is not None and restaurant["distance_km"] > max_distance:
            continue
        result.append(restaurant)

    if sort_by == "rating":
        result = sorted(result, key=rating_key, reverse=True)
    elif sort_by == "cost":
        result = sorted(result, key=cost_key)
    elif sort_by == "distance":
        result = sorted(result, key=distance_key)
    return result[:limit]


@app.get("/restaurants/{restaurant_id}", response_model=RestaurantOut, tags=["restaurants"],
         summary="All details of one restaurant (no role needed)")
def get_restaurant(restaurant_id: int):
    """Fetch full details for a single restaurant by its ID."""
    return find_restaurant(restaurant_id)


@app.post("/restaurants", status_code=201, response_model=RestaurantOut, tags=["restaurants"],
          summary="Add a restaurant (owner)")
def add_restaurant(body: RestaurantIn, x_role: str | None = Header(default=None)):
    """Create a new restaurant owned by `body.owner_id` (enforces unique restaurant names)."""
    check_role(x_role, ["owner"])
    find_owner(body.owner_id)
    for restaurant in restaurants:
        if restaurant["name"].lower() == body.name.lower():
            raise HTTPException(status_code=409, detail="A restaurant with this name already exists")
    restaurant = {"id": next_id(restaurants), "owner_id": body.owner_id, "name": body.name,
                  "rating": 0, "review_count": 0, "distance_km": body.distance_km,
                  "avg_cost": body.avg_cost, "food_type": body.food_type,
                  "cuisines": body.cuisines, "timings": body.timings,
                  "seating_capacity": body.seating_capacity, "online_menu": body.online_menu,
                  "offers": body.offers}
    restaurants.append(restaurant)
    save_data(RESTAURANTS_FILE, restaurants)
    return restaurant


@app.patch("/restaurants/{restaurant_id}", response_model=RestaurantOut, tags=["restaurants"],
           summary="Change some fields of your restaurant (owner)")
def update_restaurant(restaurant_id: int, body: RestaurantUpdate, owner_id: int,
                      x_role: str | None = Header(default=None)):
    """Partially update a restaurant owned by `owner_id`."""
    check_role(x_role, ["owner"])
    restaurant = find_restaurant(restaurant_id)
    check_own_restaurant(restaurant, owner_id)
    changes = body.model_dump(exclude_none=True)  # Only apply fields explicitly provided in request
    if "name" in changes:
        for other in restaurants:
            if other["id"] != restaurant_id and other["name"].lower() == changes["name"].lower():
                raise HTTPException(status_code=409, detail="A restaurant with this name already exists")
    for key, value in changes.items():
        restaurant[key] = value
    save_data(RESTAURANTS_FILE, restaurants)
    return restaurant


@app.delete("/restaurants/{restaurant_id}", status_code=204, tags=["restaurants"],
            summary="Delete your restaurant (owner)")
def delete_restaurant(restaurant_id: int, owner_id: int, now: datetime | None = None,
                      x_role: str | None = Header(default=None)):
    """Delete an owner's restaurant if it has no upcoming bookings, cleaning up dependent records."""
    check_role(x_role, ["owner"])
    restaurant = find_restaurant(restaurant_id)
    check_own_restaurant(restaurant, owner_id)
    if upcoming_reservations_of_restaurant(restaurant_id, pick_now(now)) > 0:
        raise HTTPException(status_code=409, detail="This restaurant still has upcoming reservations")
    restaurants.remove(restaurant)
    # Remove orphaned bookmarks and historical reservations referencing this restaurant
    for bookmark in list(bookmarks):
        if bookmark["restaurant_id"] == restaurant_id:
            bookmarks.remove(bookmark)
    for reservation in list(reservations):
        if reservation["restaurant_id"] == restaurant_id:
            reservations.remove(reservation)
    save_data(RESTAURANTS_FILE, restaurants)
    save_data(BOOKMARKS_FILE, bookmarks)
    save_data(RESERVATIONS_FILE, reservations)


@app.get("/owners/{owner_id}/restaurants", response_model=list[RestaurantOut], tags=["owners"],
         summary="All restaurants of one owner (owner)")
def owner_restaurants(owner_id: int, x_role: str | None = Header(default=None)):
    """List every restaurant managed by `owner_id`."""
    check_role(x_role, ["owner"])
    find_owner(owner_id)
    return [r for r in restaurants if r["owner_id"] == owner_id]


@app.get("/restaurants/{restaurant_id}/reservations", response_model=list[ReservationOut],
         tags=["owners"], summary="Reservations at your restaurant, optional ?visit_date= (owner)")
def restaurant_reservations(restaurant_id: int, owner_id: int, visit_date: date | None = None,
                            x_role: str | None = Header(default=None)):
    """View bookings for a restaurant owned by `owner_id`, optionally filtered by date."""
    check_role(x_role, ["owner"])
    restaurant = find_restaurant(restaurant_id)
    check_own_restaurant(restaurant, owner_id)
    result = []
    for reservation in reservations:
        if reservation["restaurant_id"] != restaurant_id:
            continue
        if visit_date is not None and reservation["visit_date"] != visit_date.isoformat():
            continue
        result.append(reservation)
    return result


# ---------- users and owners ----------
@app.get("/users/{user_id}", response_model=UserOut, tags=["users"],
         summary="One user (user or owner)")
def get_user(user_id: int, x_role: str | None = Header(default=None)):
    """Fetch profile and cancellation count for a user."""
    check_role(x_role, ["user", "owner"])
    return find_user(user_id)


@app.get("/owners/{owner_id}", response_model=OwnerOut, tags=["owners"],
         summary="One owner (owner)")
def get_owner(owner_id: int, x_role: str | None = Header(default=None)):
    """Fetch profile details for a restaurant owner."""
    check_role(x_role, ["owner"])
    return find_owner(owner_id)


@app.delete("/users/{user_id}", status_code=204, tags=["users"],
            summary="Delete a user account (user)")
def delete_user(user_id: int, now: datetime | None = None, x_role: str | None = Header(default=None)):
    """Delete a user account if they hold no active upcoming reservations."""
    check_role(x_role, ["user"])
    user = find_user(user_id)
    if upcoming_reservations_of_user(user_id, pick_now(now)) > 0:
        raise HTTPException(status_code=409, detail="This user still has an upcoming reservation")
    users.remove(user)
    for bookmark in list(bookmarks):
        if bookmark["user_id"] == user_id:
            bookmarks.remove(bookmark)
    for reservation in list(reservations):
        if reservation["user_id"] == user_id:
            reservations.remove(reservation)
    save_data(USERS_FILE, users)
    save_data(BOOKMARKS_FILE, bookmarks)
    save_data(RESERVATIONS_FILE, reservations)


# ---------- bookmarks ----------
@app.post("/bookmarks", status_code=201, response_model=BookmarkOut, tags=["bookmarks"],
          summary="Bookmark a restaurant (user)")
def add_bookmark(body: BookmarkIn, x_role: str | None = Header(default=None)):
    """Save a restaurant to a user's shortlist (rejects duplicates with 409)."""
    check_role(x_role, ["user"])
    find_user(body.user_id)
    find_restaurant(body.restaurant_id)
    for bookmark in bookmarks:
        if bookmark["user_id"] == body.user_id and bookmark["restaurant_id"] == body.restaurant_id:
            raise HTTPException(status_code=409, detail="This restaurant is already bookmarked")
    bookmark = {"id": next_id(bookmarks), "user_id": body.user_id,
                "restaurant_id": body.restaurant_id, "saved_on": date.today().isoformat()}
    bookmarks.append(bookmark)
    save_data(BOOKMARKS_FILE, bookmarks)
    return bookmark_view(bookmark)


@app.get("/users/{user_id}/bookmarks", response_model=list[BookmarkOut], tags=["bookmarks"],
         summary="The bookmarks tab of one user (user)")
def user_bookmarks(user_id: int, x_role: str | None = Header(default=None)):
    """Return all bookmarked restaurants for `user_id`."""
    check_role(x_role, ["user"])
    find_user(user_id)
    return [bookmark_view(b) for b in bookmarks if b["user_id"] == user_id]


@app.delete("/bookmarks/{bookmark_id}", status_code=204, tags=["bookmarks"],
            summary="Remove a bookmark (user)")
def delete_bookmark(bookmark_id: int, user_id: int, x_role: str | None = Header(default=None)):
    """Remove a bookmark belonging to `user_id`."""
    check_role(x_role, ["user"])
    bookmark = find_bookmark(bookmark_id)
    if bookmark["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="This bookmark belongs to another user")
    bookmarks.remove(bookmark)
    save_data(BOOKMARKS_FILE, bookmarks)


# ---------- reservations ----------
@app.post("/reservations", status_code=201, response_model=ReservationOut, tags=["reservations"],
          summary="Reserve a table (user)")
def add_reservation(body: ReservationIn, now: datetime | None = None,
                    x_role: str | None = Header(default=None)):
    """Create a table reservation after enforcing cancellation limits, single-booking limit,
    opening hours, cuisine match, and 90-minute seat capacity rules."""
    check_role(x_role, ["user"])
    user = find_user(body.user_id)
    restaurant = find_restaurant(body.restaurant_id)
    current = pick_now(now)

    # Rule 1: Block users who have reached MAX_CANCELLATIONS (3)
    if user["cancellations"] >= MAX_CANCELLATIONS:
        raise HTTPException(status_code=409,
                            detail="Blocked: this user cancelled " + str(MAX_CANCELLATIONS)
                            + " reservations")
    # Rule 2: Allow at most MAX_ACTIVE_RESERVATIONS (1) upcoming booking at a time
    if upcoming_reservations_of_user(body.user_id, current) >= MAX_ACTIVE_RESERVATIONS:
        raise HTTPException(status_code=409,
                            detail="Limit reached: a user may hold " + str(MAX_ACTIVE_RESERVATIONS)
                            + " upcoming reservation at a time")

    # Rule 3: Verify future time, open hours, cuisine availability, and free seats
    date_text = body.visit_date.isoformat()
    check_visit_rules(restaurant, date_text, body.visit_time, body.members,
                      body.cuisine_preference, current)

    # Snapshot cost_per_person so future menu price updates don't alter existing bookings
    reservation = {"id": next_id(reservations), "user_id": body.user_id,
                   "restaurant_id": body.restaurant_id, "visit_date": date_text,
                   "visit_time": body.visit_time, "members": body.members,
                   "cuisine_preference": body.cuisine_preference,
                   "cost_per_person": restaurant["avg_cost"],
                   "estimated_cost": restaurant["avg_cost"] * body.members}
    reservations.append(reservation)
    save_data(RESERVATIONS_FILE, reservations)
    return reservation


@app.patch("/reservations/{reservation_id}", response_model=ReservationOut, tags=["reservations"],
           summary="Change the time, members or cuisine of your reservation (user)")
def update_reservation(reservation_id: int, body: ReservationUpdate, user_id: int,
                       now: datetime | None = None, x_role: str | None = Header(default=None)):
    """Modify date, time, party size, or cuisine if more than 60 minutes before visit."""
    check_role(x_role, ["user"])
    reservation = find_reservation(reservation_id)
    check_own_reservation(reservation, user_id)
    current = pick_now(now)
    check_not_too_late(reservation, current)

    changes = body.model_dump(exclude_none=True)
    date_text = changes["visit_date"].isoformat() if "visit_date" in changes else reservation["visit_date"]
    time_text = changes.get("visit_time", reservation["visit_time"])
    members = changes.get("members", reservation["members"])
    cuisine = changes.get("cuisine_preference", reservation["cuisine_preference"])

    restaurant = find_restaurant(reservation["restaurant_id"])
    # Re-validate all visit rules while excluding this reservation's own current seats
    check_visit_rules(restaurant, date_text, time_text, members, cuisine, current,
                      skip_id=reservation_id)

    reservation["visit_date"] = date_text
    reservation["visit_time"] = time_text
    reservation["members"] = members
    reservation["cuisine_preference"] = cuisine
    reservation["estimated_cost"] = reservation["cost_per_person"] * members
    save_data(RESERVATIONS_FILE, reservations)
    return reservation


@app.delete("/reservations/{reservation_id}", status_code=204, tags=["reservations"],
            summary="Cancel your reservation (user)")
def cancel_reservation(reservation_id: int, user_id: int, now: datetime | None = None,
                       x_role: str | None = Header(default=None)):
    """Cancel an upcoming reservation (if >60 mins away) and increment the user's cancellation counter."""
    check_role(x_role, ["user"])
    reservation = find_reservation(reservation_id)
    check_own_reservation(reservation, user_id)
    check_not_too_late(reservation, pick_now(now))

    reservations.remove(reservation)
    user = find_user(user_id)
    user["cancellations"] = user["cancellations"] + 1
    save_data(RESERVATIONS_FILE, reservations)
    save_data(USERS_FILE, users)


@app.get("/users/{user_id}/reservations", response_model=list[ReservationOut], tags=["reservations"],
         summary="Reservations of one user, optional ?status=upcoming or past (user)")
def user_reservations(user_id: int, status: Literal["upcoming", "past"] | None = None,
                      now: datetime | None = None, x_role: str | None = Header(default=None)):
    """List all reservations for `user_id`, optionally filtered by 'upcoming' or 'past'."""
    check_role(x_role, ["user"])
    find_user(user_id)
    current = pick_now(now)
    result = []
    for reservation in reservations:
        if reservation["user_id"] != user_id:
            continue
        upcoming = is_upcoming(reservation, current)
        if status == "upcoming" and not upcoming:
            continue
        if status == "past" and upcoming:
            continue
        result.append(reservation)
    return result


@app.get("/reservations/{reservation_id}/summary", tags=["reservations"],
         summary="Booking summary: restaurant, time, members, cost (user or owner)")
def reservation_summary(reservation_id: int, now: datetime | None = None,
                        x_role: str | None = Header(default=None)):
    """Return a human-readable summary of a booking including restaurant name and upcoming/past state."""
    check_role(x_role, ["user", "owner"])
    reservation = find_reservation(reservation_id)
    restaurant = find_restaurant(reservation["restaurant_id"])
    state = "upcoming" if is_upcoming(reservation, pick_now(now)) else "past"
    return {"reservation_id": reservation["id"], "restaurant_name": restaurant["name"],
            "visit_date": reservation["visit_date"], "visit_time": reservation["visit_time"],
            "members": reservation["members"], "cuisine_preference": reservation["cuisine_preference"],
            "cost_per_person": reservation["cost_per_person"],
            "estimated_cost": reservation["estimated_cost"], "state": state}


# ---------- report ----------
@app.get("/stats", tags=["owners"], summary="Booking report of your restaurants (owner)")
def stats(owner_id: int, now: datetime | None = None, x_role: str | None = Header(default=None)):
    """Aggregate bookings, guests, expected revenue, bookmarks, and top venue for `owner_id`."""
    check_role(x_role, ["owner"])
    find_owner(owner_id)
    current = pick_now(now)

    # Initialize per-restaurant counters for every venue belonging to this owner
    per_restaurant = {}
    for restaurant in restaurants:
        if restaurant["owner_id"] == owner_id:
            per_restaurant[restaurant["id"]] = {"restaurant_id": restaurant["id"],
                                                "name": restaurant["name"], "reservations": 0,
                                                "guests": 0, "expected_revenue": 0}

    total = 0
    upcoming = 0
    guests = 0
    revenue = 0
    for reservation in reservations:
        numbers = per_restaurant.get(reservation["restaurant_id"])
        if numbers is None:
            continue  # Skip reservations belonging to other owners' restaurants
        total = total + 1
        guests = guests + reservation["members"]
        revenue = revenue + reservation["estimated_cost"]
        numbers["reservations"] = numbers["reservations"] + 1
        numbers["guests"] = numbers["guests"] + reservation["members"]
        numbers["expected_revenue"] = numbers["expected_revenue"] + reservation["estimated_cost"]
        if is_upcoming(reservation, current):
            upcoming = upcoming + 1

    saved = sum(1 for b in bookmarks if b["restaurant_id"] in per_restaurant)

    # Determine most booked restaurant (lowest restaurant_id wins ties)
    most_booked = None
    best_count = 0
    for restaurant_id in sorted(per_restaurant):
        if per_restaurant[restaurant_id]["reservations"] > best_count:
            best_count = per_restaurant[restaurant_id]["reservations"]
            most_booked = restaurant_id

    average_party = round(guests / total, 1) if total > 0 else 0

    return {
        "restaurants": len(per_restaurant),
        "total_reservations": total,
        "upcoming_reservations": upcoming,
        "total_guests": guests,
        "average_party_size": average_party,
        "expected_revenue": revenue,
        "total_bookmarks": saved,
        "most_booked_restaurant_id": most_booked,
        "per_restaurant": list(per_restaurant.values()),
    }