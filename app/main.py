import json
import os
import time
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import Response
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
import psycopg
from redis import Redis
from rq import Queue

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:pass@postgres:5432/edxso_dev")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

app = FastAPI(title="EDXSO Studio API")
redis_conn = Redis.from_url(REDIS_URL)
job_queue = Queue("video_jobs", connection=redis_conn)

REQUEST_COUNT = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
REQUEST_LATENCY = Histogram("http_request_duration_seconds", "HTTP latency", ["method", "path"])
GENERATE_FAILURES = Counter("generate_failures_total", "Failed POST /api/generate calls")
QUEUE_DEPTH = Gauge("rq_queue_depth", "Pending jobs in video_jobs queue")


def log_json(level: str, msg: str, request_id: str, job_id: str | None = None, **extra):
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "service": "api",
        "request_id": request_id,
        "job_id": job_id,
        "msg": msg,
        **extra,
    }
    print(json.dumps(payload), flush=True)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    QUEUE_DEPTH.set(job_queue.count)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/api/generate", status_code=202)
def create_job(
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    x_user_id: str = Header("demo-user-1", alias="X-User-Id"),
):
    start = time.perf_counter()
    request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
    cost = 10

    try:
        with psycopg.connect(DATABASE_URL, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, status FROM jobs WHERE idempotency_key = %s", (idempotency_key,))
                existing = cur.fetchone()
                if existing:
                    conn.commit()
                    REQUEST_COUNT.labels("POST", "/api/generate", "202").inc()
                    return {
                        "job_id": existing[0],
                        "status": existing[1],
                        "request_id": request_id,
                        "idempotent_replay": True,
                    }

                cur.execute("SELECT credit_balance FROM users WHERE id = %s FOR UPDATE", (x_user_id,))
                row = cur.fetchone()
                if not row or row[0] < cost:
                    conn.rollback()
                    GENERATE_FAILURES.inc()
                    REQUEST_COUNT.labels("POST", "/api/generate", "402").inc()
                    raise HTTPException(status_code=402, detail="Insufficient credits")

                job_id = str(uuid.uuid4())
                cur.execute(
                    "UPDATE users SET credit_balance = credit_balance - %s WHERE id = %s",
                    (cost, x_user_id),
                )
                cur.execute(
                    """
                    INSERT INTO jobs (id, user_id, idempotency_key, request_id, status, credit_cost)
                    VALUES (%s, %s, %s, %s, 'QUEUED', %s)
                    """,
                    (job_id, x_user_id, idempotency_key, request_id, cost),
                )
                cur.execute(
                    """
                    INSERT INTO credit_ledger (user_id, job_id, idempotency_key, entry_type, delta)
                    VALUES (%s, %s, %s, 'RESERVE', %s)
                    """,
                    (x_user_id, job_id, f"reserve:{job_id}", -cost),
                )
                conn.commit()

        job_queue.enqueue("worker.tasks.process_video_job", job_id, request_id, retry=None)
        log_json("INFO", "job enqueued", request_id=request_id, job_id=job_id, user_id=x_user_id)
        REQUEST_COUNT.labels("POST", "/api/generate", "202").inc()
        return {"job_id": job_id, "status": "QUEUED", "request_id": request_id}
    except HTTPException:
        raise
    except Exception as exc:
        GENERATE_FAILURES.inc()
        REQUEST_COUNT.labels("POST", "/api/generate", "500").inc()
        log_json("ERROR", "generate failed", request_id=request_id, error=str(exc))
        raise HTTPException(status_code=500, detail="Failed to enqueue job")
    finally:
        REQUEST_LATENCY.labels("POST", "/api/generate").observe(time.perf_counter() - start)


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str, x_user_id: str = Header("demo-user-1", alias="X-User-Id")):
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, user_id, status, attempts, error_message, request_id FROM jobs WHERE id = %s",
                (job_id,),
            )
            row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": row[0],
        "user_id": row[1],
        "status": row[2],
        "attempts": row[3],
        "error_message": row[4],
        "request_id": row[5],
    }