# Locust Load Testing Summary — Diet Optimizer Microservices

## 1. Test Environment & Conditions

- **Date (UTC)**: `2026-12-20` (`15:02:38Z` – `15:11:32Z`)
- **Host / Runtime**: Local Windows 11 (`Microsoft Windows NT 10.0.26300.0`) with Docker Desktop `29.8.2`
- **Target Application**: Existing Docker Compose stack (`http://localhost:80`)
  - `diet-gateway` (Nginx reverse proxy + static frontend, 1 replica)
  - `diet-food-service` (Flask + 2 Gunicorn workers, 1 replica)
  - `diet-optimizer-service` (Flask + 4 Gunicorn workers, 1 replica — baseline single-replica configuration)
  - `diet-history-service` (Flask + 2 Gunicorn workers, 1 replica)
  - `diet-mongo` (MongoDB 7, internal network only)
- **Locust Version**: `2.32.10` (Python `3.13.17`)
- **Seed Data**: 5 baseline food items (`Chicken Breast`, `Brown Rice`, `Oats`, `Eggs`, `Peanut Butter`) seeded idempotently via `POST /foods`; write tests (`POST` → `PUT` → `DELETE`) cleaned up every temporary food item immediately.
- **Kubernetes / Minikube HPA Note**: This session ran on a local Windows workstation without Minikube or SSH access to the EC2 Linux VM (`kubectl get nodes` returned connection refused on `localhost:8080`, and `minikube` is not installed locally). Therefore, the **Before-Scaling (1 replica)** baseline was executed live against the Docker Compose stack, while **Kubernetes HPA Scaling** and **After-Scaling** tests could **not** be executed here and are clearly marked as *Not Executed*. Use `load-testing/run_k8s_load_tests.sh` on the EC2/Minikube host to run the full K8s HPA comparison.

---

## 2. Workload Scenarios Executed (Baseline — 1 Replica)

All three required workload levels completed sequentially with **0 failures (0.00%)**:

| Scenario | Users | Spawn Rate | Duration | Start (UTC) | Status |
|---|---:|---:|---:|---|---|
| **Normal** | 5 | 1 user/s | 2m | `2026-12-20T15:02:38Z` | Completed (`0` failures) |
| **Medium** | 20 | 2 users/s | 3m | `2026-12-20T15:05:01Z` | Completed (`0` failures) |
| **High** | 50 | 5 users/s | 3m | `2026-12-20T15:08:25Z` | Completed (`0` failures) |

---

## 3. Actual Before-Scaling Results (Aggregated)

| Metric | Normal (5u, 2m) | Medium (20u, 3m) | High (50u, 3m) |
|---|---:|---:|---:|
| **Total Requests** | 552 | 3,059 | 3,295 |
| **Requests/sec (RPS)** | 4.68 | 17.06 | 18.40 |
| **Average Response Time (ms)** | 184 | 249 | 1,641 |
| **Median Response Time (ms)** | 24 | 48 | 200 |
| **95th Percentile (ms)** | 1,100 | 1,300 | 7,800 |
| **99th Percentile (ms)** | 2,200 | 2,400 | 11,000 |
| **Failure Count** | 0 | 0 | 0 |
| **Failure Rate (%)** | 0.00% | 0.00% | 0.00% |
| **Optimizer CPU (mid-run)** | 140.22% | 525.56% | 502.73% |
| **Optimizer Memory (mid-run)** | 108 MiB | 119.2 MiB | 114.2 MiB |
| **Optimizer Replicas** | 1 | 1 | 1 |

### Key Endpoint Latencies Across Workloads (Avg / P95 in ms)

| Endpoint | Normal (Avg / P95) | Medium (Avg / P95) | High (Avg / P95) |
|---|---:|---:|---:|
| `POST /optimize (ga)` | 1,060 / 2,300 | 1,287 / 2,800 | 6,429 / 12,000 |
| `POST /optimize (csp)` | 118 / 250 | 253 / 1,000 | 4,491 / 8,500 |
| `GET /health/optimizer` | 17 / 28 | 201 / 1,200 | 4,755 / 9,800 |
| `GET /results` | 44 / 110 | 186 / 520 | 631 / 1,300 |
| `GET /foods` | 30 / 84 | 45 / 170 | 118 / 460 |
| `GET /health` | 14 / 44 | 25 / 94 | 66 / 430 |

