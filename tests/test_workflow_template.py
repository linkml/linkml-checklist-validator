"""Run the shell step of templates/github/lcv-checklists.yml in a scratch git repo,
so the copy-paste workflow is known to work."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

TEMPLATE = Path(__file__).parents[1] / "templates" / "github" / "lcv-checklists.yml"
ARTIFACT = "genes/human/AKAIN1/AKAIN1-ai-review.yaml"
CHECKLIST = "history/genes/human/AKAIN1/2026-11-25T140000Z-claude-abc123.checklist.yaml"


def git(repo: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.org",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.org",
    }
    return subprocess.run(
        ["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def workflow():
    return yaml.safe_load(TEMPLATE.read_text())


@pytest.fixture
def repo(tmp_path, example_dir):
    """A repo whose base commit has the rubric and the artifact."""
    (tmp_path / "rubrics").mkdir()
    shutil.copy(example_dir / "gene_review_rubric.yaml", tmp_path / "rubrics")
    (tmp_path / ARTIFACT).parent.mkdir(parents=True)
    shutil.copy(example_dir / "AKAIN1-ai-review.yaml", tmp_path / ARTIFACT)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def run_step(workflow, repo: Path, enforce: bool):
    job = workflow["jobs"]["checklists"]
    step = next(s for s in job["steps"] if "run" in s)
    env = {k: v for k, v in workflow["env"].items() if "${{" not in str(v)}
    summary = repo / "summary.md"
    env.update(
        BASE_SHA=git(repo, "rev-list", "--max-parents=0", "HEAD"),
        LCV=f"{sys.executable} -m linkml_checklist_validator.cli",
        LCV_ENFORCE="true" if enforce else "false",
        GITHUB_STEP_SUMMARY=str(summary),
    )
    result = subprocess.run(
        ["bash", "-c", step["run"]],
        cwd=repo,
        capture_output=True,
        text=True,
        env={**os.environ, **env},
    )
    return result, summary.read_text() if summary.exists() else ""


def change(repo: Path, checklist: Path | None):
    artifact = repo / ARTIFACT
    artifact.write_text(artifact.read_text().replace("status: COMPLETE", "status: DRAFT"))
    if checklist is not None:
        (repo / CHECKLIST).parent.mkdir(parents=True)
        shutil.copy(checklist, repo / CHECKLIST)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "change")


def test_no_changed_artifacts(workflow, repo):
    result, _ = run_step(workflow, repo, enforce=True)
    assert result.returncode == 0
    assert "No changed artifacts" in result.stdout


def test_passing_checklist(workflow, repo, example_dir):
    change(repo, example_dir / "AKAIN1-rubric-pass.yaml")
    result, summary = run_step(workflow, repo, enforce=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK (coverage: 0, unfilled: 0, validation: 0, conformance: 0)" in result.stdout
    assert f"### ✅ lcv check: `{CHECKLIST}`" in summary


def test_failing_checklist(workflow, repo, example_dir):
    change(repo, example_dir / "AKAIN1-rubric-fail.yaml")
    result, _ = run_step(workflow, repo, enforce=True)
    assert result.returncode == 1
    assert f"::error file={CHECKLIST},line=" in result.stdout


@pytest.mark.parametrize("enforce,code,level", [(True, 1, "error"), (False, 0, "warning")])
def test_missing_checklist(workflow, repo, enforce, code, level):
    change(repo, None)
    result, summary = run_step(workflow, repo, enforce=enforce)
    assert result.returncode == code, result.stdout + result.stderr
    assert result.stdout.startswith(f"::{level} file={ARTIFACT}::no checklist")
    assert f"`{ARTIFACT}`: no checklist in `history/genes/human/AKAIN1/`" in summary


def test_warn_only_failing_checklist(workflow, repo, example_dir):
    change(repo, example_dir / "AKAIN1-rubric-fail.yaml")
    result, _ = run_step(workflow, repo, enforce=False)
    assert result.returncode == 0
    assert f"::warning file={CHECKLIST},line=" in result.stdout


def test_skill_embeds_the_template():
    skill = Path(__file__).parents[1] / ".claude" / "skills" / "setup-github-repo" / "SKILL.md"
    assert f"```yaml\n{TEMPLATE.read_text()}```" in skill.read_text()
