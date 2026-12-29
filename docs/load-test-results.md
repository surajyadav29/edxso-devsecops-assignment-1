# Load Test Results (Before / After)

## Environment
- Stack: FastAPI (`api`), RQ Worker (`worker`), PostgreSQL 16, Redis 7, Prometheus, Grafana (Docker Compose)
- Repo: `surajyadav29/edxso-devsecops-assignment-1`
- Script: `scripts/load_test.py`

## Results
| Run | User | Concurrency | Workers | Throughput | Avg Latency | p95 Latency | Max Latency | Statuses |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| Baseline (Before) | `demo-user-1` | 8 | 1 | 48.3 req/s | 160.5 ms | 377.7 ms | 438.6 ms | `{202: 9, 402: 15, 500: 1}` |
| Tuned (After) | `demo-admin` | 12 | 2 | 95.0 req/s | 103.6 ms | 225.6 ms | 231.0 ms | `{202: 10, 402: 15, 500: 0}` |

## Ledger & Integrity Checks
- Negative credit balances: `0` rows
- `credit_ledger` totals at check: `RESERVE` count `10` (sum `-100`), `CAPTURE` count `1` (sum `0`)
- Insufficient-credit guard: `402` returned once credits were exhausted