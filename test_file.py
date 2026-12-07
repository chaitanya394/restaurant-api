"""
test_file.py  -  runs the whole test checklist against a RUNNING Restaurant API
================================================================================
You do NOT need to understand every line of this file. It does by machine what
the checklist asks you to do by hand in /docs: send a request, and compare the
status code (and sometimes the reply) with what we expect.

HOW TO USE IT
    1. Stop the server, delete owners.json, users.json, restaurants.json,
       bookmarks.json and reservations.json (the script needs a CLEAN start),
       then start the server again:
            uvicorn main:app
    2. In a second terminal (once):   pip install -r requirements.txt
    3. Run:                           python test_file.py
       To test a server on another port:  python test_file.py http://127.0.0.1:8010
    4. Every line says PASS or FAIL. To run it again, repeat from step 1.

The restart test cannot be automated here. Do it by hand at the end:
stop the server, start it again, and call GET /restaurants and GET /users/2/reservations.
"""
import sys
from datetime import date, timedelta

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OWNER = {"X-Role": "owner"}
USER = {"X-Role": "user"}

passed = 0
failed = 0


def check(name, response, expected_status, test=None):
    """Compare the status code, and (if `test` is given) the reply body."""
    global passed, failed
    ok = response.status_code == expected_status
    if ok and test is not None:
        ok = test(response.json())
    if ok:
        passed = passed + 1
        print("PASS  " + name)
    else:
        failed = failed + 1
        print("FAIL  " + name + "   (got " + str(response.status_code) +
              ", expected " + str(expected_status) + ")   " + response.text[:150])


def get(path, headers=None):
    return requests.get(BASE + path, headers=headers)


def post(path, body=None, headers=None):
    return requests.post(BASE + path, json=body, headers=headers)


def patch(path, body, headers=None):
    return requests.patch(BASE + path, json=body, headers=headers)


def delete(path, headers=None):
    return requests.delete(BASE + path, headers=headers)


today = date.today()
day1 = (today + timedelta(days=1)).isoformat()
day2 = (today + timedelta(days=2)).isoformat()
day3 = (today + timedelta(days=3)).isoformat()
day4 = (today + timedelta(days=4)).isoformat()

# ---------------------------------------------------------------- clean start?
try:
    start_restaurants = get("/restaurants?limit=100").json()
    start_bookmarks = get("/users/1/bookmarks", USER).json()
    start_reservations = get("/users/1/reservations", USER).json()
except requests.exceptions.ConnectionError:
    print("Cannot reach the server at " + BASE + ". Is it running?")
    sys.exit(1)
if len(start_restaurants) != 50 or len(start_bookmarks) != 0 or len(start_reservations) != 0:
    print("The data is not a clean start. Stop the server, delete owners.json,")
    print("users.json, restaurants.json, bookmarks.json and reservations.json,")
    print("start the server again, then re-run.")
    sys.exit(1)

print("\n--- 1. Health and browsing restaurants (no role needed) ---")
check("GET /health", get("/health"), 200)
check("GET /restaurants default limit is 10", get("/restaurants"), 200, lambda d: len(d) == 10)
check("GET /restaurants?limit=100 lists all 50 starter restaurants", get("/restaurants?limit=100"), 200,
      lambda d: len(d) == 50)
check("GET /restaurants/1 returns Aahaar Veg", get("/restaurants/1"), 200,
      lambda d: d["name"] == "Aahaar Veg" and d["seating_capacity"] == 45)
check("GET /restaurants?food_type=Pure%20Veg&max_cost=150 filters properly",
      get("/restaurants?food_type=Pure%20Veg&max_cost=150"), 200,
      lambda d: len(d) == 4 and all(r["food_type"] == "Pure Veg" and r["avg_cost"] <= 150 for r in d))
check("GET /restaurants?cuisine=sushi finds East - The Oterra",
      get("/restaurants?cuisine=sushi"), 200, lambda d: len(d) == 1 and d[0]["id"] == 25)
