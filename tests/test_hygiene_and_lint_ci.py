from pathlib import Path
import tomllib

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_gitattributes_enforces_lf_line_endings():
    content = (ROOT_DIR / ".gitattributes").read_text(encoding="utf-8")
    lines = {
        line.strip()
        for line in content.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    assert "* text=auto eol=lf" in lines
    assert "*.py text eol=lf" in lines
    assert "*.yml text eol=lf" in lines
    assert "*.ps1 text eol=crlf" in lines


def test_pyproject_toml_configures_ruff_lint_rules():
    raw = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    config = tomllib.loads(raw)
    ruff_cfg = config["tool"]["ruff"]
    assert ruff_cfg["target-version"] == "py311"
    assert ruff_cfg["line-length"] == 100
    select = ruff_cfg["lint"]["select"]
    for code in ("E9", "F63", "F7", "F82"):
        assert code in select


def test_ci_workflow_includes_python_313_matrix():
    workflow = (ROOT_DIR / ".github" / "workflows" / "test.yml").read_text(
        encoding="utf-8"
    )
    assert '"3.11"' in workflow
    assert '"3.12"' in workflow
    assert '"3.13"' in workflow
    assert "pytest tests/ -v" in workflow


def test_ci_workflow_defines_ruff_lint_job():
    workflow = (ROOT_DIR / ".github" / "workflows" / "test.yml").read_text(
        encoding="utf-8"
    )
    assert "lint:" in workflow
    assert "pip install ruff" in workflow
    assert "ruff check" in workflow
