# Locust Load Testing — Diet Optimizer Microservices

This directory contains the Locust load-testing suite used to evaluate the **Diet Optimizer Microservices** API Gateway and backend services under **Normal**, **Medium**, and **High** workloads, as well as **Before-Scaling vs After-Scaling** Kubernetes HPA experiments.

## Contents

- `locustfile.py` — Locust `HttpUser` workload exercising:
  - Gateway & microservice health checks (`/health`, `/health/food`, `/health/optimizer`, `/health/history`)
  - Food Service reads (`GET /foods`, `GET /foods/<name>`) and controlled create→update→delete cycles (no unbounded food growth)
  - Optimizer Service (`POST /optimize` for both `ga` and `csp`, which calls Food Service and persists to History Service)
  - History Service reads (`GET /results`)
- `requirements.txt` — Python dependencies (`locust`, `requests`)
- `run_k8s_load_tests.sh` — Automation script for running the full Before-Scaling, HPA Scaling, and After-Scaling tests on Linux/EC2 with Minikube (`sudo -u jenkins -H kubectl ...`)
- `results/` — Generated HTML reports, CSV statistics/failures, resource snapshots, and `load_testing_summary.md`

## Setup

```bash
pip install -r load-testing/requirements.txt
```

## Running Locally Against Docker Compose (`http://localhost`)

```bash
# Normal (5 users, 1/s, 2m)
locust -f load-testing/locustfile.py --headless --host http://localhost -u 5 -r 1 -t 2m \
  --csv load-testing/results/before_normal --html load-testing/results/before_normal.html

# Medium (20 users, 2/s, 3m)
locust -f load-testing/locustfile.py --headless --host http://localhost -u 20 -r 2 -t 3m \
  --csv load-testing/results/before_medium --html load-testing/results/before_medium.html

# High (50 users, 5/s, 3m)
locust -f load-testing/locustfile.py --headless --host http://localhost -u 50 -r 5 -t 3m \
  --csv load-testing/results/before_high --html load-testing/results/before_high.html
```

## Running on EC2 / Minikube (Before & After HPA Scaling)

```bash
chmod +x load-testing/run_k8s_load_tests.sh
APP_URL="http://$(sudo -u jenkins -H minikube ip):30080" ./load-testing/run_k8s_load_tests.sh
```
