# Architecture Documentation — Diet Optimizer Microservices

## 1. High-Level Overview

Diet Optimizer has been refactored from a single Flask monolith into a **three-microservice architecture** fronted by an **Nginx API Gateway** and backed by a persistent **MongoDB** database.

```
                          ┌────────────────────────────────────────┐
   User Browser ─────────▶│      Nginx Frontend & API Gateway      │ (Port 80 / NodePort 30080)
                          │  Serves HTML/CSS/JS + Reverse Proxies  │
                          └───┬──────────────┬─────────────────┬───┘
                              │              │                 │
             /foods, /foods/* │              │ /optimize       │ /results
                              ▼              ▼                 ▼
                   ┌──────────────┐  ┌──────────────────┐  ┌──────────────────┐
                   │ Food Service │◀─│ Optimizer Service│──▶│ History Service  │
                   │  (Port 5001) │  │   (Port 5002)    │  │   (Port 5003)    │
                   │  Flask API   │  │  GA.py & CSP.py  │  │    Flask API     │
                   └──────┬───────┘  └──────────────────┘  └────────┬─────────┘
                          │                                         │
                          │ collection: foods                       │ collection: results
                          ▼                                         ▼
                   ┌──────────────────────────────────────────────────────────┐
                   │                MongoDB 7 (Port 27017)                    │
                   │   Internal-only (ClusterIP / Docker bridge network)      │
                   │   Persistent storage: mongo_data volume / PVC (1Gi)      │
                   └──────────────────────────────────────────────────────────┘
```

## 2. Microservices Responsibilities

### 1. Food Service (`services/food-service`, Port `5001`)
- Owns the `foods` collection in MongoDB (`diet_optimizer.foods`).
- Provides full CRUD REST APIs:
  - `GET /foods`, `GET /foods/<name>`, `POST /foods`, `PUT /foods/<name>`, `DELETE /foods/<name>`
- Validates nutrition values and prevents duplicate food names (`409 Conflict`).
- Exposes `GET /health` checking live MongoDB connectivity (`ping`).

### 2. Optimizer Service (`services/optimizer-service`, Port `5002`)
- Stateless compute service housing the original **Genetic Algorithm (`GA.py`)** and **Constraint Satisfaction Problem (`CSP.py`)** solvers.
- Does **not** connect to MongoDB directly.
- On `POST /optimize`:
  1. Validates nutrition targets, budget, and algorithm parameters.
  2. Sends `GET http://food-service:5001/foods` to retrieve available foods.
  3. Executes `run_genetic_algorithm()`, `run_csp_solver()`, or both.
  4. Sends `POST http://history-service:5003/results` to persist the result.
  5. Returns the optimization result in the exact schema expected by the frontend.
- Returns `503 Service Unavailable` with a clear error message if either dependent service is unreachable.
- Configured with a Kubernetes **HorizontalPodAutoscaler (HPA)** (`1–5` replicas at `70%` CPU utilization) because optimization is CPU-bound.

### 3. History Service (`services/history-service`, Port `5003`)
- Owns the `results` collection in MongoDB (`diet_optimizer.results`).
- Stores and retrieves optimization runs (single GA/CSP runs and combined comparison runs).
- Exposes `GET /results`, `POST /results`, and `GET /health`.

### 4. Nginx Frontend & API Gateway (`gateway/`, Port `80`)
- Serves the existing static frontend (`frontend/home.html`, `foods.html`, `history.html`, `app.js`, `style.css`, `assets/`).
- Routes API traffic to internal service DNS names (`food-service`, `optimizer-service`, `history-service`) so the browser only talks to a single origin.
- Keeps `/foods.html` static while proxying exact `/foods` and `/foods/*` to `food-service`.

## 3. Inter-Service Communication Flow

1. **User adds a food** → Browser `POST /foods` → Nginx → `food-service:5001/foods` → MongoDB `foods`.
2. **User runs optimization** → Browser `POST /optimize` → Nginx → `optimizer-service:5002/optimize`:
   - `optimizer-service` → `GET http://food-service:5001/foods`
   - `optimizer-service` runs `GA.py` / `CSP.py`
   - `optimizer-service` → `POST http://history-service:5003/results` → MongoDB `results`
   - `optimizer-service` returns result → Nginx → Browser.
3. **User views History & Analytics** → Browser `GET /results` → Nginx → `history-service:5003/results` → MongoDB `results`.

## 4. Network & Storage Isolation

- **Docker Compose**: All services run on the internal bridge network `diet-net`. Only `gateway` publishes port `80`. MongoDB has **no** host port binding and persists data to the named volume `mongo_data`.
- **Kubernetes (Minikube)**: All resources live in the `diet-optimizer` namespace. `mongo`, `food-service`, `optimizer-service`, and `history-service` use `ClusterIP` services; only `gateway` uses `NodePort` (`30080`). MongoDB mounts `mongo-pvc` bound to `mongo-pv` (`hostPath`).
