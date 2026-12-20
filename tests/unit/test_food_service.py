import pytest

from conftest import FakeMongoClient, SAMPLE_FOODS, load_service_module


food_module = load_service_module("food-service", "food_service_app")


@pytest.fixture
def food_client():
    fake_mongo = FakeMongoClient(fail=False)
    app = food_module.create_app(mongo_client=fake_mongo, db=fake_mongo.db)
    app.config["TESTING"] = True
    return app.test_client(), fake_mongo.db["foods"]


@pytest.fixture
def failing_food_client():
    fake_mongo = FakeMongoClient(fail=True)
    app = food_module.create_app(mongo_client=fake_mongo, db=fake_mongo.db)
    app.config["TESTING"] = True
    return app.test_client()


def test_health_ok(food_client):
    client, _ = food_client
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "food-service"
    assert data["db"] == "connected"


def test_health_db_down(failing_food_client):
    resp = failing_food_client.get("/health")
    assert resp.status_code == 503
    data = resp.get_json()
    assert data["status"] == "error"
    assert data["service"] == "food-service"


def test_food_crud_lifecycle(food_client):
    client, _ = food_client

    # Initially empty
    resp = client.get("/foods")
    assert resp.status_code == 200
    assert resp.get_json() == []

    # Create
    chicken = SAMPLE_FOODS[0]
    create_resp = client.post("/foods", json=chicken)
    assert create_resp.status_code == 201
    created_data = create_resp.get_json()
    assert created_data["status"] == "success"
    assert created_data["food"]["name"] == "Chicken Breast"

    # Read all
    list_resp = client.get("/foods")
    assert list_resp.status_code == 200
    assert len(list_resp.get_json()) == 1

    # Read single
    single_resp = client.get("/foods/Chicken%20Breast")
    assert single_resp.status_code == 200
    assert single_resp.get_json()["protein"] == 31.0

    # Update
    update_resp = client.put(
        "/foods/Chicken%20Breast", json={"price": 3.0, "protein": 32.0}
    )
    assert update_resp.status_code == 200
    updated = update_resp.get_json()["food"]
    assert updated["price"] == 3.0
    assert updated["protein"] == 32.0

    # Delete
    delete_resp = client.delete("/foods/Chicken%20Breast")
    assert delete_resp.status_code == 200
    assert delete_resp.get_json()["deleted_count"] == 1

    # Confirm deleted
    missing_resp = client.get("/foods/Chicken%20Breast")
    assert missing_resp.status_code == 404


def test_add_food_duplicate_returns_409(food_client):
    client, _ = food_client
    assert client.post("/foods", json=SAMPLE_FOODS[0]).status_code == 201
    dup = client.post("/foods", json=SAMPLE_FOODS[0])
    assert dup.status_code == 409
    assert "already exists" in dup.get_json()["error"]


def test_add_food_validation_errors(food_client):
    client, _ = food_client

    # Missing field
    resp = client.post("/foods", json={"name": "Apple"})
    assert resp.status_code == 400

    # Negative value
    bad_food = dict(SAMPLE_FOODS[0], price=-1.5)
    resp = client.post("/foods", json=bad_food)
    assert resp.status_code == 400

    # Non-numeric value
    bad_type = dict(SAMPLE_FOODS[0], calories="abc")
    resp = client.post("/foods", json=bad_type)
    assert resp.status_code == 400


def test_update_nonexistent_food_returns_404(food_client):
    client, _ = food_client
    resp = client.put("/foods/UnknownFood", json={"price": 5.0})
    assert resp.status_code == 404


def test_database_error_returns_503(failing_food_client):
    assert failing_food_client.get("/foods").status_code == 503
    assert failing_food_client.post("/foods", json=SAMPLE_FOODS[0]).status_code == 503
    assert failing_food_client.delete("/foods/Eggs").status_code == 503
