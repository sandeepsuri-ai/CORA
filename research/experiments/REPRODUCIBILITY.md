# VAEG Reproducibility

## Environment record

Record OS, Python, Node, Docker, database, timestamps, package-lock/constraints hashes, fixture hashes, model/routing/evaluator config hashes, VAEG settings, and command exit codes in `audit/novelty-implementation/COMMAND_EVIDENCE.md`.

## Evidence checks

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_context_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_superset_benchmark_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_routing_policy_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_vaeg_evidence --check
.\.venv\Scripts\python.exe -m scripts.generate_vaeg_end_to_end_evidence --check
```

`--check` compares canonical bytes and never rewrites evidence.

## Test commands

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing --cov-fail-under=90

Set-Location ..\sdk\python
$env:PYTHONPATH = "src"
..\..\backend\.venv\Scripts\python.exe -m pytest tests -q

Set-Location ..\typescript
npm test

Set-Location ..\..\frontend
npm run build
npm run lint
npm run test:e2e
```

## Determinism controls

- Fixed dataset and bootstrap seeds.
- One isolated database and engine per arm.
- Static pass-probability model for experiment arms.
- Stable fixture ordering and canonical JSON sorting.
- No benchmark fixture IDs used to train learned estimates.
- No outcome-dependent threshold changes.
- All absent optional adapters are reported as not run.

## Evidence labels

- Provider/model outcomes in mock mode: `simulated_demo`.
- Local token measurement: tokenizer source recorded separately.
- Local planner duration: `measured_local`.
- Replay: `replay_estimate`.
- Live provider usage: only `provider_reported` when returned by that provider.
- VS Code Copilot host-model usage: always excluded from CORA provider economics.

## Known reproducibility limitation

The Git repository has no commits and all source files are untracked. A commit SHA cannot identify this state. Evidence therefore includes file SHA-256 hashes and generated-artifact hashes, but this is weaker than a clean version-controlled commit.
