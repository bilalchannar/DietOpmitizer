import os
from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient


REQUIRED_FIELDS = ("name", "calories", "protein", "carbs", "fat", "price")
NUMERIC_FIELDS = ("calories", "protein", "carbs", "fat", "price")


def _parse_cors_origins():
    raw = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost,http://127.0.0.1,http://localhost:80,http://localhost:8080",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app(mongo_client=None, db=None):
    app = Flask(__name__)
    CORS(app, origins=_parse_cors_origins())

    if db is None:
        mongo_uri = os.environ.get("MONGO_URI", "mongodb://mongo:27017/")
        db_name = os.environ.get("MONGO_DB_NAME", "diet_optimizer")
        timeout_ms = int(os.environ.get("MONGO_TIMEOUT_MS", "5000"))
        mongo_client = mongo_client or MongoClient(
            mongo_uri, serverSelectionTimeoutMS=timeout_ms
        )
        db = mongo_client[db_name]

    collection_name = os.environ.get("FOODS_COLLECTION", "foods")
    foods_col = db[collection_name]

    app.config["MONGO_CLIENT"] = mongo_client
    app.config["DB"] = db

    @app.route("/health", methods=["GET"])
    def health():
        try:
            if mongo_client is not None:
                mongo_client.admin.command("ping")
            else:
                foods_col.find_one({}, {"_id": 1})
            return jsonify(
                {"status": "ok", "service": "food-service", "db": "connected"}
            ), 200
        except Exception as exc:
            return (
                jsonify(
                    {
                        "status": "error",
                        "service": "food-service",
                        "db": str(exc),
                    }
                ),
                503,
            )

    @app.route("/foods", methods=["GET"])
    def get_foods():
        try:
            foods = list(foods_col.find({}, {"_id": 0}))
            return jsonify(foods), 200
        except Exception as exc:
            return jsonify({"error": f"Database error: {exc}"}), 503

    @app.route("/foods/<name>", methods=["GET"])
    def get_food(name):
        try:
            food = foods_col.find_one({"name": name}, {"_id": 0})
            if not food:
                return jsonify({"error": f"Food '{name}' not found."}), 404
            return jsonify(food), 200
        except Exception as exc:
            return jsonify({"error": f"Database error: {exc}"}), 503

    @app.route("/foods", methods=["POST"])
    def add_food():
        payload = request.get_json(silent=True) or {}

        for field in REQUIRED_FIELDS:
            if field not in payload:
                return jsonify({"error": f"Missing field: {field}"}), 400

        try:
            food_doc = {
                "name": str(payload["name"]).strip(),
                "calories": float(payload["calories"]),
                "protein": float(payload["protein"]),
                "carbs": float(payload["carbs"]),
                "fat": float(payload["fat"]),
                "price": float(payload["price"]),
            }
        except (ValueError, TypeError):
            return (
                jsonify(
                    {
                        "error": "Invalid field types; numeric fields must be numbers."
                    }
                ),
                400,
            )

        if not food_doc["name"]:
            return jsonify({"error": "Food name cannot be empty."}), 400

        if any(food_doc[field] < 0 for field in NUMERIC_FIELDS):
            return (
                jsonify({"error": "Numeric fields must be non-negative."}),
                400,
            )

        try:
            if foods_col.find_one({"name": food_doc["name"]}, {"_id": 1}):
                return (
                    jsonify(
                        {"error": f"Food '{food_doc['name']}' already exists."}
                    ),
                    409,
                )
            foods_col.insert_one(dict(food_doc))
        except Exception as exc:
            return jsonify({"error": f"Database error: {exc}"}), 503

        return (
            jsonify(
                {
                    "status": "success",
                    "message": f"'{food_doc['name']}' added successfully.",
                    "food": food_doc,
                }
            ),
            201,
        )

    @app.route("/foods/<name>", methods=["PUT"])
    def update_food(name):
        payload = request.get_json(silent=True) or {}
        if not payload:
            return jsonify({"error": "Request body cannot be empty."}), 400

        updates = {}
        if "name" in payload:
            new_name = str(payload["name"]).strip()
            if not new_name:
                return jsonify({"error": "Food name cannot be empty."}), 400
            updates["name"] = new_name

        for field in NUMERIC_FIELDS:
            if field in payload:
                try:
                    value = float(payload[field])
                except (ValueError, TypeError):
                    return (
                        jsonify(
                            {
                                "error": f"Invalid value for '{field}'; must be a number."
                            }
                        ),
                        400,
                    )
                if value < 0:
                    return (
                        jsonify(
                            {"error": "Numeric fields must be non-negative."}
                        ),
                        400,
                    )
                updates[field] = value

        if not updates:
            return jsonify({"error": "No valid fields provided for update."}), 400

        try:
            existing = foods_col.find_one({"name": name}, {"_id": 0})
            if not existing:
                return jsonify({"error": f"Food '{name}' not found."}), 404

            new_name = updates.get("name", name)
            if new_name != name and foods_col.find_one({"name": new_name}, {"_id": 1}):
                return (
                    jsonify({"error": f"Food '{new_name}' already exists."}),
                    409,
                )

            foods_col.update_one({"name": name}, {"$set": updates})
            updated = foods_col.find_one({"name": new_name}, {"_id": 0})
        except Exception as exc:
            return jsonify({"error": f"Database error: {exc}"}), 503

        return (
            jsonify(
                {
                    "status": "success",
                    "message": f"'{new_name}' updated successfully.",
                    "food": updated,
                }
            ),
            200,
        )

    @app.route("/foods/<name>", methods=["DELETE"])
    def delete_food(name):
        try:
            result = foods_col.delete_one({"name": name})
            return jsonify({"deleted_count": result.deleted_count}), 200
        except Exception as exc:
            return jsonify({"error": f"Database error: {exc}"}), 503

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5001"))
    app.run(host="0.0.0.0", port=port, debug=False)
