# EDXSO DevSecOps & Product Security Assignment (Level 1)

Implemented the EDXSO DevSecOps & Product Security assignment (Level 1) using FastAPI, Redis/RQ workers, PostgreSQL, Prometheus, and Grafana on Docker Compose, backed by GitHub Actions security gates (Gitleaks, `pip-audit`, Trivy). Built idempotent credit reservation/capture/refund ledger logic with reconciliation, active Prometheus alert rules (`EdxsoApiDown`, `EdxsoGenerateFailuresSpike`, `EdxsoQueueBacklogSustained`), and before/after load testing (48.3 → 95.0 req/s, p95 377.7 ms → 225.6 ms, 0 errors after scaling to 2 workers).

## Quick Start
```bash
docker compose -f infra/docker-compose.yml up -d --build
# Scale workers
docker compose -f infra/docker-compose.yml up -d --scale worker=2
# Health check
curl http://localhost:8000/healthz