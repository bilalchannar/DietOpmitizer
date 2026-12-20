# API Documentation — Diet Optimizer Microservices

All external requests from the browser go through the **Nginx API Gateway** (`http://localhost` in Docker Compose or `http://<minikube-ip>:30080` in Kubernetes). Internal services also expose the same paths directly on their container ports.

---

## 1. Gateway Health Endpoints

| Method | Path | Target | Description |
|--------|------|--------|-------------|
| `GET` | `/health` | Nginx Gateway | Returns `{"status":"ok","service":"api-gateway"}` |
| `GET` | `/health/food` | `food-service:5001/health` | Food Service & MongoDB health |
| `GET` | `/health/optimizer` | `optimizer-service:5002/health` | Optimizer Service health |
| `GET` | `/health/history` | `history-service:5003/health` | History Service & MongoDB health |

---

## 2. Food Service (`food-service:5001`)

### `GET /health`
- **200 OK**: `{"status": "ok", "service": "food-service", "db": "connected"}`
- **503 Service Unavailable**: `{"status": "error", "service": "food-service", "db": "..."}`

### `GET /foods`
Returns all food documents.
- **200 OK**:
```json
[
  {
    "name": "Chicken Breast",
    "calories": 165.0,
    "protein": 31.0,
    "carbs": 0.0,
    "fat": 3.6,
    "price": 2.5
  }
]
```

### `GET /foods/<name>`
Retrieves a single food by exact name.
- **200 OK**: Food object
- **404 Not Found**: `{"error": "Food '<name>' not found."}`

### `POST /foods`
Creates a new food item.
- **Request Body**:
```json
{
  "name": "Chicken Breast",
  "calories": 165,
  "protein": 31,
  "carbs": 0,
  "fat": 3.6,
  "price": 2.5
}
```
- **201 Created**: `{"status": "success", "message": "'Chicken Breast' added successfully.", "food": { ... }}`
- **400 Bad Request**: Missing/invalid/negative fields
- **409 Conflict**: Duplicate food name

### `PUT /foods/<name>`
Updates one or more fields of an existing food item.
- **Request Body** (partial or full):
```json
{
  "price": 3.0,
  "protein": 32.0
}
```
- **200 OK**: `{"status": "success", "message": "'Chicken Breast' updated successfully.", "food": { ... }}`
- **400 Bad Request**: Invalid or negative values
- **404 Not Found**: Food not found
- **409 Conflict**: Renaming to an existing food name

### `DELETE /foods/<name>`
Deletes a food item by name.
- **200 OK**: `{"deleted_count": 1}`

---

## 3. Optimizer Service (`optimizer-service:5002`)

### `GET /health`
- **200 OK**: `{"status": "ok", "service": "optimizer-service", "food_service_url": "...", "history_service_url": "..."}`

### `POST /optimize`
Fetches foods from `food-service`, runs GA and/or CSP, persists the result in `history-service`, and returns the optimized plan.

- **Request Body**:
```json
{
  "targets": {
    "calories": 2000,
    "protein": 150,
    "carbs": 250,
    "fat": 70
  },
  "budget": 20,
  "technique": "ga",
  "population_size": 30,
  "generations": 50,
  "tolerance": 0.25,
  "seed": 42
}
```
- `technique`: `"ga"`, `"csp"`, or `"both"`
- **200 OK** (single technique):
```json
{
  "inputs": { ... },
  "diet": [{"food": "Chicken Breast", "qty": 3}],
  "score": 89.4,
  "totals": {"calories": 1980.0, "protein": 148.0, "carbs": 240.0, "fat": 68.0},
  "cost": 14.5,
  "technique": "Genetic Algorithm",
  "created_at": "2026-12-20T12:00:00+00:00"
}
```
- **200 OK** (`technique: "both"`): `{"ga": {...}, "csp": {...}, "technique": "both"}`
- **400 Bad Request**: Invalid parameters or empty food database
- **503 Service Unavailable**: Food Service or History Service unavailable

---

## 4. History Service (`history-service:5003`)

### `GET /health`
- **200 OK**: `{"status": "ok", "service": "history-service", "db": "connected"}`
- **503 Service Unavailable**: MongoDB unreachable

### `GET /results`
Returns all previously saved optimization records.
- **200 OK**: JSON array of saved optimization documents

### `POST /results`
Persists a single or combined (`ga_result` + `csp_result`) optimization result.
- **201 Created**: Saved record with UTC `created_at` timestamp
- **400 Bad Request**: Empty or malformed payload
- **503 Service Unavailable**: MongoDB write error
