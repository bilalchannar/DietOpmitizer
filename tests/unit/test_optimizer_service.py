import requests
import pytest

from conftest import SAMPLE_FOODS, load_service_module


optimizer_module = load_service_module("optimizer-service", "optimizer_service_app")


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeHttpClient:
    def __init__(
        self,
        foods_response=None,
        history_response=None,
        food_exc=None,
        history_exc=None,
    ):
        self.foods_response = foods_response or FakeResponse(200, SAMPLE_FOODS)
        self.history_response = history_response or FakeResponse(201, {"status": "saved"})
        self.food_exc = food_exc
        self.history_exc = history_exc
        self.get_calls = []
        self.post_calls = []

    def get(self, url, timeout=None):
        self.get_calls.append((url, timeout))
        if self.food_exc:
            raise self.food_exc
        return self.foods_response

    def post(self, url, json=None, timeout=None):
        self.post_calls.append((url, json, timeout))
        if self.history_exc:
            raise self.history_exc
        return self.history_response


VALID_REQUEST = {
    "targets": {"calories": 1500, "protein": 90, "carbs": 150, "fat": 50},
    "budget": 20,
    "population_size": 20,
    "generations": 20,
    "tolerance": 0.35,
    "seed": 42,
}


def test_health_ok():
    app = optimizer_module.create_app(
        food_service_url="http://food-service:5001",
        history_service_url="http://history-service:5003",
        http_client=FakeHttpClient(),
    )
    client = app.test_client()
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "optimizer-service"


def test_optimize_ga_communicates_with_food_and_history():
    http = FakeHttpClient()
    app = optimizer_module.create_app(
        food_service_url="http://food-service:5001",
        history_service_url="http://history-service:5003",
        http_client=http,
    )
    client = app.test_client()

    payload = dict(VALID_REQUEST, technique="ga")
    resp = client.post("/optimize", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["technique"] == "Genetic Algorithm"
    assert isinstance(data["diet"], list) and len(data["diet"]) > 0
    assert data["cost"] <= payload["budget"]
    assert data["score"] > 0

    # Verify inter-service HTTP calls
    assert len(http.get_calls) == 1
    assert http.get_calls[0][0] == "http://food-service:5001/foods"
    assert len(http.post_calls) == 1
    assert http.post_calls[0][0] == "http://history-service:5003/results"
    assert http.post_calls[0][1]["technique"] == "Genetic Algorithm"


def test_optimize_csp():
    http = FakeHttpClient()
    app = optimizer_module.create_app(http_client=http)
    client = app.test_client()

    payload = dict(VALID_REQUEST, technique="csp")
    resp = client.post("/optimize", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["technique"] == "CSP"
    assert isinstance(data["diet"], list)
    assert len(http.post_calls) == 1


def test_optimize_both():
    http = FakeHttpClient()
    app = optimizer_module.create_app(http_client=http)
    client = app.test_client()

    payload = dict(VALID_REQUEST, technique="both")
    resp = client.post("/optimize", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["technique"] == "both"
    assert "ga" in data and "csp" in data
    assert len(http.post_calls) == 1
    assert "ga_result" in http.post_calls[0][1]
    assert "csp_result" in http.post_calls[0][1]


def test_optimize_food_service_unavailable_returns_503():
    http = FakeHttpClient(
        food_exc=requests.ConnectionError("Cannot connect to food-service")
    )
    app = optimizer_module.create_app(http_client=http)
    client = app.test_client()

    resp = client.post("/optimize", json=dict(VALID_REQUEST, technique="ga"))
    assert resp.status_code == 503
    assert "Food Service is unavailable" in resp.get_json()["error"]


def test_optimize_history_service_unavailable_returns_503():
    http = FakeHttpClient(
        history_exc=requests.ConnectionError("Cannot connect to history-service")
    )
    app = optimizer_module.create_app(http_client=http)
    client = app.test_client()

    resp = client.post("/optimize", json=dict(VALID_REQUEST, technique="ga"))
    assert resp.status_code == 503
    assert "History Service is unavailable" in resp.get_json()["error"]


def test_optimize_empty_food_db_returns_400():
    http = FakeHttpClient(foods_response=FakeResponse(200, []))
    app = optimizer_module.create_app(http_client=http)
    client = app.test_client()

    resp = client.post("/optimize", json=dict(VALID_REQUEST, technique="ga"))
    assert resp.status_code == 400
    assert "Food database is empty" in resp.get_json()["error"]


def test_optimize_validation_errors():
    app = optimizer_module.create_app(http_client=FakeHttpClient())
    client = app.test_client()

    # Invalid technique
    assert client.post("/optimize", json=dict(VALID_REQUEST, technique="invalid")).status_code == 400
    # Missing targets
    assert client.post("/optimize", json={"technique": "ga", "budget": 10}).status_code == 400
    # Negative budget
    assert client.post("/optimize", json=dict(VALID_REQUEST, budget=-5)).status_code == 400
    # Invalid GA params
    assert client.post("/optimize", json=dict(VALID_REQUEST, population_size=0)).status_code == 400
