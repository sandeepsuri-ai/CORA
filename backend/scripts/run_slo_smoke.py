from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class LatencyObservation:
    observed_wall_ms: float
    api_reported_latency_ms: float
    api_reported_provider_latency_ms: float
    cora_controlled_overhead_ms: float
    api_latency_source: str


def _percentiles(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(len(ordered) * 0.95) - 1)) if ordered else 0
    return {
        "p50_ms": statistics.median(ordered) if ordered else 0,
        "p95_ms": ordered[index] if ordered else 0,
    }


def summarize(latencies_ms: list[float], failures: int) -> dict[str, float | int]:
    total = len(latencies_ms) + failures
    return {
        "requests": total,
        "failures": failures,
        "error_rate": failures / total if total else 0,
        **_percentiles(latencies_ms),
    }


def observation_from_response(body: dict[str, Any], observed_wall_ms: float) -> LatencyObservation:
    api_reported_latency_ms = float(body.get("latency_ms", 0))
    provider_latency_ms = sum(float(attempt.get("latency_ms", 0)) for attempt in body.get("attempts", []))
    return LatencyObservation(
        observed_wall_ms=observed_wall_ms,
        api_reported_latency_ms=api_reported_latency_ms,
        api_reported_provider_latency_ms=provider_latency_ms,
        cora_controlled_overhead_ms=max(0.0, observed_wall_ms - provider_latency_ms),
        api_latency_source="simulated_demo_data" if body.get("demo_data", False) else "provider_reported",
    )


def summarize_observations(
    observations: list[LatencyObservation], failures: int
) -> dict[str, Any]:
    report: dict[str, Any] = summarize(
        [observation.observed_wall_ms for observation in observations], failures
    )
    sources = sorted({observation.api_latency_source for observation in observations})
    report["gate_latency_metric"] = "observed_wall_ms"
    report["components"] = {
        "observed_wall_ms": {
            **_percentiles([observation.observed_wall_ms for observation in observations]),
            "source": "client_wall_clock",
        },
        "api_reported_latency_ms": {
            **_percentiles(
                [observation.api_reported_latency_ms for observation in observations]
            ),
            "source": sources[0] if len(sources) == 1 else "mixed",
        },
        "api_reported_provider_latency_ms": {
            **_percentiles(
                [
                    observation.api_reported_provider_latency_ms
                    for observation in observations
                ]
            ),
            "source": sources[0] if len(sources) == 1 else "mixed",
        },
        "cora_controlled_overhead_ms": {
            **_percentiles(
                [observation.cora_controlled_overhead_ms for observation in observations]
            ),
            "source": "client_observed_residual_estimate",
            "includes_http_transport": True,
        },
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=50)
    parser.add_argument("--concurrency", type=int, default=5)
    parser.add_argument("--p95-ms", type=float, default=500)
    parser.add_argument("--max-error-rate", type=float, default=0.01)
    parser.add_argument("--api-key", default=os.getenv("CORA_API_KEY"))
    args = parser.parse_args()

    limits = httpx.Limits(
        max_connections=max(args.concurrency, 1),
        max_keepalive_connections=max(args.concurrency, 1),
    )
    client = httpx.Client(timeout=10, limits=limits)

    def invoke(index: int) -> LatencyObservation | None:
        started = time.perf_counter()
        try:
            response = client.post(
                f"{args.base_url.rstrip('/')}/api/v1/agent/run",
                json={"prompt": f"Classify SLO smoke request {index}"},
                headers={"Authorization": f"Bearer {args.api_key}"} if args.api_key else None,
            )
            response.raise_for_status()
            body = response.json()
            if body.get("status") != "COMPLETED":
                return None
            observed_wall_ms = (time.perf_counter() - started) * 1000
            return observation_from_response(body, observed_wall_ms)
        except (httpx.HTTPError, ValueError):
            return None

    try:
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            outcomes = list(pool.map(invoke, range(args.requests)))
    finally:
        client.close()
    observations = [value for value in outcomes if value is not None]
    report = summarize_observations(observations, len(outcomes) - len(observations))
    report["gates"] = {
        "p95_ms": args.p95_ms,
        "max_error_rate": args.max_error_rate,
        "passed": report["error_rate"] <= args.max_error_rate
        and report["p95_ms"] <= args.p95_ms,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["error_rate"] > args.max_error_rate or report["p95_ms"] > args.p95_ms:
        raise SystemExit(1)


if __name__ == "__main__":
    main()