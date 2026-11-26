import copy

import pytest
from click.testing import CliRunner
from linkml.validator import Validator
from linkml.validator.cli import cli as linkml_validate

from linkml_checklist_validator.plugins import ChecklistCoveragePlugin


@pytest.fixture
def validator(schema_path):
    def make(**kwargs):
        return Validator(str(schema_path), validation_plugins=[ChecklistCoveragePlugin(**kwargs)])

    return make


def messages(report):
    return [r.message for r in report.results]


def test_passing(validator, passing, artifact_path):
    report = validator(artifact=str(artifact_path)).validate(passing, "GeneReviewRubric")
    assert messages(report) == []


def test_failing(validator, failing, artifact_path):
    report = validator(artifact=str(artifact_path)).validate(failing, "GeneReviewRubric")
    assert messages(report) == [
        "missing: PMID:32296183 [publications_checked]",
        "missing: GO:0051018|IDA|PMID:25653177||enables||| [annotation_reviews]",
        "unexpected: GO:0051018|IEA|GO_REF:0000120|ARBA:ARBA00088054,UniProtKB:G3UWD5,ensembl:ENSMUSP00000131134|enables||| [annotation_reviews]",
    ]
    assert {r.type for r in report.results} == {"lcv-coverage"}


def test_artifact_defaults_to_subject(validator, passing, example_dir, monkeypatch):
    # the example's review_file (lcv:subject) is relative to the repository root
    monkeypatch.chdir(example_dir.parents[1])
    assert messages(validator().validate(passing, "GeneReviewRubric")) == []


def test_no_artifact(validator, passing):
    rubric = copy.deepcopy(passing)
    del rubric["review_file"]
    assert messages(validator().validate(rubric, "GeneReviewRubric")) == [
        "no artifact: configure `artifact` or fill the subject slot"
    ]


@pytest.mark.parametrize(
    "filled,exit_code,expected",
    [
        ("AKAIN1-rubric-pass.yaml", 0, "No issues found"),
        (
            "AKAIN1-rubric-fail.yaml",
            1,
            "missing: GO:0051018|IDA|PMID:25653177||enables||| [annotation_reviews]",
        ),
    ],
)
def test_linkml_validate_config(example_dir, monkeypatch, filled, exit_code, expected):
    monkeypatch.chdir(example_dir.parents[1])
    config = "examples/ai-gene-review/linkml-validate-config.yaml"
    result = CliRunner().invoke(
        linkml_validate, ["--config", config, f"examples/ai-gene-review/{filled}"]
    )
    assert result.exit_code == exit_code, result.output
    assert expected in result.output


def test_unfilled_placeholders(validator, passing, artifact_path):
    rubric = copy.deepcopy(passing)
    rubric["goa_empty_explained"]["reason"] = "INSTRUCTIONS: say why"
    report = validator(artifact=str(artifact_path)).validate(rubric, "GeneReviewRubric")
    assert [(r.type, r.message) for r in report.results] == [
        ("lcv-unfilled", "unfilled: goa_empty_explained (reason)")
    ]
