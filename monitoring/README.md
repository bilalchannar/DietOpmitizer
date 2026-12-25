# Monitoring — Prometheus & Grafana (Requirement 7)

Prometheus and Grafana were deployed on the Minikube cluster with the
**kube-prometheus-stack** Helm chart.

- Helm release: `monitoring`
- Namespace: `monitoring`
- Chart: `prometheus-community/kube-prometheus-stack` (app version v0.96)

## Install command

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring --create-namespace \
  -f monitoring/helm-values.yaml
```

## Access (port-forward)

```bash
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090
```

Grafana user is `admin`; the password is in the `monitoring-grafana` secret
(key `admin-password`) and is intentionally not committed to this repository.

## Configuration

- Grafana data source: Prometheus (uid `prometheus`, default),
  `http://monitoring-kube-prometheus-prometheus.monitoring:9090`
- Custom dashboard: **Diet Optimizer - Req7 Monitoring**
  (`grafana-dashboard-diet-optimizer-req7.json`, uid `diet-optimizer-req7`)
  with 7 panels: Pod CPU, Pod Memory, Ready Replicas, Container Restarts,
  Pods Ready, Network Receive B/s, HPA Current Replicas (namespace `diet-optimizer`).
  Import it in Grafana via Dashboards > Import.
- Prometheus targets: 12 of 15 UP (kubelet/cAdvisor, apiserver, CoreDNS,
  kube-proxy, kube-state-metrics, node-exporter, Grafana, operator, Prometheus).
  controller-manager, etcd and scheduler targets are down, which is a known
  Minikube control-plane limitation.
- The application itself does not expose a `/metrics` endpoint, so application
  response time / throughput were measured with Locust (see `load-testing/`),
  while pod CPU/memory/replicas/restarts come from Kubernetes metrics.
