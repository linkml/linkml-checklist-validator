"""The README's five-minute example (examples/quickstart) works as shown."""

from pathlib import Path

import yaml
from typer.testing import CliRunner

from linkml_checklist_validator.cli import app

QUICKSTART = Path(__file__).parents[1] / "examples" / "quickstart"
RUBRIC = str(QUICKSTART / "rubric.yaml")
ARTIFACT = str(QUICKSTART / "summary.yaml")

runner = CliRunner()


def test_skeleton_then_check_reports_unfilled(tmp_path):
    out = tmp_path / "checklist.yaml"
    result = runner.invoke(app, ["skeleton", RUBRIC, ARTIFACT, "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert sorted(yaml.safe_load(out.read_text())["claims"]) == ["C1", "C2"]

    result = runner.invoke(app, ["check", RUBRIC, str(out), ARTIFACT])
    assert result.exit_code == 1
    lines = result.output.splitlines()
    assert "missing: doi:10.5555/example-2 [references_checked]" in lines
    assert "unfilled: claims[C1].claim_supported (verdict, reason)" in lines
    assert "FAIL (coverage: 2, unfilled: 4, validation: skipped, conformance: 0)" in lines


def test_filled_checklist_passes():
    result = runner.invoke(app, ["check", RUBRIC, str(QUICKSTART / "filled.yaml"), ARTIFACT])
    assert result.exit_code == 0, result.output
    assert "OK (coverage: 0, unfilled: 0, validation: 0, conformance: 0)" in result.output
