# CORA Hackathon 100 Execution Plan

**Created:** 2026-09-18  
**Baseline:** Hackathon 82/100, production 34/100, startup/pilot 41/100  
**Rule:** Scores and plan rows change only after executed evidence. Mock metrics remain simulated demo data.

## Objective

Make CORA the strongest defensible hackathon submission by proving cost per verified successful task, not by claiming generic token savings. The submission must preserve deterministic quality gates, account for every failed/retried/escalated attempt, show unfavorable cases, and separate simulated, replayed, provider-reported, and invoiced evidence.

## Repository Baseline

- No `AGENTS.md` applies; `.github/copilot-instructions.md` is authoritative.
- The repository has no commit and all content is untracked. Existing files are user work and must not be reverted.
- Current audit: 5 PASS, 13 PARTIAL, 7 FAIL, 1 BLOCKED.
- Backend: 326 pass, 2 PostgreSQL-only skips, 90.74% coverage; PostgreSQL-focused tests pass separately.
- Full Playwright: 21 pass, 11 intentional project skips, 2 timeout failures; focused serial retry passed.
- Production frontend serves HTTP but is unhealthy; production `up --wait` fails.
- SLO: 50 requests at concurrency 5, p95 1090.6 ms against 500 ms target.
- Frozen benchmark is reproducible simulated data but shows about 0.8% modeled cost improvement and no compression benefit.

## Non-Negotiable Design Decisions

1. Public API numbers remain JSON numbers for compatibility, but authoritative persisted/calculated money uses `Decimal` and fixed-precision SQL `Numeric`.
2. Audit integrity is tamper-evident, not marketed as tamper-proof: canonical event hashes form a tenant/project chain that can be verified.
3. Retention is an explicit executable lifecycle job with dry-run, legal-hold protection, tenant scope, and audit results.
4. Production PostgreSQL must require verified TLS. Local development remains simple and is explicitly non-production.
5. Optional adapters stay disabled by default. Enabled adapters are registered through settings, visible in diagnostics, and tested through the real engine/API path with injected implementations; no untrusted dependency is installed solely for the demo.
6. CORA remains the only routing authority. LiteLLM is transport; Semantic Router is advisory; TruLens cannot override deterministic gates.
7. Benchmark compression value comes from actual optimizer output and tokenizer measurements. No fixture-specific token discount or hard-coded React result is permitted.
8. Learned routing remains experimental unless a versioned offline holdout artifact is generated. Deterministic routing remains default and hard constraints always win.
9. Judge Mode uses API/runtime/frozen artifact data and resets only an isolated judge scope. It never mutates arbitrary user projects.
10. No external deployment, purchase, paid model call, secret entry, or destructive shared action occurs without user approval.

## Dependency And Ownership Map

| Workstream | Exclusive files | Shared contracts requested from lead | Depends on |
|---|---|---|---|
| Security/P0 | `database.py`, money/audit/retention modules, migrations 0012+, security tests | API serialization and settings hooks | Baseline |
| Plugin integration | adapters, plugin diagnostics/integration tests | `settings.py`, `engine.py`, `main.py`, schemas | Security schema stable |
| Benchmark | benchmark datasets, runner, evidence script, benchmark tests | read-only engine optimizer API; additive benchmark response fields | Money helper stable |
| Reliability | `mcp_server.py`, Dockerfiles, Compose, nginx, backup/restore/SLO scripts, deployment tests | settings secrets/TLS | Security settings stable |
| Learned routing | learning module/script/artifact/tests | additive policy evidence fields only | Money/audit stable |
| Frontend/Judge | `frontend/src`, E2E, visual artifacts | plugin/benchmark/Judge API contracts | Backend integration stable |
| Documentation | required `docs/*.md`, README | verified outputs only | All implementation gates |
| Final audit | `audit/hackathon-final/**` | none | Full verification complete |

The lead agent owns `settings.py`, `engine.py`, `main.py`, schemas, migration ordering, integration conflicts, and every final status.

## Finding-To-Execution Map

