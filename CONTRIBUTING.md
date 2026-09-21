# Contributing to CORA

Thank you for helping improve CORA. Contributions through issues, documentation,
tests, bug fixes, and focused feature proposals are welcome.

## Before you start

- Search existing issues and pull requests before opening a new one.
- Open an issue before substantial architectural or behavioral changes.
- Do not include credentials, personal data, customer data, or proprietary
  evaluation data in issues, commits, fixtures, or logs.
- Keep provider contracts neutral and keep FastAPI and MCP transports thin;
  routing behavior belongs in `backend/app/engine.py`.
- Label every mock-mode cost, token, latency, and quality metric as simulated
  demo data. Include failed and escalated attempts in totals.

## Development setup

Install the backend from the repository root:

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
```

Install the frontend dependencies:

```powershell
Set-Location frontend
npm install
```

Copy `.env.example` to `.env` only for local configuration. Never commit the
resulting `.env` file or real provider credentials.

## Validate changes

Run the checks relevant to your change before opening a pull request:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest

Set-Location ..\frontend
npm run lint
npm run build
npm run test:e2e
```

Pull requests should explain the behavior changed, include focused tests, and
update documentation when contracts or user-facing behavior change. By
submitting a contribution, you agree that it is licensed under Apache-2.0.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities
through the private process in [SECURITY.md](SECURITY.md), not a public issue.