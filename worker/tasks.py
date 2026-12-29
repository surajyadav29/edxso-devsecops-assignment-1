import json
import os
import time
from datetime import datetime, timezone
import psycopg

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:pass@postgres:5432/edxso_dev")
SLEEP_SECONDS = int(os.getenv("SIMULATE_SLEEP_SECONDS", "30"))


def log_json(level: str, msg: str, request_id: str, job_id: str, **extra):
    print(
        json.dumps(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "level": level,
                "service": "worker",
                "request_id": request_id,
                "job_id": job_id,
                "msg": msg,
                **extra,
            }
        ),
        flush=True,
    )


def process_video_job(job_id: str, request_id: str):
    with psycopg.connect(DATABASE_URL, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE jobs
                SET status = 'RUNNING', attempts = attempts + 1, updated_at = NOW()
                WHERE id = %s
                RETURNING user_id, credit_cost
                """,
                (job_id,),
            )
            row = cur.fetchone()
            conn.commit()
    if not row:
        return
    user_id, cost = row
    log_json("INFO", "job running", request_id=request_id, job_id=job_id, sleep_seconds=SLEEP_SECONDS)

    try:
        time.sleep(SLEEP_SECONDS)
        with psycopg.connect(DATABASE_URL, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE jobs SET status = 'SUCCEEDED', updated_at = NOW() WHERE id = %s", (job_id,))
                cur.execute(
                    """
                    INSERT INTO credit_ledger (user_id, job_id, idempotency_key, entry_type, delta)
                    VALUES (%s, %s, %s, 'CAPTURE', 0)
                    ON CONFLICT (idempotency_key) DO NOTHING
                    """,
                    (user_id, job_id, f"capture:{job_id}"),
                )
                conn.commit()
        log_json("INFO", "job succeeded", request_id=request_id, job_id=job_id)
    except Exception as exc:
        with psycopg.connect(DATABASE_URL, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE jobs SET status = 'FAILED', error_message = %s, updated_at = NOW() WHERE id = %s",
                    (str(exc), job_id),
                )
                cur.execute(
                    """
                    INSERT INTO credit_ledger (user_id, job_id, idempotency_key, entry_type, delta)
                    VALUES (%s, %s, %s, 'REFUND', %s)
                    ON CONFLICT (idempotency_key) DO NOTHING
                    RETURNING id
                    """,
                    (user_id, job_id, f"refund:{job_id}", cost),
                )
                inserted = cur.fetchone()
                if inserted:
                    cur.execute(
                        "UPDATE users SET credit_balance = credit_balance + %s WHERE id = %s",
                        (cost, user_id),
                    )
                conn.commit()
        log_json("ERROR", "job failed and refunded", request_id=request_id, job_id=job_id, error=str(exc))