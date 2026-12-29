# Security & RLS Findings Register

## CI Security Gates (Verified)
- **Gitleaks:** Secret scanning enabled in `.github/workflows/ci-security.yml`
- **pip-audit:** Python dependency vulnerability check enabled
- **Trivy:** Container image vulnerability scan enabled
- **Secret Hygiene:** `.gitignore` blocks `.env`, `.env.*` (except `.env.example`), `*.pem`, `*.key`, `*.crt`, `*.p12`, and local volumes

## Findings
| ID | Severity | Area | Finding | Mitigation / Next Step |
| :--- | :--- | :--- | :--- | :--- |
| SEC-01 | High | Auth / Tenant Isolation | `POST /api/generate` and `GET /api/jobs/{id}` accept `X-User-Id` without JWT/session verification. | Enforce signed auth middleware and map claims to tenant context before production. |
| SEC-02 | High | Database / RLS | `users`, `jobs`, and `credit_ledger` lack PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`) policies. | Add tenant-scoped RLS policies and per-role DB credentials (`app_role` vs migrations). |
| SEC-03 | Medium | Concurrency / Stability | 1 transient `500` occurred during the 8-concurrency baseline run; `0` occurred after scaling to 2 workers. | Inspect `api` logs for lock/pool timeouts, add retry/backoff, and keep DB pool bounds explicit. |
| SEC-04 | Low | Observability | `generate_failures_total` increments on expected `402` insufficient-credit responses alongside `500`s. | Split metrics into `generate_rejected_insufficient_credits_total` (402) and `generate_errors_total` (5xx). |