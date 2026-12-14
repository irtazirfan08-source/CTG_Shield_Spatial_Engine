from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_dockerfile_exposes_port_and_healthcheck():
    dockerfile = (ROOT_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.11-slim" in dockerfile
    assert "COPY requirements.txt ." in dockerfile
    assert "EXPOSE 8000" in dockerfile
    assert "http://localhost:8000/health" in dockerfile
    assert 'CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]' in dockerfile


def test_docker_compose_wires_postgis_redis_and_api():
    compose = (ROOT_DIR / "docker-compose.yml").read_text(encoding="utf-8")
    assert "postgis/postgis:16-3.4" in compose
    assert "redis:7-alpine" in compose
    assert "DB_HOST: postgis" in compose
    assert "DATABASE_URL: postgresql://ctg_user:ctg_local_pass_2026@postgis:5432/ctg_shield" in compose
    assert "REDIS_URL: redis://redis:6379/0" in compose
    assert "condition: service_healthy" in compose


def test_dockerignore_excludes_git_and_cache_artifacts():
    dockerignore = (ROOT_DIR / ".dockerignore").read_text(encoding="utf-8")
    lines = {line.strip() for line in dockerignore.splitlines() if line.strip()}
    assert ".git" in lines
    assert "__pycache__" in lines
    assert ".pytest_cache" in lines
