"""Send a mix of normal, failing and slow requests to the Task API.

Usage:  python scripts/generate_traffic.py [--url http://127.0.0.1:8000] [--rounds 60]

The default uses 127.0.0.1 instead of "localhost": the ports are bound to IPv4 only, and on
Windows "localhost" is tried as IPv6 (::1) first, which adds about 2 seconds to every request.
Only the Python standard library is used, so no installation is needed.
"""
import argparse
import json
import random
import time
import urllib.error
import urllib.request
from collections import Counter


def call(base: str, method: str, path: str, body: dict | None = None) -> int:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--rounds", type=int, default=60)
    parser.add_argument("--delay", type=float, default=0.5, help="seconds between rounds")
    args = parser.parse_args()

    results: Counter = Counter()
    created: list[int] = []
    titles = ["write report", "draw architecture diagram", "configure prometheus",
              "build docker image", "check grafana dashboard", "review pipeline"]

    for i in range(args.rounds):
        # normal traffic
        results[call(args.url, "GET", "/health")] += 1
        results[call(args.url, "GET", "/tasks")] += 1
        req = urllib.request.Request(args.url + "/tasks", method="POST",
                                     data=json.dumps({"title": random.choice(titles)}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            created.append(json.load(resp)["id"])
            results[resp.status] += 1
        results[call(args.url, "GET", f"/tasks/{random.choice(created)}")] += 1
        if len(created) > 5 and random.random() < 0.3:
            results[call(args.url, "DELETE", f"/tasks/{created.pop(0)}")] += 1

        # client errors (warning logs): missing task, invalid input
        if random.random() < 0.3:
            results[call(args.url, "GET", "/tasks/99999")] += 1
        if random.random() < 0.15:
            results[call(args.url, "POST", "/tasks", {"title": ""})] += 1

        # server errors (error logs) and slow requests
        if random.random() < 0.1:
            results[call(args.url, "GET", "/simulate/error")] += 1
        if random.random() < 0.1:
            results[call(args.url, "GET", f"/simulate/slow?seconds={random.choice([1.2, 1.8, 2.5])}")] += 1

        if (i + 1) % 10 == 0:
            print(f"round {i + 1}/{args.rounds}: {dict(sorted(results.items()))}", flush=True)
        time.sleep(args.delay)

    print("done. responses by status code:", dict(sorted(results.items())))


if __name__ == "__main__":
    main()
