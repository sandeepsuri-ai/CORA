# CORA - Cost-Optimized Routing Agent

**Optimize context, route to the least expensive feasible model, verify every answer, and spend more only when evidence requires it.**

CORA is a provider-neutral inference control plane built for the Zero Waste AI challenge. It combines context optimization, model/provider routing, deterministic verification, bounded recovery, governance, and complete all-attempt accounting behind FastAPI, OpenAI-compatible, MCP, CLI, Python SDK, TypeScript SDK, and React interfaces.

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Contributions welcome](https://img.shields.io/badge/contributions-welcome-brightgreen.svg)](CONTRIBUTING.md)

The experimental Verified Adaptive Execution Graph (VAEG) adds typed protected spans, an uncertainty-aware critical-information-loss constraint, explicit selective-restoration actions, and a constrained calibration boundary. `CORA_VAEG_MODE` supports `legacy`, `shadow`, and mock/fixture-only `candidate`; `active` is rejected in this release. Legacy remains the default. A paired 18-fixture simulated-demo experiment found no candidate/legacy decision differences and 0% improvement, so promotion is denied. It does not establish end-task advantage, research novelty, patentability, or production savings.

## Submission status

**Hackathon demo: READY WITH LIMITATIONS. Local production posture: READY. Customer launch: PENDING EXTERNAL APPROVAL AND EVIDENCE.**

The initial audit scored hackathon 82/100, production 34/100, and startup customer-pilot 41/100. P0 remediation added Decimal/`Numeric(20, 8)` money, chained tamper-evident audits with `legacy-unverified` history, executable legal-hold-aware hard deletion, mandatory production PostgreSQL `verify-full` TLS, and MCP environment authentication.

All mock-mode cost, token, latency, quality, and savings metrics are **simulated demo data**. There were no live provider calls, independent invoices, or human ratings. VS Code Copilot host-model usage is outside CORA provider telemetry and excluded from every savings calculation.

On the frozen 18-fixture `cora-superset-v1` version 1.1.0 evaluation, compression-only moved simulated demo cost per verified success from $0.00112862 to $0.00078785 and tokens from 3,325 to 2,361 with unchanged average quality. Full CORA recorded $0.00031287 in simulated demo data, but the aggregate savings claim is suppressed because one fixture regressed 6% against a 2% gate.

## Start locally

Prerequisites: Python 3.11+, Node.js 24+, and optionally Docker.

```powershell
git clone https://github.com/sandeepsuri-ai/CORA.git
Set-Location CORA
Copy-Item .env.example .env
```

Backend:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Dashboard, in a second terminal:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:5173`; judge mode is `http://localhost:5173/demo`.

Docker demo:

```powershell
docker compose up --build --wait
```

## Optional Azure mode

Mock mode is the default. Live Azure mode was not exercised for this submission. To configure your own deployments:

```text
CORA_MODE=azure
CORA_AZURE_ENDPOINT=https://<your-resource>.openai.azure.com
CORA_AZURE_API_KEY=<key>
CORA_AZURE_DEPLOYMENT_SMALL=<small-deployment>
CORA_AZURE_DEPLOYMENT_MEDIUM=<medium-deployment>
CORA_AZURE_DEPLOYMENT_LARGE=<large-deployment>
CORA_REQUIRE_API_KEY=true
CORA_BOOTSTRAP_API_KEY=<random-value-at-least-24-characters>
```

Live provider modes fail closed when provider or API-auth settings are incomplete. See [Deployment](docs/DEPLOYMENT.md) for production TLS, certificate filenames, MCP auth, and backup/restore.

## Reproduce evidence

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_superset_benchmark_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_routing_policy_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_vaeg_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_vaeg_end_to_end_evidence --check
```

## Validate

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest

Set-Location ..\frontend
npm run build
npm run lint
npm run test:e2e

Set-Location ..
docker compose config --quiet
```

Final validation: 431 backend tests passed with 91.84% coverage; frontend build and Oxlint passed; Playwright reported 32 passes and 8 intentional project skips with no retries. A separate 20-repeat Judge proof passed 80/80 checks with no retries. The resource-bounded TLS/PostgreSQL smoke passed 50 authenticated uncached requests with 0% errors and p95 402.98 ms against the 500 ms gate.

## Documentation

- [Hackathon Submission](docs/HACKATHON_SUBMISSION.md)
- [Judge Demo Script](docs/JUDGE_DEMO_SCRIPT.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Benchmark Methodology](docs/BENCHMARK_METHODOLOGY.md)
- [Benchmark Results](docs/BENCHMARK_RESULTS.md)
- [Responsible AI](docs/RESPONSIBLE_AI.md)
- [Security and Privacy](docs/SECURITY_AND_PRIVACY.md)
- [Startup Pilot](docs/STARTUP_PILOT.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Known Limitations](docs/KNOWN_LIMITATIONS.md)
- [Release Readiness](docs/RELEASE_READINESS.md)
- [Production Hardening Report](audit/production-hardening/FINAL_REPORT.md)
- [Production Hardening Command Evidence](audit/production-hardening/COMMAND_EVIDENCE.md)
- [VAEG Current System Analysis](research/vaeg/CURRENT_SYSTEM_ANALYSIS.md)
- [VAEG Prior-Art Matrix](research/vaeg/PRIOR_ART_MATRIX.md)
- [VAEG Novelty Gate](research/vaeg/NOVELTY_GATE.md)
- [VAEG Technical Specification](research/vaeg/TECHNICAL_SPECIFICATION.md)
- [VAEG Experimental Results](research/vaeg/EXPERIMENTAL_RESULTS.md)
- [VAEG End-to-End Results](research/experiments/RESULTS.md)
- [Novelty Implementation Final Report](audit/novelty-implementation/FINAL_REPORT.md)

B1-B5 adapter runtime integration exists for LLMLingua, LiteLLM, TruLens, Semantic Router, and OTLP. Optional adapter packages are absent from the default install and every adapter defaults disabled.

## Contributing and license

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md), follow the
[Code of Conduct](CODE_OF_CONDUCT.md), and report vulnerabilities through the
private process in [SECURITY.md](SECURITY.md).

CORA is licensed under the [Apache License 2.0](LICENSE). Third-party
attributions are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).