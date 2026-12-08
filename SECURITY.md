# Security Policy

## Reporting a Vulnerability
Please open a GitHub Security Advisory on this repository rather than filing a public issue.

## Scope & Data Hygiene
- No datasets are committed. The demo and test data are small synthetic records defined in code (`src/gridqueue/demo.py`, `src/gridqueue/api.py`, `tests/`).
- No credentials, API keys, proprietary employer code, or confidential customer records are committed to this repository. `.env` is gitignored and `.env.example` holds placeholders only. Test signing keys are generated at runtime.
- The API authenticates every request with an HS256 JWT verified against `JWT_SECRET` and refuses to start without a usable secret. Identity and role come from verified token claims, never from client-supplied headers.
- CI runs `ruff`, `pytest`, the offline demo, and `pip-audit` on every push to `main` and every pull request; the build fails if `pip-audit` reports a known vulnerability. A separate workflow runs a `gitleaks` secret scan over the full git history on every push and pull request.
- Dependabot checks Python dependencies and GitHub Actions weekly.