check("GET /restaurants?sort_by=rating&limit=1 returns highest rated (4.8)",
      get("/restaurants?sort_by=rating&limit=1"), 200, lambda d: d[0]["id"] == 41 and d[0]["rating"] == 4.8)
check("GET /restaurants/999 unknown restaurant -> 404", get("/restaurants/999"), 404)

print("\n--- 2. Sign-up, login and home ---")
new_user = {"role": "user", "name": "Riya Verma", "email": "riya@example.com", "phone": "+91 98765 55555"}
check("POST /signup new user -> 201", post("/signup", new_user), 201,
      lambda d: d["id"] == 11 and d["role"] == "user")
check("POST /signup duplicate user email (any case) -> 409",
      post("/signup", {"role": "user", "name": "Riya V", "email": "RIYA@example.com"}), 409)
check("POST /signup duplicate phone -> 409",
      post("/signup", {"role": "user", "name": "Other", "email": "other@example.com", "phone": "+91 98765 55555"}), 409)
check("POST /signup same email allowed for owner role -> 201",
      post("/signup", {"role": "owner", "name": "Riya Owner", "email": "riya@example.com"}), 201,
      lambda d: d["id"] == 6 and d["role"] == "owner")
check("POST /signup bad email -> 422",
      post("/signup", {"role": "user", "name": "Bad Email", "email": "not-an-email"}), 422)
check("GET /login without role -> 401", get("/login?email=riya@example.com"), 401)
check("GET /login with invalid role -> 401", get("/login?email=riya@example.com", {"X-Role": "admin"}), 401)
check("GET /login as user -> 200", get("/login?email=riya@example.com", USER), 200, lambda d: d["id"] == 11)
check("GET /login unknown email -> 404", get("/login?email=nobody@example.com", USER), 404)
check("GET /home for user 1 -> 200", get("/home?person_id=1", USER), 200,
      lambda d: d["role"] == "user" and len(d["top_rated"]) == 5)
check("GET /home for owner 1 -> 200", get("/home?person_id=1", OWNER), 200,
      lambda d: d["role"] == "owner" and len(d["restaurants"]) == 10)

print("\n--- 3. Roles and adding a restaurant ---")
new_rest = {
    "owner_id": 1, "name": "Spice Route Bistro", "distance_km": 0.9, "avg_cost": 400,
    "food_type": "Veg & Non-Veg", "cuisines": "North Indian, Mughlai",
    "timings": "11:00 AM - 11:00 PM", "seating_capacity": 50
}
check("POST /restaurants without role -> 401", post("/restaurants", new_rest), 401)
check("POST /restaurants as user -> 403", post("/restaurants", new_rest, USER), 403)
check("POST /restaurants as owner -> 201", post("/restaurants", new_rest, OWNER), 201,
      lambda d: d["id"] == 51 and d["rating"] == 0 and d["review_count"] == 0)
check("POST /restaurants duplicate name -> 409", post("/restaurants", new_rest, OWNER), 409)
check("POST /restaurants unknown owner -> 404",
      post("/restaurants", dict(new_rest, owner_id=99, name="Ghost Cafe"), OWNER), 404)

print("\n--- 4. Validation (422) ---")
check("avg_cost 0 -> 422", post("/restaurants", dict(new_rest, name="Bad1", avg_cost=0), OWNER), 422)
check("invalid timings format -> 422",
      post("/restaurants", dict(new_rest, name="Bad2", timings="9am to 10pm"), OWNER), 422)
check("seating_capacity 0 -> 422",
      post("/restaurants", dict(new_rest, name="Bad3", seating_capacity=0), OWNER), 422)

print("\n--- 5. Changing a restaurant (PATCH) ---")
check("PATCH avg_cost as owner 1 -> 200", patch("/restaurants/51?owner_id=1", {"avg_cost": 450}, OWNER), 200,
      lambda d: d["avg_cost"] == 450)