| Finding | Root cause | Files | Remediation | Validation | Judge-visible impact |
|---|---|---|---|---|---|
| P0 float money | SQL/Python binary floats are authoritative | database, engine, benchmark/billing | Decimal helper, Numeric columns, deterministic rounding, migration | fractional-cent and reconciliation tests on SQLite/PostgreSQL | defensible all-attempt cost and invoice comparison |
| P0 mutable audit | normal mutable rows have no integrity relation | database, audit module, migration | canonical chained digest, append-only application API, verifier | tamper/delete/reorder/scope tests and verify endpoint/CLI | trust panel can show verified chain status |
| P0 retention metadata only | `auto_delete_days` has no executor | database, retention module/script | dry-run/apply cleanup, legal hold, scoped deletion order, audit | clock, isolation, idempotency, failure tests | demonstrable privacy lifecycle |
| P0 no DB TLS | production URL/config allows plaintext | settings, production Compose, deployment docs | production TLS mode/CA fail-closed validation | settings and Compose tests; PostgreSQL TLS when local certificates available | credible production boundary without weakening demo |
| P1 adapters unreachable | registrations are always disabled and engine never consumes them | adapters, settings, engine, main | configured registry, diagnostics, adapter hooks and traces | enabled/disabled/missing/failure API integration tests | plugin health and fallback proof |
| P1 MCP auth | bridge sends no credentials | mcp_server, MCP tests | environment bearer/API-key headers, fail-closed conflict handling | real/injected HTTP header tests; valid/invalid/absent/wrong-scope | VS Code agent works with secured API |
| P1 frontend health | probe uses `localhost` listener mismatch | Compose/nginx | probe `127.0.0.1`, security headers, startup/readiness separation | clean production `up --wait` | green deployment proof |
| P1 backup | image/host lacks PostgreSQL client | backend Dockerfile, backup/restore scripts/tests | install pinned client in operator/runtime stage or run through DB image; verify archive/restore | actual PostgreSQL backup and fresh restore | credible recovery demo |
| P1 latency SLO | benchmark/provider simulated latency and serialized DB work are conflated with wall time | SLO/profiling scripts, engine trace | separate CORA overhead from simulated/provider latency; optimize avoidable work, keep 500 ms gate | component p95 plus end-to-end smoke before/after | honest performance story |
| P1 Azure topology | demo script is not production-equivalent | deploy script/templates/docs | secure topology plan/template validation; secrets via managed references | syntax/static semantic tests; no external deploy without approval | credible scalability roadmap |
| P1 learned routing | governed static strategy promotion is labeled learned | learning/data/policy/tests | deterministic offline empirical model card, fixed train/validation/holdout, ECE, shadow/canary metadata, hard-constraint tests | reproducible artifact hash and promotion/rollback tests | honest experimental learning story |
| Browser flake | stateful tests share one DB/API under eight workers and short waits | Playwright config/E2E/API judge reset | isolate worker/project DB or serialize stateful specs; response-driven waits | repeated full no-retry suite and 5 viewport visual run | repeatable under-three-minute demo |
| Weak benchmark gain | optimized context was not carried consistently into measured provider input; corpus mixes many unfavorable cases | engine/benchmark/dataset | trace actual representation token counts; add realistic redundant cases and preserve unfavorable strata | artifact equality, quality guardrail, decomposition identity | legitimate compression and routing comparison |

## Execution Waves

### Wave 1 - Shared Foundations

1. Add exact money primitives and migration.
2. Add audit-chain fields/verification and migration.
3. Add retention lifecycle and migration.
4. Add production TLS posture validation.
5. Immediately run focused migration/security tests after each edit.

Exit gate: zero open audit P0 findings in source and focused tests; current public API remains compatible.

### Wave 2 - Independent Implementation

Parallel, non-overlapping slices after Wave 1:

- Reliability: MCP auth, frontend health, backup/restore, component SLO.
- Benchmark: actual optimizer measurement, curated scenarios, artifact generator.
- Plugin modules: settings factories and adapter registrations, without engine integration yet.
- Learned routing: offline evidence artifact and hard-constraint tests.
- Frontend static visual system, landing content, trust/diagnostics shells using existing data only.

Exit gate: each slice has focused executable tests and no shared-contract drift.

### Wave 3 - Sequential Integration

