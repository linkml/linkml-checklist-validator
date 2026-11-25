import yaml

from linkml_checklist_validator.checks import coverage_errors, validation_errors
from linkml_checklist_validator.paths import artifact_keys
from linkml_checklist_validator.skeleton import dump, skeleton


def test_one_entry_per_annotation(rs, artifact):
    sk = skeleton(rs, artifact, "a.yaml")
    expected = artifact_keys(
        artifact, "existing_annotations[]", "{term.id}|{evidence_type}|{original_reference_id}"
    )
    assert list(sk["annotation_reviews"]) == expected


def test_every_check_is_blank(rs, artifact):
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    for entry in sk["annotation_reviews"].values():
        for check in entry.values():
            assert check["verdict"] is None
            assert check["reason"] is None
    assert sk["literature_depth"] == {"answer": None, "reason": None}
    assert sk["status"] == "in_progress"
    assert sk["review_file"] == "a.yaml"


def test_questions_become_comments(rs, artifact):
    text = dump(skeleton(rs, artifact, "a.yaml"))
    assert "# No supporting_text for this annotation is merely the title" in text
    assert "[critical, judgment]" in text


def test_skeleton_has_full_coverage_of_parametrized_items(rs, artifact):
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    errors = coverage_errors(rs, sk, artifact)
    assert not [e for e in errors if "annotation_reviews" in e]
    # publications are left for the agent to list, so they show up as missing
    assert "missing: PMID:25653177 [publications_checked]" in errors


def test_unfilled_skeleton_is_invalid(rs, artifact):
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    assert validation_errors(rs, sk)


def test_empty_artifact(rs):
    sk = skeleton(rs, {"existing_annotations": []}, "a.yaml")
    assert dict(sk["annotation_reviews"]) == {}
