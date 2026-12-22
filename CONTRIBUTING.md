# Contributing to CTG_Shield_Spatial_Engine

Thanks for helping improve `CTG_Shield_Spatial_Engine`. Follow these steps to set up the backend, run automated checks, and open clean pull requests.

## Local Development Setup

Use Python **3.11, 3.12, or 3.13** (matches the GitHub Actions CI matrix):

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install pytest pytest-cov ruff
```

To run the full stack locally with PostgreSQL + PostGIS and Redis:

```bash
docker compose up --build -d
curl http://localhost:8000/health
```

## Running Tests & Lint Checks

Run the same checks enforced by `.github/workflows/test.yml` before pushing:

```bash
ruff check --select E9,F63,F7,F82 .
pytest tests/ -v --cov=. --cov-report=term-missing
```

Coverage thresholds and Ruff settings live in `pyproject.toml`. Do not lower `fail_under` without noting why in your pull request.

## Branch & Commit Guidelines

- Keep `main` green - create a short-lived branch for larger changes (for example, `feat/risk-scoring` or `fix/ws-timeout`).
- Follow **Conventional Commits** for clear history:
  - `feat(scope): ...` for new features or endpoints
  - `fix(scope): ...` for bug fixes
  - `chore(scope): ...` for CI, dependencies, or tooling
  - `docs(scope): ...` for documentation updates
- Save files as BOM-free UTF-8 with **LF** line endings (enforced by `.gitattributes`; `.ps1` scripts keep CRLF).

## Pull Request Checklist

- Fill out `.github/pull_request_template.md` when opening a PR.
- Add or update unit tests in `tests/` for behavioral or config changes.
- Keep secrets, API keys, and `.env` files out of commits and Docker contexts.
- Report security issues privately instead of opening a public issue (see `SECURITY.md` or GitHub Security Advisories).
