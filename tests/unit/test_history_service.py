import pytest

from conftest import FakeMongoClient, load_service_module


history_module = load_service_module("history-service", "history_service_app")


@pytest.fixture
def history_client():
    fake_mongo = FakeMongoClient(fail=False)
    app = history_module.create_app(mongo_client=fake_mongo, db=fake_mongo.db)
    app.config["TESTING"] = True
    return app.test_client(), fake_mongo.db["results"]


@pytest.fixture
def failing_history_client():
    fake_mongo = FakeMongoClient(fail=True)
    app = history_module.create_app(mongo_client=fake_mongo, db=fake_mongo.db)
    app.config["TESTING"] = True
    return app.test_client()


def test_health_ok(history_client):
    client, _ = history_client
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "history-service"
    assert data["db"] == "connected"


def test_health_db_down(failing_history_client):
    resp = failing_history_client.get("/health")
    assert resp.status_code == 503
    assert resp.get_json()["status"] == "error"


def test_save_and_get_single_result(history_client):
    client, _ = history_client

    record = {
        "inputs": {
            "targets": {"calories": 2000, "protein": 120, "carbs": 220, "fat": 65},
            "budget": 20.0,
            "technique": "Genetic Algorithm",
        },
        "diet": [{"food": "Chicken Breast", "qty": 2}],
        "score": 88.5,
        "totals": {"calories": 1950, "protein": 118, "carbs": 215, "fat": 62},
        "cost": 12.5,
        "technique": "Genetic Algorithm",
    }

    post_resp = client.post("/results", json=record)
    assert post_resp.status_code == 201
    saved = post_resp.get_json()
    assert saved["score"] == 88.5
    assert "created_at" in saved

    get_resp = client.get("/results")
    assert get_resp.status_code == 200
    items = get_resp.get_json()
    assert len(items) == 1
    assert items[0]["technique"] == "Genetic Algorithm"
    assert "_id" not in items[0]


def test_save_combined_result(history_client):
    client, _ = history_client
    combined = {
        "inputs": {"technique": "both", "budget": 25.0},
        "ga_result": {"diet": [{"food": "Oats", "qty": 2}], "score": 82.0, "cost": 10.0},
        "csp_result": {"diet": [{"food": "Eggs", "qty": 3}], "score": 85.0, "cost": 11.0},
    }
    resp = client.post("/results", json=combined)
    assert resp.status_code == 201
    assert len(client.get("/results").get_json()) == 1


def test_save_invalid_payload_returns_400(history_client):
    client, _ = history_client
    assert client.post("/results", json={}).status_code == 400
    assert client.post("/results", json={"foo": "bar"}).status_code == 400


def test_database_error_returns_503(failing_history_client):
    assert failing_history_client.get("/results").status_code == 503
    valid = {"diet": [], "technique": "CSP", "score": 0.0}
    assert failing_history_client.post("/results", json=valid).status_code == 503