check("PATCH as wrong owner (owner 2) -> 403", patch("/restaurants/51?owner_id=2", {"avg_cost": 500}, OWNER), 403)
check("PATCH as user -> 403", patch("/restaurants/51?owner_id=1", {"avg_cost": 500}, USER), 403)
check("PATCH duplicate restaurant name -> 409", patch("/restaurants/51?owner_id=1", {"name": "Aahaar Veg"}, OWNER), 409)
check("PATCH unknown restaurant -> 404", patch("/restaurants/999?owner_id=1", {"avg_cost": 500}, OWNER), 404)

print("\n--- 6. Bookmarks ---")
check("POST /bookmarks as owner -> 403", post("/bookmarks", {"user_id": 1, "restaurant_id": 1}, OWNER), 403)
check("POST /bookmarks user 1 bookmarks restaurant 1 -> 201",
      post("/bookmarks", {"user_id": 1, "restaurant_id": 1}, USER), 201,
      lambda d: d["id"] == 1 and d["restaurant_name"] == "Aahaar Veg")
check("POST /bookmarks duplicate -> 409", post("/bookmarks", {"user_id": 1, "restaurant_id": 1}, USER), 409)
check("POST /bookmarks unknown restaurant -> 404", post("/bookmarks", {"user_id": 1, "restaurant_id": 999}, USER), 404)
check("GET /users/1/bookmarks -> 200", get("/users/1/bookmarks", USER), 200, lambda d: len(d) == 1)
check("DELETE /bookmarks/1 by wrong user (user 2) -> 403", delete("/bookmarks/1?user_id=2", USER), 403)
check("DELETE /bookmarks/1 by user 1 -> 204", delete("/bookmarks/1?user_id=1", USER), 204)

print("\n--- 7. Reservations: happy path and rules ---")
now_start = today.isoformat() + "T10:00"
booking1 = {
    "user_id": 1, "restaurant_id": 1, "visit_date": day1,
    "visit_time": "19:30", "members": 4, "cuisine_preference": "South Indian"
}
check("POST /reservations without role -> 401", post("/reservations?now=" + now_start, booking1), 401)
check("POST /reservations as owner -> 403", post("/reservations?now=" + now_start, booking1, OWNER), 403)
check("POST /reservations past time -> 400",
      post("/reservations?now=" + day1 + "T20:00", booking1, USER), 400)
check("POST /reservations when restaurant closed -> 409",
      post("/reservations?now=" + now_start, dict(booking1, restaurant_id=2, visit_time="10:00"), USER), 409)
check("POST /reservations unsupported cuisine -> 409",
      post("/reservations?now=" + now_start, dict(booking1, cuisine_preference="Sushi"), USER), 409)
check("POST /reservations exceeding capacity -> 409",
      post("/reservations?now=" + now_start, dict(booking1, restaurant_id=21, members=20), USER), 409)

check("POST /reservations valid booking for user 1 -> 201",
      post("/reservations?now=" + now_start, booking1, USER), 201,
      lambda d: d["id"] == 1 and d["cost_per_person"] == 175 and d["estimated_cost"] == 700)

check("POST /reservations second active booking for user 1 -> 409 (limit 1)",
      post("/reservations?now=" + now_start, dict(booking1, visit_date=day2), USER), 409)

# Restaurant 21 has capacity 15; user 2 books 12 seats at 19:00, user 3 tries 5 seats at 19:45 (within 90-min slot)
check("user 2 books 12 seats at restaurant 21 (capacity 15) -> 201",
      post("/reservations?now=" + now_start, {
          "user_id": 2, "restaurant_id": 21, "visit_date": day1,
          "visit_time": "19:00", "members": 12, "cuisine_preference": "any"
      }, USER), 201)
check("user 3 tries 5 seats 45 mins later (90-min overlap, only 3 free) -> 409",
      post("/reservations?now=" + now_start, {
          "user_id": 3, "restaurant_id": 21, "visit_date": day1,
          "visit_time": "19:45", "members": 5, "cuisine_preference": "any"
      }, USER), 409)

print("\n--- 8. Changing and viewing reservations ---")
check("PATCH reservation 1 by wrong user (user 2) -> 403",
      patch("/reservations/1?user_id=2&now=" + now_start, {"members": 2}, USER), 403)
