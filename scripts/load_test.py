import argparse
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.error
import urllib.request


def post_generate(base_url: str, user_id: str, idem_key: str):
    req = urllib.request.Request(
        f"{base_url}/api/generate",
        method="POST",
        headers={
            "Idempotency-Key": idem_key,
            "X-User-Id": user_id,
        },
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        body = exc.read().decode("utf-8", errors="replace")
    latency_ms = (time.perf_counter() - t0) * 1000
    return status, latency_ms, ("idempotent_replay" in body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--requests", type=int, default=25)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--user", default="demo-user-1")
    parser.add_argument("--replay-ratio", type=float, default=0.2)
    args = parser.parse_args()

    keys = []
    for i in range(args.requests):
        if keys and (i % max(1, int(1 / max(args.replay_ratio, 0.05))) == 0):
            keys.append(keys[-1])
        else:
            keys.append(f"lt-{uuid.uuid4()}")

    results = []
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(post_generate, args.url, args.user, k) for k in keys]
        for fut in as_completed(futures):
            results.append(fut.result())
    elapsed = time.perf_counter() - start

    statuses = {}
    latencies = []
    replays = 0
    for status, lat, is_replay in results:
        statuses[status] = statuses.get(status, 0) + 1
        latencies.append(lat)
        if is_replay:
            replays += 1

    latencies.sort()
    p95 = latencies[int(0.95 * (len(latencies) - 1))] if latencies else 0.0
    print(f"Total: {len(results)} in {elapsed:.2f}s ({len(results)/max(elapsed,0.001):.1f} req/s)")
    print(f"Statuses: {statuses} | Replays: {replays}")
    print(f"Latency ms: avg={statistics.mean(latencies):.1f}, p95={p95:.1f}, max={max(latencies):.1f}")


if __name__ == "__main__":
    main()