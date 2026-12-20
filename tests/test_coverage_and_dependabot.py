from pathlib import Path
import tomllib

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_pyproject_toml_configures_coverage_gate():
    raw = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
    config = tomllib.loads(raw)
    run_cfg = config["tool"]["coverage"]["run"]
    report_cfg = config["tool"]["coverage"]["report"]

    assert run_cfg["source"] == ["."]
    assert "tests/*" in run_cfg["omit"]
    assert report_cfg["show_missing"] is True
    assert isinstance(report_cfg["fail_under"], (int, float))
    assert report_cfg["fail_under"] > 0


def test_ci_workflow_runs_pytest_cov():
    workflow = (ROOT_DIR / ".github" / "workflows" / "test.yml").read_text(
        encoding="utf-8"
    )
    assert "pytest-cov" in workflow
    assert "--cov=." in workflow
    assert "--cov-report=term-missing" in workflow


def test_dependabot_config_tracks_pip_and_github_actions():
    dependabot = (ROOT_DIR / ".github" / "dependabot.yml").read_text(
        encoding="utf-8"
    )
    assert "version: 2" in dependabot
    assert 'package-ecosystem: "pip"' in dependabot
    assert 'package-ecosystem: "github-actions"' in dependabot
    assert 'directory: "/"' in dependabot
    assert 'interval: "weekly"' in dependabot


def test_dependabot_limits_open_pull_requests():
    dependabot = (ROOT_DIR / ".github" / "dependabot.yml").read_text(
        encoding="utf-8"
    )
    assert dependabot.count("open-pull-requests-limit: 5") == 2
