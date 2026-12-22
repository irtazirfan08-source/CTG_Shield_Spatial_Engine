from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_contributing_md_covers_setup_testing_and_lint():
    content = (ROOT_DIR / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "## Local Development Setup" in content
    assert "## Running Tests & Lint Checks" in content
    assert "pytest tests/ -v --cov=. --cov-report=term-missing" in content
    assert "ruff check --select E9,F63,F7,F82 ." in content
    assert "docker compose up --build -d" in content


def test_contributing_md_documents_commit_and_eol_conventions():
    content = (ROOT_DIR / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "## Branch & Commit Guidelines" in content
    assert "## Pull Request Checklist" in content
    assert "Conventional Commits" in content
    assert ".gitattributes" in content
    assert "LF" in content


def test_pr_template_contains_summary_change_type_and_checklist():
    content = (ROOT_DIR / ".github" / "pull_request_template.md").read_text(
        encoding="utf-8"
    )
    assert "## Summary" in content
    assert "## Type of Change" in content
    assert "## Verification Checklist" in content
    assert "- [ ]" in content


def test_pr_template_lists_core_verification_commands_and_modules():
    content = (ROOT_DIR / ".github" / "pull_request_template.md").read_text(
        encoding="utf-8"
    )
    for token in (
        "pytest",
        "ruff check",
        ".env",
        "main.py",
        "spatial_service.py",
        "sos_dispatcher.py",
        "pubsub.py",
        "auth_utils.py",
    ):
        assert token in content
