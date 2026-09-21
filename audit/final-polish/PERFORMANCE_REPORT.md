# Performance Report

## Frontend

| Route | Raw budget result | Gzip budget result | Usable state |
|---|---:|---:|---:|
| `/` | 668.85 kB / 680 kB | 192.83 kB / 200 kB | 937 ms |
| `/demo` | 225.40 kB / 235 kB | 70.91 kB / 75 kB | 543 ms |

The Judge JavaScript chunk is 27.18 kB raw / 8.17 kB gzip and does not load the chart bundle. The main App JavaScript chunk is 470.63 kB raw / 131.12 kB gzip. Build completed in 1.50 seconds in the final gate.

## Demo Reliability

Twenty consecutive proof runs across two batches passed with zero retries. Final timed runs were 8.082-8.912 seconds each, comfortably within the three-minute presentation requirement. This measures the browser proof flow, not live-provider latency.

## PostgreSQL

Production-posture Compose started with verified TLS and all services healthy. The application path negotiated TLS 1.3 with `TLS_AES_256_GCM_SHA384`.

| Path | Requests / concurrency | p50 | p95 | Errors | 500 ms gate |
|---|---:|---:|---:|---:|---|
| Uncached first run | 50 / 5 | 847.98 ms | 987.16 ms | 0 | **Fail** |
| Identical exact-cache repeat | 50 / 5 | 367.77 ms | 451.75 ms | 0 | Pass, cache path only |

The uncached failure supersedes the earlier 472.8 ms production measurement for current readiness. The synchronous request path performs multiple PostgreSQL transactions and a serialized audit-chain append. Instrumentation and transaction reduction are required before a customer canary.