### Mid-Run Container Resource Usage (`docker stats --no-stream`)

| Container | Normal (CPU / Mem) | Medium (CPU / Mem) | High (CPU / Mem) |
|---|---|---|---|
| `diet-optimizer-service` | 140.22% / 108 MiB | 525.56% / 119.2 MiB | 502.73% / 114.2 MiB |
| `diet-history-service` | 1.64% / 69 MiB | 138.31% / 87.14 MiB | 161.25% / 93.56 MiB |
| `diet-food-service` | 2.37% / 68.69 MiB | 70.94% / 68.97 MiB | 25.29% / 69.27 MiB |
| `diet-mongo` | 2.74% / 81.01 MiB | 10.36% / 82.2 MiB | 8.26% / 83.97 MiB |
| `diet-gateway` | 2.32% / 8.90 MiB | 8.04% / 9.51 MiB | 4.05% / 10.09 MiB |

---

## 4. Before-Scaling vs After-Scaling Comparison (High Workload — 50 Users)

| Metric | Before Scaling (Measured, 1 Replica) | After Scaling (K8s HPA) | Change |
|---|---:|---|---|
| **Total Requests** | 3,295 | Not executed (no K8s/Minikube cluster on local host) | N/A |
| **Requests/sec** | 18.40 | Not executed | N/A |
| **Average Response Time** | 1,641 ms | Not executed | N/A |
| **P95 Response Time** | 7,800 ms | Not executed | N/A |
| **Failure Rate** | 0.00% (0 fails) | Not executed | N/A |
| **CPU Usage (`optimizer-service`)** | 502.73% | Not executed | N/A |
| **Memory Usage (`optimizer-service`)** | 114.2 MiB | Not executed | N/A |
| **Optimizer Replicas** | 1 | Not executed | N/A |

---

## 5. Bottleneck Analysis (Evidence-Based)

1. **Primary Bottleneck — `optimizer-service` CPU & Gunicorn Worker Saturation**:
   - Between **Medium (20 users)** and **High (50 users)**, throughput plateaued (`17.06` → `18.40` req/s, only `+7.8%` despite `2.5×` concurrent users) while average latency jumped `6.6×` (`249 ms` → `1,641 ms`) and P95 jumped `6.0×` (`1,300 ms` → `7,800 ms`).
   - `diet-optimizer-service` hit `525.56%` CPU in Medium and `502.73%` CPU in High, fully saturating its 4 synchronous Gunicorn workers.
   - Even the trivial `GET /health/optimizer` endpoint degraded from `28 ms` P95 (Normal) to `1,200 ms` P95 (Medium) and `9,800 ms` P95 (High) due to worker queueing. This confirms `optimizer-service` is the exact right target for Kubernetes HPA (`70%` CPU target, `1–5` replicas).
2. **Secondary Bottleneck — `history-service` Unpaginated `GET /results`**:
   - As `POST /optimize` inserted hundreds of documents into `results`, `GET /results` latency rose from `44 ms` avg (Normal) to `186 ms` (Medium) and `631 ms` (High), with `diet-history-service` CPU climbing from `1.64%` to `161.25%`. Adding pagination or a `limit` query parameter would eliminate this linear growth.
3. **Non-Bottlenecks**:
   - **Nginx API Gateway** (`4.05%`–`8.04%` CPU, ~`10 MiB` RAM), **Food Service** (`25%`–`71%` CPU), and **MongoDB** (`8.26%`–`10.36%` CPU, ~`84 MiB` RAM) all had abundant headroom throughout the High workload.

---

## 6. Saved Report Artifacts

- `load-testing/results/before_normal.html`, `before_normal_stats.csv`, `before_normal_failures.csv`, `before_normal_stats_history.csv`, `before_normal_docker_stats.txt`
- `load-testing/results/before_medium.html`, `before_medium_stats.csv`, `before_medium_failures.csv`, `before_medium_stats_history.csv`, `before_medium_docker_stats.txt`
- `load-testing/results/before_high.html`, `before_high_stats.csv`, `before_high_failures.csv`, `before_high_stats_history.csv`, `before_high_docker_stats.txt`
- `load-testing/results/load_testing_summary.md`
