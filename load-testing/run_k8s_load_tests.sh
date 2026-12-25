#!/usr/bin/env bash
set -euo pipefail

# Runs Before-Scaling, HPA Scaling, and After-Scaling Locust load tests
# against the Diet Optimizer Minikube deployment using the jenkins kubectl context.

KUBECTL="sudo -u jenkins -H kubectl"
NS="diet-optimizer"
APP_URL="${APP_URL:-http://$(sudo -u jenkins -H minikube ip):30080}"
RESULTS_DIR="load-testing/results/k8s"
mkdir -p "${RESULTS_DIR}"

echo "Target API Gateway URL: ${APP_URL}"

capture_k8s_snapshot() {
    local label="$1"
    local out="${RESULTS_DIR}/${label}_k8s_metrics.txt"
    {
        echo "=== Timestamp: $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
        echo "--- kubectl get hpa -n ${NS} ---"
        ${KUBECTL} get hpa -n "${NS}" || true
        echo "--- kubectl get pods -n ${NS} ---"
        ${KUBECTL} get pods -n "${NS}" -o wide || true
        echo "--- kubectl top pods -n ${NS} ---"
        ${KUBECTL} top pods -n "${NS}" || true
        echo "--- kubectl describe hpa optimizer-service-hpa -n ${NS} ---"
        ${KUBECTL} describe hpa optimizer-service-hpa -n "${NS}" || true
    } > "${out}"
}

run_scenario() {
    local phase="$1"
    local name="$2"
    local users="$3"
    local spawn="$4"
    local duration="$5"
    echo ">>> Running ${phase} / ${name} (${users} users, ${spawn}/s, ${duration})"
    locust -f load-testing/locustfile.py \
        --headless \
        --host "${APP_URL}" \
        -u "${users}" -r "${spawn}" -t "${duration}" \
        --csv "${RESULTS_DIR}/${phase}_${name}" \
        --html "${RESULTS_DIR}/${phase}_${name}.html"
    capture_k8s_snapshot "${phase}_${name}"
}

# 1. Before-scaling baseline (pin HPA maxReplicas=1 temporarily)
${KUBECTL} patch hpa optimizer-service-hpa -n "${NS}" -p '{"spec":{"minReplicas":1,"maxReplicas":1}}'
${KUBECTL} scale deployment/optimizer-service -n "${NS}" --replicas=1
${KUBECTL} rollout status deployment/optimizer-service -n "${NS}" --timeout=120s
capture_k8s_snapshot "before_baseline"

run_scenario "before" "normal" 5 1 "2m"
run_scenario "before" "medium" 20 2 "3m"
run_scenario "before" "high" 50 5 "3m"

# 2. Restore HPA (minReplicas=1, maxReplicas=5) and run after-scaling suite
${KUBECTL} patch hpa optimizer-service-hpa -n "${NS}" -p '{"spec":{"minReplicas":1,"maxReplicas":5}}'
capture_k8s_snapshot "hpa_enabled"

run_scenario "after" "normal" 5 1 "2m"
run_scenario "after" "medium" 20 2 "3m"
run_scenario "after" "high" 50 5 "3m"

${KUBECTL} get events -n "${NS}" --sort-by='.lastTimestamp' > "${RESULTS_DIR}/events.txt" || true

# 3. Ensure HPA remains at minReplicas=1, maxReplicas=5
${KUBECTL} patch hpa optimizer-service-hpa -n "${NS}" -p '{"spec":{"minReplicas":1,"maxReplicas":5}}'
echo "Done. All K8s Locust reports saved in ${RESULTS_DIR}/"
