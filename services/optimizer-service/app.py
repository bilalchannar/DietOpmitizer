import os
from datetime import datetime, timezone
import requests
from flask import Flask, jsonify, request
from flask_cors import CORS

from GA import run_genetic_algorithm
from CSP import run_csp_solver


REQUIRED_FOOD_FIELDS = ("name", "calories", "protein", "carbs", "fat", "price")


def _parse_cors_origins():
    raw = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost,http://127.0.0.1,http://localhost:80,http://localhost:8080",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app(food_service_url=None, history_service_url=None, http_client=None):
    app = Flask(__name__)
    CORS(app, origins=_parse_cors_origins())

    food_url = (
        food_service_url
        or os.environ.get("FOOD_SERVICE_URL", "http://food-service:5001")
    ).rstrip("/")
    history_url = (
        history_service_url
        or os.environ.get("HISTORY_SERVICE_URL", "http://history-service:5003")
    ).rstrip("/")
    timeout = float(os.environ.get("REQUEST_TIMEOUT", "10"))
    client = http_client or requests

    app.config["FOOD_SERVICE_URL"] = food_url
    app.config["HISTORY_SERVICE_URL"] = history_url

    @app.route("/health", methods=["GET"])
    def health():
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": "optimizer-service",
                    "food_service_url": food_url,
                    "history_service_url": history_url,
                }
            ),
            200,
        )

    @app.route("/optimize", methods=["POST"])
    def optimize():
        data = request.get_json(silent=True) or {}

        technique = str(data.get("technique", "ga")).lower()
        if technique not in ("ga", "csp", "both"):
            return (
                jsonify({"error": 'Invalid technique. Use "ga", "csp", or "both".'}),
                400,
            )

        raw_targets = data.get("targets")
        if not isinstance(raw_targets, dict):
            return jsonify({"error": 'Missing or invalid "targets" object.'}), 400

        targets = {}
        for nutrient in ("calories", "protein", "carbs", "fat"):
            if nutrient not in raw_targets:
                return jsonify({"error": f"Missing target: {nutrient}"}), 400
            try:
                targets[nutrient] = float(raw_targets[nutrient])
            except (TypeError, ValueError):
                return (
                    jsonify(
                        {
                            "error": f"Invalid target value for {nutrient}; must be a number."
                        }
                    ),
                    400,
                )

        try:
            budget = float(data.get("budget", 0))
            population_size = int(data.get("population_size", 30))
            generations = int(data.get("generations", 50))
            tolerance = float(data.get("tolerance", 0.25))
            seed = data.get("seed")
        except (TypeError, ValueError):
            return (
                jsonify(
                    {
                        "error": "Invalid numeric parameter(s) for budget/population_size/generations."
                    }
                ),
                400,
            )

        if budget < 0:
            return jsonify({"error": "Budget must be non-negative."}), 400

        if technique in ("ga", "both"):
            if population_size <= 0 or generations <= 0:
                return (
                    jsonify(
                        {
                            "error": "population_size and generations must be positive integers."
                        }
                    ),
                    400,
                )

        # 1. Fetch available foods from Food Service over HTTP
        try:
            food_resp = client.get(f"{food_url}/foods", timeout=timeout)
            if food_resp.status_code != 200:
                return (
                    jsonify(
                        {
                            "error": f"Food Service returned error ({food_resp.status_code})."
                        }
                    ),
                    503,
                )
            raw_foods = food_resp.json()
        except requests.RequestException as exc:
            return (
                jsonify({"error": f"Food Service is unavailable: {exc}"}),
                503,
            )
        except ValueError as exc:
            return (
                jsonify({"error": f"Invalid response from Food Service: {exc}"}),
                503,
            )

        if not isinstance(raw_foods, list):
            return jsonify({"error": "Invalid food list from Food Service."}), 503

        foods = [
            item
            for item in raw_foods
            if isinstance(item, dict)
            and all(field in item for field in REQUIRED_FOOD_FIELDS)
        ]

        if not foods:
            return (
                jsonify({"error": "Food database is empty. Add foods first."}),
                400,
            )

        algo_input = {
            "food_db": foods,
            "targets": targets,
            "budget": budget,
            "population_size": population_size,
            "generations": generations,
            "tolerance": tolerance,
            "technique": technique,
            "seed": seed,
        }

        now = datetime.now(timezone.utc).isoformat()

        # 2. Execute existing GA / CSP algorithms
        try:
            if technique == "ga":
                result = run_genetic_algorithm(algo_input)
                result["technique"] = "Genetic Algorithm"
                result_doc = {
                    "inputs": {
                        "targets": targets,
                        "budget": budget,
                        "population_size": population_size,
                        "generations": generations,
                        "technique": result.get("technique"),
                    },
                    "diet": result.get("diet", []),
                    "score": result.get("score"),
                    "totals": result.get("totals", {}),
                    "cost": result.get("cost"),
                    "technique": result.get("technique"),
                    "created_at": now,
                }
                response_payload = result_doc
            elif technique == "csp":
                result = run_csp_solver(algo_input)
                result["technique"] = "CSP"
                result_doc = {
                    "inputs": {
                        "targets": targets,
                        "budget": budget,
                        "population_size": population_size,
                        "generations": generations,
                        "technique": result.get("technique"),
                    },
                    "diet": result.get("diet", []),
                    "score": result.get("score"),
                    "totals": result.get("totals", {}),
                    "cost": result.get("cost"),
                    "technique": result.get("technique"),
                    "created_at": now,
                }
                response_payload = result_doc
            else:  # both
                ga_result = run_genetic_algorithm(algo_input)
                ga_result["technique"] = "Genetic Algorithm"
                csp_result = run_csp_solver(algo_input)
                csp_result["technique"] = "CSP"

                result_doc = {
                    "inputs": {
                        "targets": targets,
                        "budget": budget,
                        "population_size": population_size,
                        "generations": generations,
                        "technique": "both",
                    },
                    "ga_result": ga_result,
                    "csp_result": csp_result,
                    "created_at": now,
                }
                response_payload = {
                    "ga": ga_result,
                    "csp": csp_result,
                    "technique": "both",
                }
        except Exception as exc:
            return jsonify({"error": f"Optimization error: {exc}"}), 500

        # 3. Persist optimization result via History Service over HTTP
        try:
            hist_resp = client.post(
                f"{history_url}/results", json=result_doc, timeout=timeout
            )
            if hist_resp.status_code not in (200, 201):
                return (
                    jsonify(
                        {
                            "error": (
                                f"History Service returned error ({hist_resp.status_code}); "
                                "failed to save result."
                            )
                        }
                    ),
                    503,
                )
        except requests.RequestException as exc:
            return (
                jsonify(
                    {
                        "error": f"History Service is unavailable; failed to save result: {exc}"
                    }
                ),
                503,
            )

        return jsonify(response_payload), 200

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5002"))
    app.run(host="0.0.0.0", port=port, debug=False)
