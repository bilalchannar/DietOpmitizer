import uuid
import requests
from locust import HttpUser, between, events, task


SEED_FOODS = [
    {
        "name": "Chicken Breast",
        "calories": 165.0,
        "protein": 31.0,
        "carbs": 0.0,
        "fat": 3.6,
        "price": 2.5,
    },
    {
        "name": "Brown Rice",
        "calories": 215.0,
        "protein": 5.0,
        "carbs": 45.0,
        "fat": 1.8,
        "price": 1.0,
    },
    {
        "name": "Oats",
        "calories": 300.0,
        "protein": 10.0,
        "carbs": 54.0,
        "fat": 5.0,
        "price": 0.8,
    },
    {
        "name": "Eggs",
        "calories": 155.0,
        "protein": 13.0,
        "carbs": 1.1,
        "fat": 11.0,
        "price": 1.2,
    },
    {
        "name": "Peanut Butter",
        "calories": 190.0,
        "protein": 8.0,
        "carbs": 6.0,
        "fat": 16.0,
        "price": 1.5,
    },
]


@events.test_start.add_listener
def seed_baseline_foods(environment, **_kwargs):
    """Idempotently seed 5 foods before load tests begin so /optimize always has data."""
    host = (environment.host or "http://localhost").rstrip("/")
    for food in SEED_FOODS:
        try:
            resp = requests.post(f"{host}/foods", json=food, timeout=5)
            # 201 Created or 409 Conflict (already exists) are both acceptable
            if resp.status_code not in (201, 409):
                print(
                    f"[seed] Warning: POST /foods for '{food['name']}' returned {resp.status_code}"
                )
        except requests.RequestException as exc:
            print(f"[seed] Error seeding '{food['name']}': {exc}")


class DietOptimizerUser(HttpUser):
    """Simulates realistic user workflows against the Diet Optimizer API Gateway."""

    wait_time = between(0.5, 2.0)

    # ── Health-check endpoints ────────────────────────────────────────────────
    @task(2)
    def check_health_endpoints(self):
        for path in ("/health", "/health/food", "/health/optimizer", "/health/history"):
            with self.client.get(path, name=f"GET {path}", catch_response=True) as resp:
                if resp.status_code != 200:
                    resp.failure(f"Unexpected status {resp.status_code}")
                    continue
                try:
                    data = resp.json()
                    if data.get("status") != "ok":
                        resp.failure(f"Unhealthy payload: {data}")
                except ValueError:
                    resp.failure("Non-JSON health response")

    # ── Food Service read endpoints ───────────────────────────────────────────
    @task(4)
    def list_foods(self):
        with self.client.get("/foods", name="GET /foods", catch_response=True) as resp:
            if resp.status_code != 200:
                resp.failure(f"Status {resp.status_code}")
                return
            try:
                foods = resp.json()
                if not isinstance(foods, list) or len(foods) == 0:
                    resp.failure("Expected non-empty food list")
            except ValueError:
                resp.failure("Invalid JSON from /foods")

    @task(2)
    def get_single_food(self):
        with self.client.get(
            "/foods/Chicken%20Breast",
            name="GET /foods/<name>",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"Status {resp.status_code}")
                return
            try:
                food = resp.json()
                if food.get("name") != "Chicken Breast":
                    resp.failure(f"Unexpected food payload: {food}")
            except ValueError:
                resp.failure("Invalid JSON from /foods/<name>")

    # ── Controlled Food CRUD lifecycle (create -> update -> delete) ───────────
    @task(1)
    def controlled_food_crud_cycle(self):
        temp_name = f"LoadTestFood_{uuid.uuid4().hex[:10]}"
        payload = {
            "name": temp_name,
            "calories": 220.0,
            "protein": 18.0,
            "carbs": 24.0,
            "fat": 6.0,
            "price": 1.75,
        }

        with self.client.post(
            "/foods", json=payload, name="POST /foods (controlled)", catch_response=True
        ) as create_resp:
            if create_resp.status_code != 201:
                create_resp.failure(f"Create failed: {create_resp.status_code}")
                return

        with self.client.put(
            f"/foods/{temp_name}",
            json={"price": 1.95},
            name="PUT /foods/<name> (controlled)",
            catch_response=True,
        ) as update_resp:
            if update_resp.status_code != 200:
                update_resp.failure(f"Update failed: {update_resp.status_code}")

        with self.client.delete(
            f"/foods/{temp_name}",
            name="DELETE /foods/<name> (cleanup)",
            catch_response=True,
        ) as del_resp:
            if del_resp.status_code != 200:
                del_resp.failure(f"Delete failed: {del_resp.status_code}")

    # ── Optimizer Service: Genetic Algorithm ──────────────────────────────────
    @task(3)
    def optimize_diet_ga(self):
        payload = {
            "targets": {
                "calories": 1600,
                "protein": 100,
                "carbs": 160,
                "fat": 55,
            },
            "budget": 20,
            "technique": "ga",
            "population_size": 25,
            "generations": 30,
            "seed": 42,
        }
        with self.client.post(
            "/optimize", json=payload, name="POST /optimize (ga)", catch_response=True
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"GA optimize failed: {resp.status_code} {resp.text[:120]}")
                return
            try:
                data = resp.json()
                if "diet" not in data or data.get("technique") != "Genetic Algorithm":
                    resp.failure(f"Unexpected GA response: {data}")
            except ValueError:
                resp.failure("Invalid JSON from /optimize (ga)")

    # ── Optimizer Service: Constraint Satisfaction Problem ────────────────────
    @task(2)
    def optimize_diet_csp(self):
        payload = {
            "targets": {
                "calories": 1600,
                "protein": 100,
                "carbs": 160,
                "fat": 55,
            },
            "budget": 20,
            "technique": "csp",
            "tolerance": 0.30,
        }
        with self.client.post(
            "/optimize", json=payload, name="POST /optimize (csp)", catch_response=True
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"CSP optimize failed: {resp.status_code} {resp.text[:120]}")
                return
            try:
                data = resp.json()
                if "diet" not in data or data.get("technique") != "CSP":
                    resp.failure(f"Unexpected CSP response: {data}")
            except ValueError:
                resp.failure("Invalid JSON from /optimize (csp)")

    # ── History Service read endpoint ─────────────────────────────────────────
    @task(3)
    def get_history_results(self):
        with self.client.get(
            "/results", name="GET /results", catch_response=True
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"Status {resp.status_code}")
                return
            try:
                results = resp.json()
                if not isinstance(results, list):
                    resp.failure("Expected JSON list from /results")
            except ValueError:
                resp.failure("Invalid JSON from /results")
