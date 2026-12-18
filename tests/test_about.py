"""lcv:about pins what an item was judged against, and lcv check reports it stale."""

import copy
from pathlib import Path

import pytest
import yaml

from linkml_checklist_validator.checks import (
    conformance_errors,
    coverage_errors,
    unfilled_errors,
    validation_errors,
)
from linkml_checklist_validator.rubric import RubricSchema
from linkml_checklist_validator.skeleton import dump, skeleton

SCHEMA = Path(__file__).parent / "data" / "about_rubric.yaml"


@pytest.fixture
def rs():
    return RubricSchema(SCHEMA)


@pytest.fixture
def artifact():
    return {
        "terms": [
            {
                "id": "T:1",
                "label": "first disease",
                "definition": {"text": "A disease of the first kind."},
                "parents": [{"id": "T:9"}, {"id": "T:8"}],
            },
            {"id": "T:2", "label": "second disease", "parents": []},
        ]
    }


def fill(stub):
    """Answer every check in a skeleton, leaving the about fields as written."""
    data = yaml.safe_load(dump(stub))
    data.update(status="completed", filled_by="tester", timestamp="2026-12-17T10:00:00Z")
    for entry in data["terms"].values():
        for check in (entry["parents_correct"], entry["definition"]["supported"]):
            check.update(verdict="pass", reason="checked against the sources")
    return data


def test_skeleton_writes_about_first(rs, artifact):
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    entry = sk["terms"]["T:1"]
    assert list(entry)[0] == "about"
    assert entry["about"] == "first disease"
    assert entry["definition"]["about"] == "A disease of the first kind."
    # lists render sorted and comma-joined, as in keys
    assert entry["parents_correct"]["about"] == "T:8,T:9"
    assert list(entry["parents_correct"])[0] == "about"


def test_optional_field_renders_empty(rs, artifact):
    sk = skeleton(rs, artifact, "a.yaml")
    assert sk["terms"]["T:2"]["definition"]["about"] == ""
    assert sk["terms"]["T:2"]["parents_correct"]["about"] == ""


def test_about_is_not_a_placeholder(rs, artifact):
    errors = unfilled_errors(rs, fill(skeleton(rs, artifact, "a.yaml")))
    assert errors == []


def test_filled_rubric_is_clean(rs, artifact):
    filled = fill(skeleton(rs, artifact, "a.yaml"))
    assert coverage_errors(rs, filled, artifact) == []
    assert validation_errors(rs, filled) == []


@pytest.mark.parametrize(
    "edit,expected",
    [
        (
            lambda a: a["terms"][0].update(label="renamed disease"),
            "stale: terms[T:1].about is 'first disease' but the artifact now gives"
            " 'renamed disease'; re-examine the item, then copy the new about",
        ),
        (
            lambda a: a["terms"][0]["definition"].update(text="A rewritten definition."),
            "stale: terms[T:1].definition.about is 'A disease of the first kind.' but the"
            " artifact now gives 'A rewritten definition.'; re-examine the item, then copy"
            " the new about",
        ),
        (
            lambda a: a["terms"][0]["parents"].append({"id": "T:7"}),
            "stale: terms[T:1].parents_correct.about is 'T:8,T:9' but the artifact now"
            " gives 'T:7,T:8,T:9'; re-examine the item, then copy the new about",
        ),
    ],
)
def test_edited_artifact_is_stale(rs, artifact, edit, expected):
    filled = fill(skeleton(rs, artifact, "a.yaml"))
    edited = copy.deepcopy(artifact)
    edit(edited)
    assert coverage_errors(rs, filled, edited) == [expected]


def test_reordered_parents_are_not_stale(rs, artifact):
    filled = fill(skeleton(rs, artifact, "a.yaml"))
    artifact["terms"][0]["parents"].reverse()
    assert coverage_errors(rs, filled, artifact) == []


def test_missing_about_is_stale(rs, artifact):
    filled = fill(skeleton(rs, artifact, "a.yaml"))
    del filled["terms"]["T:1"]["definition"]["about"]
    [error] = coverage_errors(rs, filled, artifact)
    assert error.startswith("stale: terms[T:1].definition.about is missing; the artifact gives")
    assert error.keys == ("terms", "T:1", "definition")


def test_long_values_are_clipped_in_messages(rs, artifact):
    filled = fill(skeleton(rs, artifact, "a.yaml"))
    artifact["terms"][0]["definition"]["text"] = "word " * 40
    [error] = coverage_errors(rs, filled, artifact)
    assert "…" in error
    assert len(error) < 250


def test_late_difference_shows_in_message(rs, artifact):
    filled = fill(skeleton(rs, artifact, "a.yaml"))
    text = "A disease " + "of a very long and winding kind " * 3
    filled["terms"]["T:1"]["definition"]["about"] = text + "caused by a mutation."
    artifact["terms"][0]["definition"]["text"] = text + "caused by a variation."
    [error] = coverage_errors(rs, filled, artifact)
    assert "a mutation" in error
    assert "a variation" in error


def test_rubric_conforms(rs):
    assert conformance_errors(rs) == []


def test_about_needs_a_slot_in_the_range(tmp_path):
    schema = yaml.safe_load(SCHEMA.read_text())
    del schema["classes"]["DefinitionReview"]["attributes"]["about"]
    path = tmp_path / "rubric.yaml"
    path.write_text(yaml.safe_dump(schema))
    assert conformance_errors(RubricSchema(path)) == [
        "lcv:about on TermReview.definition needs a slot for lcv:about in DefinitionReview"
    ]


def test_bad_about_template(tmp_path):
    schema = yaml.safe_load(SCHEMA.read_text())
    schema["classes"]["TermReview"]["attributes"]["definition"]["annotations"]["lcv:about"] = (
        "{definition.text"
    )
    path = tmp_path / "rubric.yaml"
    path.write_text(yaml.safe_dump(schema))
    errors = conformance_errors(RubricSchema(path))
    assert len(errors) == 1
    assert errors[0].startswith("lcv:about on TermReview.definition: ")
