"""A unit of work spanning several files: a parametrized block over files[]
with nested blocks evaluated relative to each file."""

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from linkml_checklist_validator.checks import conformance_errors, coverage_errors
from linkml_checklist_validator.cli import app
from linkml_checklist_validator.rubric import RubricSchema
from linkml_checklist_validator.skeleton import dump, skeleton

DATA = Path(__file__).parent / "data"
SCHEMA = DATA / "multi_file_rubric.yaml"


@pytest.fixture
def mrs():
    return RubricSchema(SCHEMA)


@pytest.fixture
def files(artifact_path):
    return [str(artifact_path), str(DATA / "TINY-ai-review.yaml")]


@pytest.fixture
def blank(mrs, files):
    return yaml.safe_load(dump(skeleton(mrs, mrs.load_unit(files), ", ".join(files))))


def test_schema_conforms(mrs):
    assert mrs.unit() == "files"
    assert conformance_errors(mrs) == []


def test_skeleton_nests_items_per_file(blank, files):
    assert list(blank["file_reviews"]) == files
    akain1, tiny = (blank["file_reviews"][f] for f in files)
    assert list(akain1["annotation_reviews"]) == [
        "GO:0005515|IPI|PMID:32296183",
        "GO:0008104|IDA|PMID:25653177",
        "GO:0051018|IDA|PMID:25653177",
    ]
    # the IEA ACCEPT is filtered out; the IEA REMOVE needs judgment
    assert list(tiny["annotation_reviews"]) == ["GO:0003677|IEA|GO_REF:0000002"]


def test_coverage_is_per_file(mrs, blank, files):
    tiny = blank["file_reviews"][files[1]]
    tiny["publications_checked"]["examined"] = ["GO_REF:0000044"]
    del tiny["annotation_reviews"]["GO:0003677|IEA|GO_REF:0000002"]
    errors = coverage_errors(mrs, blank, mrs.load_unit(files))
    assert f"missing: GO_REF:0000002 [file_reviews[{files[1]}].publications_checked]" in errors
    assert (
        f"missing: GO:0003677|IEA|GO_REF:0000002 [file_reviews[{files[1]}].annotation_reviews]"
        in errors
    )
    assert f"missing: PMID:25653177 [file_reviews[{files[0]}].publications_checked]" in errors


def test_missing_file_entry(mrs, blank, files):
    del blank["file_reviews"][files[1]]
    assert f"missing: {files[1]} [file_reviews]" in coverage_errors(
        mrs, blank, mrs.load_unit(files)
    )


def test_cli_takes_several_artifacts(files, tmp_path):
    out = tmp_path / "rubric.yaml"
    result = CliRunner().invoke(app, ["skeleton", str(SCHEMA), *files, "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert list(yaml.safe_load(out.read_text())["file_reviews"]) == files


def test_single_file_rubric_rejects_several_artifacts(schema_path, files):
    result = CliRunner().invoke(app, ["skeleton", str(schema_path), *files])
    assert result.exit_code == 2
    assert "reviews one artifact" in result.output
