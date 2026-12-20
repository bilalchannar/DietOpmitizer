# 🥗 Diet Optimizer (AI) — Microservices Edition

An AI-powered meal-plan optimizer refactored into a **three-microservice architecture** with **Docker Compose**, **Kubernetes (Minikube)** manifests, **pytest** unit tests, **Selenium** E2E tests, and a **Jenkins CI/CD** pipeline.

It preserves the original **Genetic Algorithm (`GA.py`)**, **Constraint Satisfaction (`CSP.py`)**, and **HTML/CSS/JS frontend** while splitting backend concerns into independently runnable, containerized REST microservices.

---

## 🏗️ Architecture

- **Food Service** (`services/food-service`, port `5001`) — Food CRUD REST API backed by MongoDB (`foods` collection).
- **Optimizer Service** (`services/optimizer-service`, port `5002`) — Runs `GA.py` and `CSP.py`; fetches foods from Food Service via HTTP and saves results to History Service via HTTP.
- **History Service** (`services/history-service`, port `5003`) — Stores and retrieves optimization history in MongoDB (`results` collection).
- **Nginx Frontend & API Gateway** (`gateway/`, port `80`) — Serves the static frontend and reverse-proxies `/foods`, `/optimize`, and `/results` to the internal microservices.
- **MongoDB 7** (`mongo:27017`) — Internal-only persistent database (not exposed publicly).

For full diagrams and data-flow details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/API.md](docs/API.md).

---

## 📁 Project Structure

```text
Diet Opmitizer(AI)/
├── services/
│   ├── food-service/         # Food CRUD microservice (app.py, Dockerfile, requirements.txt)
│   ├── optimizer-service/    # GA + CSP optimizer microservice (app.py, GA.py, CSP.py, Dockerfile)
│   └── history-service/      # History persistence microservice (app.py, Dockerfile, requirements.txt)
├── gateway/
│   ├── Dockerfile            # Nginx image bundling frontend + reverse proxy config
│   └── nginx.conf            # API Gateway routing rules
├── frontend/                 # Preserved HTML/CSS/JS frontend (home.html, foods.html, history.html)
├── k8s/                      # Kubernetes manifests for Minikube (Deployments, Services, PV/PVC, HPA)
├── tests/
│   ├── unit/                 # Pytest unit tests for all 3 microservices
│   └── selenium/             # Headless Chrome Selenium E2E functional tests
├── docs/
│   ├── ARCHITECTURE.md       # System architecture & communication flow
│   └── API.md                # REST API reference
├── docker-compose.yml        # Full microservices stack + MongoDB volume + internal network
├── .env.example              # Environment variable template (never commit .env)
├── pytest.ini                # Pytest configuration
├── requirements-dev.txt      # Local test & dev dependencies
└── Jenkinsfile               # 9-stage CI/CD pipeline
```

---

## 🚀 Running with Docker Compose (Recommended)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Build and start all services:
   ```bash
   docker compose up --build -d
   ```
3. Verify all containers are healthy:
   ```bash
   docker compose ps
   ```
4. Open the application in your browser:
   - **Frontend & API Gateway**: `http://localhost`
   - **Gateway Health**: `http://localhost/health`
   - **Microservice Health Checks**:
     - `http://localhost/health/food`
     - `http://localhost/health/optimizer`
     - `http://localhost/health/history`
5. Stop the stack (keeping MongoDB data volume intact):
   ```bash
   docker compose down
   ```

---

## 💻 Local Development (Without Docker)

Ensure MongoDB is running locally on `mongodb://localhost:27017/`, then open three terminals:

```bash
# Terminal 1 — Food Service (port 5001)
cd services/food-service
pip install -r requirements.txt
MONGO_URI=mongodb://localhost:27017/ python app.py

# Terminal 2 — History Service (port 5003)
cd services/history-service
pip install -r requirements.txt
MONGO_URI=mongodb://localhost:27017/ python app.py

# Terminal 3 — Optimizer Service (port 5002)
cd services/optimizer-service
pip install -r requirements.txt
FOOD_SERVICE_URL=http://localhost:5001 HISTORY_SERVICE_URL=http://localhost:5003 python app.py
```

---

## 🧪 Running Automated Tests

Install test dependencies once:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

Run the complete unit test suite across all three microservices with a **single command**:

```bash
pytest
```

Run Selenium functional tests against a running stack (Docker Compose or Minikube):

```bash
APP_URL=http://localhost pytest tests/selenium -v
```

---

## ☸️ Kubernetes Deployment (Minikube)

1. Start Minikube and enable the metrics-server addon (required for HPA):
   ```bash
   minikube start
   minikube addons enable metrics-server
   ```
2. Build/push your images to DockerHub (or build directly inside Minikube's Docker daemon via `eval $(minikube docker-env)`), then replace `DOCKERHUB_USERNAME` in `k8s/*.yaml`.
3. Apply the manifests:
   ```bash
   kubectl apply -f k8s/namespace.yaml
   kubectl apply -f k8s/configmap.yaml
   kubectl apply -f k8s/mongodb-pv-pvc.yaml
   kubectl apply -f k8s/mongodb.yaml
   kubectl apply -f k8s/food-service.yaml
   kubectl apply -f k8s/history-service.yaml
   kubectl apply -f k8s/optimizer-service.yaml
   kubectl apply -f k8s/gateway.yaml
   kubectl apply -f k8s/hpa.yaml
   ```
4. Check status and open the app:
   ```bash
   kubectl get all,pvc,hpa -n diet-optimizer
   minikube service gateway -n diet-optimizer --url
   ```

---

## 🔧 Jenkins CI/CD Pipeline

The root [Jenkinsfile](Jenkinsfile) defines all 9 stages:
1. **GitHub Checkout**
2. **Build Individual Microservices**
3. **Run Unit Tests** (generates JUnit XML)
4. **Build Docker Images**
5. **Push Images to DockerHub** (uses Jenkins credential ID `dockerhub-credentials`)
6. **Deploy to Minikube**
7. **Selenium Functional Testing** (generates JUnit XML)
8. **Publish Test Reports**
9. **Cleanup**

Create a **Username with password** credential in Jenkins with ID `dockerhub-credentials` before running the pipeline.
