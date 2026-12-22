## Summary

<!-- Briefly describe what this PR changes and why. -->

## Type of Change

- [ ] Bug fix (`fix`)
- [ ] New feature (`feat`)
- [ ] Refactor / performance (`refactor` / `perf`)
- [ ] CI, dependencies, or documentation (`chore` / `docs`)

## Affected Components

- [ ] `main.py` (API routes, middleware, `/health`)
- [ ] `auth_utils.py` (JWT & password hashing)
- [ ] `spatial_service.py` (PostGIS risk scoring & incidents)
- [ ] `sos_dispatcher.py` (WebSocket proximity dispatcher)
- [ ] `pubsub.py` (Redis PubSub manager)
- [ ] `simulate_sos_broadcast.py` (CLI SOS simulator)
- [ ] Docker, CI workflows, or docs

## Verification Checklist

- [ ] `ruff check --select E9,F63,F7,F82 .` passes locally
- [ ] `pytest tests/ -v --cov=. --cov-report=term-missing` passes and clears the `pyproject.toml` coverage gate
- [ ] Added or updated tests in `tests/` for new behavior or config changes
- [ ] Confirmed no `.env` files, real tokens, or production credentials are committed
- [ ] Saved modified files with LF line endings (matching `.gitattributes`)
