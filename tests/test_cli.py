import pytest
import yaml
from typer.testing import CliRunner

from linkml_checklist_validator.cli import app

runner = CliRunner()


def test_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "skeleton" in result.output and "check" in result.output


def test_skeleton_to_file(schema_path, artifact_path, tmp_path):
    out = tmp_path / "rubric.yaml"
    result = runner.invoke(app, ["skeleton", str(schema_path), str(artifact_path), "-o", str(out)])
    assert result.exit_code == 0, result.output
    data = yaml.safe_load(out.read_text())
    assert len(data["annotation_reviews"]) == 3  # the IEA ACCEPT is filtered out


def test_skeleton_to_stdout(schema_path, artifact_path):
    result = runner.invoke(app, ["skeleton", str(schema_path), str(artifact_path)])
    assert result.exit_code == 0
    assert "GO:0008104|IDA|PMID:25653177||involved_in|||:" in result.output


@pytest.mark.parametrize(
    "filled,exit_code,lines",
    [
        (
            "AKAIN1-rubric-pass.yaml",
            0,
            ["OK (coverage: 0, unfilled: 0, validation: 0, conformance: 0)"],
        ),
        (
            "AKAIN1-rubric-fail.yaml",
            1,
            [
                "missing: GO:0051018|IDA|PMID:25653177||enables||| [annotation_reviews]",
                "unexpected: GO:0051018|IEA|GO_REF:0000120|ARBA:ARBA00088054,UniProtKB:G3UWD5,ensembl:ENSMUSP00000131134|enables||| [annotation_reviews]",
                "invalid: 'reviewer' is a required property in /",
                "FAIL (coverage: 3, unfilled: 0, validation: 4, conformance: 0)",
            ],
        ),
    ],
)
def test_check(schema_path, artifact_path, example_dir, filled, exit_code, lines):
    result = runner.invoke(
        app, ["check", str(schema_path), str(example_dir / filled), str(artifact_path)]
    )
    assert result.exit_code == exit_code, result.output
    for line in lines:
        assert line in result.output.splitlines()


def test_check_skeleton_fails(schema_path, artifact_path, tmp_path):
    out = tmp_path / "rubric.yaml"
    runner.invoke(app, ["skeleton", str(schema_path), str(artifact_path), "-o", str(out)])
    result = runner.invoke(app, ["check", str(schema_path), str(out), str(artifact_path)])
    assert result.exit_code == 1
    lines = result.output.splitlines()
    assert "unfilled: reviewer" in lines
    assert "unfilled: literature_depth (answer, reason)" in lines
    assert not [line for line in lines if line.startswith("invalid:")]
    assert lines[-1].endswith("validation: skipped, conformance: 0)")


def test_missing_file(schema_path, artifact_path):
    result = runner.invoke(app, ["check", str(schema_path), "nope.yaml", str(artifact_path)])
    assert result.exit_code == 2


def test_validate_schema_ok(schema_path):
    result = runner.invoke(app, ["validate-schema", str(schema_path)])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "OK (conformance: 0)"


def test_validate_schema_fails(schema_path, tmp_path):
    schema = yaml.safe_load(schema_path.read_text())
    del schema["classes"]["GeneReviewRubric"]["attributes"]["goa_empty_explained"]["annotations"][
        "lcv:question"
    ]
    broken = tmp_path / "rubric.yaml"
    broken.write_text(yaml.safe_dump(schema, sort_keys=False))
    result = runner.invoke(app, ["validate-schema", str(broken)])
    assert result.exit_code == 1
    assert result.output.splitlines() == [
        "no lcv:question on check slot GeneReviewRubric.goa_empty_explained",
        "FAIL (conformance: 1)",
    ]


def test_stubs_alias(schema_path, artifact_path):
    stubs = runner.invoke(app, ["stubs", str(schema_path), str(artifact_path)])
    skel = runner.invoke(app, ["skeleton", str(schema_path), str(artifact_path)])
    assert stubs.exit_code == 0
    # identical apart from the timestamp line
    strip = lambda out: [x for x in out.splitlines() if not x.startswith("timestamp:")]  # noqa: E731
    assert strip(stubs.output) == strip(skel.output)


@pytest.fixture
def fail_args(schema_path, artifact_path, example_dir):
    return [
        "check",
        str(schema_path),
        str(example_dir / "AKAIN1-rubric-fail.yaml"),
        str(artifact_path),
    ]


def test_github_format(fail_args, example_dir):
    result = runner.invoke(app, [*fail_args, "--format", "github"])
    assert result.exit_code == 1
    filled = str(example_dir / "AKAIN1-rubric-fail.yaml")
    text = (example_dir / "AKAIN1-rubric-fail.yaml").read_text().splitlines()
    lines = result.output.splitlines()
    assert all(x.startswith("::error file=") for x in lines[:-1]), lines
    remediation = next(x for x in lines if "remediation" in x)
    line_no = int(remediation.split("line=")[1].split(",")[0])
    assert text[line_no - 1].strip() == "action_matches_reason:"
    unexpected = next(x for x in lines if "unexpected:" in x)
    assert f"file={filled.replace(':', '%3A')}" in unexpected
    line_no = int(unexpected.split("line=")[1].split(",")[0])
    assert (
        text[line_no - 1].strip()
        == "GO:0051018|IEA|GO_REF:0000120|ARBA:ARBA00088054,UniProtKB:G3UWD5,ensembl:ENSMUSP00000131134|enables|||:"
    )
    assert lines[-1].startswith("FAIL (")


def test_warn_exits_zero(fail_args):
    result = runner.invoke(app, [*fail_args, "--warn", "--format", "github"])
    assert result.exit_code == 0
    assert result.output.startswith("::warning file=")


def test_summary_is_appended(fail_args, tmp_path):
    summary = tmp_path / "summary.md"
    summary.write_text("earlier\n")
    runner.invoke(app, [*fail_args, "--summary", str(summary)])
    text = summary.read_text()
    assert text.startswith("earlier\n### ❌ lcv check: ")
    assert "| unfilled | 0 |" in text
    assert "- `missing: GO:0051018|IDA|PMID:25653177||enables||| [annotation_reviews]`" in text
