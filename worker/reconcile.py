import os
import psycopg

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:pass@postgres:5432/edxso_dev")


def main():
    with psycopg.connect(DATABASE_URL, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, user_id, credit_cost
                FROM jobs
                WHERE status = 'RUNNING'
                  AND updated_at < NOW() - INTERVAL '10 minutes'
                FOR UPDATE SKIP LOCKED
                """
            )
            stuck = cur.fetchall()
            for job_id, user_id, cost in stuck:
                cur.execute(
                    "UPDATE jobs SET status = 'FAILED', error_message = 'reconciled_timeout', updated_at = NOW() WHERE id = %s",
                    (job_id,),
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
    print(f"Reconciled {len(stuck)} stuck jobs.")


if __name__ == "__main__":
    main()