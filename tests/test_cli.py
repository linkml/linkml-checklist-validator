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
    assert "GO:0008104|IDA|PMID:25653177:" in result.output


@pytest.mark.parametrize(
    "filled,exit_code,lines",
    [
        ("AKAIN1-rubric-pass.yaml", 0, ["OK (coverage: 0, validation: 0, conformance: 0)"]),
        (
            "AKAIN1-rubric-fail.yaml",
            1,
            [
                "missing: GO:0051018|IDA|PMID:25653177 [annotation_reviews]",
                "unexpected: GO:0051018|IEA|GO_REF:0000120 [annotation_reviews]",
                "invalid: 'reviewer' is a required property in /",
                "FAIL (coverage: 3, validation: 4, conformance: 0)",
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
    assert "invalid: None is not one of ['pass', 'fail', 'not_applicable']" in result.output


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
