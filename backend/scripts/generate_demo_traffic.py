#!/usr/bin/env python3
"""Generate safe, read-only API traffic to populate the monitoring dashboard."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from typing import Iterable, List, Tuple


DEFAULT_ENDPOINTS: List[Tuple[str, str]] = [
    ("GET", "/api/health"),
    ("GET", "/api/workspaces"),
    ("GET", "/api/targets"),
    ("GET", "/api/content"),
]


def request_once(base_url: str, method: str, path: str, timeout: float) -> Tuple[int, float]:
    url = base_url.rstrip("/") + path
    req = urllib.request.Request(url, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            status = getattr(resp, "status", 200)
    except urllib.error.HTTPError as exc:
        status = exc.code
    except Exception:  # noqa: BLE001
        status = 0
    duration_ms = (time.perf_counter() - started) * 1000.0
    return status, duration_ms


def run_burst(
    base_url: str,
    endpoints: Iterable[Tuple[str, str]],
    rounds: int,
    delay_seconds: float,
    timeout: float,
) -> int:
    failures = 0
    total = 0
    for round_idx in range(1, rounds + 1):
        for method, path in endpoints:
            status, duration_ms = request_once(base_url, method, path, timeout)
            total += 1
            ok = 200 <= status < 400
            if not ok:
                failures += 1
            print(
                json.dumps(
                    {
                        "round": round_idx,
                        "method": method,
                        "path": path,
                        "status": status,
                        "duration_ms": round(duration_ms, 2),
                    }
                )
            )
            if delay_seconds > 0:
                time.sleep(delay_seconds)
    print(
        json.dumps(
            {
                "summary": True,
                "total_requests": total,
                "failures": failures,
                "base_url": base_url,
            }
        )
    )
    return 0 if failures == 0 else 1


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Send read-only requests to the AR Gallery API for monitoring demos."
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:5050",
        help="API base URL (default: http://127.0.0.1:5050)",
    )
    parser.add_argument("--rounds", type=int, default=10, help="How many times to hit each endpoint")
    parser.add_argument(
        "--delay",
        type=float,
        default=0.15,
        help="Delay between requests in seconds",
    )
    parser.add_argument("--timeout", type=float, default=5.0, help="Per-request timeout in seconds")
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    return run_burst(
        base_url=args.base_url,
        endpoints=DEFAULT_ENDPOINTS,
        rounds=max(1, args.rounds),
        delay_seconds=max(0.0, args.delay),
        timeout=max(0.5, args.timeout),
    )


if __name__ == "__main__":
    raise SystemExit(main())
