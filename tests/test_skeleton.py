import yaml

from linkml_checklist_validator.checks import coverage_errors, validation_errors
from linkml_checklist_validator.skeleton import dump, skeleton


def test_one_entry_per_annotation_needing_judgment(rs, artifact):
    sk = skeleton(rs, artifact, "a.yaml")
    # the IEA annotation the review ACCEPTs (GO:0005829) is filtered out
    assert list(sk["annotation_reviews"]) == [
        "GO:0005515|IPI|PMID:32296183",
        "GO:0008104|IDA|PMID:25653177",
        "GO:0051018|IDA|PMID:25653177",
    ]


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
