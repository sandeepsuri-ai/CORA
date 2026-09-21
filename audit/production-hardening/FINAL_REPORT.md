# Production Hardening Final Report

**Date:** 2026-09-19  
**Local production-posture gate:** **PASS**  
**External customer-production approval:** **PENDING EXTERNAL EVIDENCE**

## Delivered Controls

- Production readiness requires the database Alembic revision set to match the code's current heads.
- Alembic startup accepts correctly URL-encoded strong database passwords containing percent escapes.
- PostgreSQL pools have explicit size, overflow, timeout, recycle, and pre-ping controls; API shutdown disposes the pool.
- Durable webhook delivery runs continuously, retries transient DNS/HTTP transport failures, shuts down cleanly, and exposes a Docker heartbeat healthcheck.
- Compose starts the webhook worker only after backend migration/readiness succeeds.
- Production containers have configurable CPU/memory limits, PID limits, bounded JSON logs, read-only filesystems where applicable, dropped capabilities, and graceful-stop periods.
- Production deployment explicitly pins VAEG to legacy mode because its promotion experiment was negative.
- Azure App Service deployment does not report success until liveness, readiness, and the UI all respond successfully.
- CI covers both SDKs, dependency consistency, production dependency audits, and full production Compose rendering.
- Hot-path database statements for an authenticated short request fell from 54 to 24 by batching telemetry, consolidating governance reads, caching bounded historical outcomes, and avoiding low-value short-prompt semantic scans in production.

## Validation Evidence

| Gate | Result |
| --- | --- |
| Backend tests | 431 passed, 3 skipped; 91.84% coverage |
| Python SDK | 9 passed |
| TypeScript SDK | Passed |
| Frontend build and Oxlint | Passed |
| Full Playwright | 32 passed, 8 intentional project skips |
| Five frozen evidence checks | Passed |
| Production Compose render | Passed |
| PowerShell deployment parser | Passed |
| GitHub workflow YAML parsing | Passed |
| Full TLS/PostgreSQL production stack | API/UI ready; migrations current; webhook worker healthy |
| Authenticated uncached SLO smoke | 50 requests, concurrency 5, 0 failures, p50 282.45 ms, p95 402.98 ms; passed 500 ms/1% gates |
| Cleanup | Zero isolated containers and volumes remained |

Docker Scout was blocked by missing Docker authentication, the Docker SBOM plugin is unavailable, and `pip-audit` is not installed. These are explicitly unresolved security-signoff gates; `pip check` and npm audit results do not replace them.

Provider/model latency in mock mode is simulated demo data. The SLO gate uses client-observed wall-clock latency; its provider component is simulated.

## Release Boundary

The repository now has a reproducible, fail-closed local production topology and passing local release gates. A real customer release still requires deployment-owner approval, live provider credentials and provider-reported usage, independent domain/human quality review, sustained load and failure injection, complete security/SBOM review, monitored SLOs, incident ownership, and restore/key-rotation drills in the target environment.

VAEG remains research-only and must not be enabled in active production mode.
