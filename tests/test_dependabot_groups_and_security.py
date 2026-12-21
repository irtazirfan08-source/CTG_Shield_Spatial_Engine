from pathlib import Path
import re

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_dependabot_groups_pip_updates():
    dependabot = (ROOT_DIR / ".github" / "dependabot.yml").read_text(
        encoding="utf-8"
    )
    assert "groups:" in dependabot
    assert "python-dependencies:" in dependabot
    assert len(re.findall(r'(?m)^\s*-\s*"\*"\s*$', dependabot)) == 2


def test_dependabot_groups_github_actions_updates():
    dependabot = (ROOT_DIR / ".github" / "dependabot.yml").read_text(
        encoding="utf-8"
    )
    assert "github-actions-updates:" in dependabot
    assert dependabot.count("patterns:") == 2


def test_security_policy_documents_private_reporting():
    security = (ROOT_DIR / "SECURITY.md").read_text(encoding="utf-8")
    assert "# Security Policy" in security
    assert "do **not** open a public GitHub issue" in security
    assert (
        "https://github.com/irtazirfan08-source/CTG_Shield_Spatial_Engine/security/advisories/new"
        in security
    )
    assert "irtazirfan08@gmail.com" in security


def test_security_policy_covers_supported_branch_and_sla():
    security = (ROOT_DIR / "SECURITY.md").read_text(encoding="utf-8")
    assert "## Supported Versions" in security
    assert "`main` (latest)" in security
    assert "## Response Timeline" in security
    assert "Within 72 hours" in security