1. Register configured plugins in `CoraEngine`.
2. Add diagnostics and curated Judge API contracts in `main.py`.
3. Add benchmark decomposition and metadata contract.
4. Connect frontend diagnostics, benchmark explorer, decision timeline, and Judge Mode.
5. Update Docker/Compose/deployment contracts after settings settle.

Exit gate: real public paths prove enabled adapter invocation/fallback, four curated scenarios, authenticated MCP, and deterministic Judge Mode.

### Wave 4 - Verification And Submission

- Full backend with >=90% coverage.
- PostgreSQL tests and all migrations on fresh/previous schema.
- Python SDK clean wheel install/tests; TypeScript SDK packed build/tests.
- Frontend build, Oxlint, npm audits, full Playwright without retries, repeated Judge Mode.
- Clean production Compose `up --wait`, health, authenticated request, backup/restore.
- Benchmark reproduction and component latency profile.
- Screenshots at 1440x900, 1280x720, 1024x768, 768x1024, and 390x844 with console/network/overflow checks.
- Accessibility keyboard/labels/reduced-motion checks.
- Final security scans where tools are available; blockers remain explicit.
- Create all submission docs and `audit/hackathon-final/**` from current outputs.

## Four Curated Judge Scenarios

| Scenario | Input | Required proof |
|---|---|---|
| Small-model win | straightforward classification | capability reason, small route, deterministic pass, large baseline, all sourced savings |
| Compression win | genuinely repeated JSON/log/tool context | actual original/optimized tokenizer counts, preserved critical fields, quality pass, cost impact |
| Protected escalation | exact-answer reasoning where small fails | failed verifier, retry/escalation lineage, stronger pass, all-attempt costs |
| Refuse unsafe optimization | quote/numerical/policy-sensitive context | explicit bypass/rejection, safe plan, no false savings claim |

## Benchmark Acceptance

- Frozen versioned corpus and hashes.
- At least the five required arms.
- Cost per verified successful task is primary.
- Every displayed result includes evidence type, timestamp, dataset/policy/model/provider/price versions, and run/artifact ID.
- Compression-positive cases must show measured tokenizer reduction and mandatory verifier pass.
- Aggregate claims are suppressed if verified success or quality falls beyond preregistered guardrails.
- Failures, retries, verification, escalation, setup, cache warmup, and adapter overhead are included.
- Unfavorable and direct-frontier cases remain visible.

## Frontend Acceptance

- Premium product entry and one-click Judge Mode.
- API-backed baseline/CORA comparison, decision timeline, contribution breakdown, benchmark filtering, plugin diagnostics, and trust panel.
- Installed/enabled/unavailable/mocked states are distinct.
- No unsupported numbers in components.
- Keyboard-operable tabs/controls, visible focus, live regions, reduced motion, useful loading/empty/error/retry states, route fallback, metadata/favicon.
- No console errors, failed requests, horizontal overflow, clipping, or unreadable charts at five required viewports.
- Dashboard usable <=2.5 seconds locally; bundle sizes and request waterfall recorded.

## Required Documentation

Create/update after evidence exists:

- `docs/HACKATHON_SUBMISSION.md`
- `docs/JUDGE_DEMO_SCRIPT.md`
- `docs/ARCHITECTURE.md`
- `docs/BENCHMARK_METHODOLOGY.md`
- `docs/BENCHMARK_RESULTS.md`
- `docs/RESPONSIBLE_AI.md`
- `docs/SECURITY_AND_PRIVACY.md`
- `docs/STARTUP_PILOT.md`
- `docs/DEPLOYMENT.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/RELEASE_READINESS.md`
- Repository README submission summary

## Stop/Approval Boundaries

Ask before live provider calls, external Azure deployment, purchases, credentials, or destructive shared infrastructure changes. If optional dependencies are unavailable, validate through injected adapters and label them unavailable; do not install unreviewed packages. Do not claim 100/100 unless all defined evidence gates actually pass.

## Final Verdict Rule

Use exactly one final verdict: `HACKATHON READY`, `HACKATHON READY WITH LIMITATIONS`, or `NOT HACKATHON READY`. The score is evidence-derived after implementation, never the implementation target itself.
