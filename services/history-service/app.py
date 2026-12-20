import os
from datetime import datetime, timezone
from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient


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

    collection_name = os.environ.get("RESULTS_COLLECTION", "results")
    results_col = db[collection_name]

    app.config["MONGO_CLIENT"] = mongo_client
    app.config["DB"] = db

    @app.route("/health", methods=["GET"])
    def health():
        try:
            if mongo_client is not None:
                mongo_client.admin.command("ping")
            else:
                results_col.find_one({}, {"_id": 1})
            return (
                jsonify(
                    {
                        "status": "ok",
                        "service": "history-service",
                        "db": "connected",
                    }
                ),
                200,
            )
        except Exception as exc:
            return (
                jsonify(
                    {
                        "status": "error",
                        "service": "history-service",
                        "db": str(exc),
                    }
                ),
                503,
            )

    @app.route("/results", methods=["GET"])
    def get_results():
        try:
            results = list(results_col.find({}, {"_id": 0}))
            return jsonify(results), 200
        except Exception as exc:
            return jsonify({"error": f"Database error: {exc}"}), 503

    @app.route("/results", methods=["POST"])
    def save_result():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not payload:
            return jsonify({"error": "Invalid or empty optimization result payload."}), 400

        is_combined = "ga_result" in payload and "csp_result" in payload
        is_single = "diet" in payload and "technique" in payload

        if not (is_combined or is_single):
            return (
                jsonify(
                    {
                        "error": (
                            "Result payload must include either ('diet' and 'technique') "
                            "or ('ga_result' and 'csp_result')."
                        )
                    }
                ),
                400,
            )

        record = dict(payload)
        record.pop("_id", None)
        if not record.get("created_at"):
            record["created_at"] = datetime.now(timezone.utc).isoformat()

        try:
            doc_to_insert = dict(record)
            results_col.insert_one(doc_to_insert)
        except Exception as exc:
            return jsonify({"error": f"Failed to save result: {exc}"}), 503

        return jsonify(record), 201

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5003"))
    app.run(host="0.0.0.0", port=port, debug=False)