check("PATCH reservation 1 within 60 mins of visit -> 409",
      patch("/reservations/1?user_id=1&now=" + day1 + "T18:45", {"members": 2}, USER), 409)
check("PATCH reservation 1 members to 2 -> 200",
      patch("/reservations/1?user_id=1&now=" + now_start, {"members": 2}, USER), 200,
      lambda d: d["members"] == 2 and d["estimated_cost"] == 350)
check("GET /reservations/1/summary as owner -> 200",
      get("/reservations/1/summary?now=" + now_start, OWNER), 200,
      lambda d: d["restaurant_name"] == "Aahaar Veg" and d["state"] == "upcoming")
check("GET /owners/1/restaurants -> 200", get("/owners/1/restaurants", OWNER), 200, lambda d: len(d) == 11)
check("GET /restaurants/1/reservations as owner 1 -> 200",
      get("/restaurants/1/reservations?owner_id=1", OWNER), 200, lambda d: len(d) == 1)
check("GET /restaurants/1/reservations as wrong owner 2 -> 403",
      get("/restaurants/1/reservations?owner_id=2", OWNER), 403)

print("\n--- 9. Deletion protection while active reservations exist ---")
check("DELETE restaurant 1 while upcoming reservation exists -> 409",
      delete("/restaurants/1?owner_id=1&now=" + now_start, OWNER), 409)
check("DELETE user 1 while upcoming reservation exists -> 409",
      delete("/users/1?now=" + now_start, USER), 409)

print("\n--- 10. Cancelling and the 3-cancellation block rule ---")
check("DELETE reservation 1 within 60 mins -> 409",
      delete("/reservations/1?user_id=1&now=" + day1 + "T19:00", USER), 409)
check("DELETE reservation 1 in time -> 204 (cancellation #1)",
      delete("/reservations/1?user_id=1&now=" + now_start, USER), 204)

# User 1 books & cancels 2 more times to reach 3 cancellations
r2 = post("/reservations?now=" + now_start, dict(booking1, visit_date=day2), USER)
check("booking #2 for user 1 -> 201", r2, 201)
check("cancellation #2 for user 1 -> 204",
      delete(f"/reservations/{r2.json()['id']}?user_id=1&now=" + now_start, USER), 204)

r3 = post("/reservations?now=" + now_start, dict(booking1, visit_date=day3), USER)
check("booking #3 for user 1 -> 201", r3, 201)
check("cancellation #3 for user 1 -> 204",
      delete(f"/reservations/{r3.json()['id']}?user_id=1&now=" + now_start, USER), 204)

check("user 1 now has 3 cancellations", get("/users/1", USER), 200, lambda d: d["cancellations"] == 3)
check("user 1 blocked from 4th booking -> 409",
      post("/reservations?now=" + now_start, dict(booking1, visit_date=day4), USER), 409)

print("\n--- 11. Owner stats report ---")
check("GET /stats as user -> 403", get("/stats?owner_id=1", USER), 403)
check("GET /stats for owner 3 (has user 2's active booking at restaurant 21) -> 200",
      get("/stats?owner_id=3&now=" + now_start, OWNER), 200,
      lambda d: d["total_reservations"] == 1 and d["upcoming_reservations"] == 1
      and d["total_guests"] == 12 and d["expected_revenue"] == 1500
      and d["most_booked_restaurant_id"] == 21)

print("\n--- 12. Deleting when allowed ---")
check("DELETE restaurant 51 (no upcoming reservations) -> 204",
      delete("/restaurants/51?owner_id=1&now=" + now_start, OWNER), 204)
check("restaurant 51 is gone -> 404", get("/restaurants/51"), 404)
check("DELETE user 11 (new signup with no active reservations) -> 204",
      delete("/users/11?now=" + now_start, USER), 204)
check("user 11 is gone -> 404", get("/users/11", USER), 404)

print("\nPassed: " + str(passed) + "   Failed: " + str(failed))
print("Now do the restart test by hand: stop the server, start it, call GET /restaurants and GET /users/2/reservations.")
sys.exit(1 if failed > 0 else 0)