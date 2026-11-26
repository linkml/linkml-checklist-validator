import copy

import pytest

from linkml_checklist_validator.checks import (
    conformance_errors,
    coverage_errors,
    unfilled_errors,
    validation_errors,
)

KEY = "GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||"


def test_passing_rubric(rs, passing, artifact):
    assert coverage_errors(rs, passing, artifact) == []
    assert validation_errors(rs, passing) == []
    assert conformance_errors(rs) == []


def test_failing_rubric(rs, failing, artifact):
    assert coverage_errors(rs, failing, artifact) == [
        "missing: PMID:32296183 [publications_checked]",
        "missing: GO:0051018|IDA|PMID:25653177||enables||| [annotation_reviews]",
        "unexpected: GO:0051018|IEA|GO_REF:0000120|ARBA:ARBA00088054,UniProtKB:G3UWD5,ensembl:ENSMUSP00000131134|enables||| [annotation_reviews]",
    ]
    assert sorted(validation_errors(rs, failing)) == sorted(
        [
            "invalid: 'excerpt' is a required property in /curated_lines_weighed/evidence/0",
            "invalid: 'reason' is a required property in /curated_lines_weighed",
            (
                "invalid: 'remediation' is a required property in "
                f"/annotation_reviews/{KEY}/action_matches_reason"
            ),
            "invalid: 'reviewer' is a required property in /",
        ]
    )


def _drop_reason(r):
    del r["annotation_reviews"][KEY]["supporting_text_not_title"]["reason"]


def _fail_without_remediation(r):
    r["annotation_reviews"][KEY]["action_matches_reason"]["verdict"] = "fail"


def _yaml_boolean_verdict(r):
    r["goa_empty_explained"]["verdict"] = True  # what an unquoted `yes` becomes


def _command_without_output(r):
    del r["review_file_validates"]["evidence"][0]["output_digest"]


def _in_progress_without_reviewer(r):
    r["status"] = "in_progress"
    del r["reviewer"]


def _fail_with_remediation(r):
    check = r["annotation_reviews"][KEY]["action_matches_reason"]
    check["verdict"] = "fail"
    check["remediation"] = "Change the action to KEEP_AS_NON_CORE."


@pytest.mark.parametrize(
    "mutate,expected",
    [
        (_drop_reason, "'reason' is a required property"),
        (_fail_without_remediation, "'remediation' is a required property"),
        (_yaml_boolean_verdict, "True is not one of ['pass', 'fail', 'not_applicable']"),
        (_command_without_output, "'output_digest' is a required property"),
        (_in_progress_without_reviewer, None),
        (_fail_with_remediation, None),
    ],
)
def test_validation(rs, passing, mutate, expected):
    rubric = copy.deepcopy(passing)
    mutate(rubric)
    errors = validation_errors(rs, rubric)
    if expected is None:
        assert errors == []
    else:
        assert any(expected in e for e in errors), errors


def test_not_examined_with_reason_counts_as_covered(rs, passing, artifact):
    rubric = copy.deepcopy(passing)
    rubric["publications_checked"]["examined"].remove("GO_REF:0000107")
    assert coverage_errors(rs, rubric, artifact) == [
        "missing: GO_REF:0000107 [publications_checked]"
    ]
    rubric["publications_checked"]["not_examined"] = [
        {"item": "GO_REF:0000107", "reason": "A method reference, not a publication with claims."}
    ]
    assert coverage_errors(rs, rubric, artifact) == []
    assert validation_errors(rs, rubric) == []


def test_duplicate_artifact_keys(rs, passing, artifact):
    artifact = copy.deepcopy(artifact)
    artifact["existing_annotations"].append(artifact["existing_annotations"][0])
    assert coverage_errors(rs, passing, artifact) == [
        f"duplicate: {KEY} [annotation_reviews] is the key of existing_annotations[0],"
        " existing_annotations[4]; they are identical in every short field,"
        " so remove the repeated row from the artifact"
    ]


def test_list_instead_of_mapping(rs, passing, artifact):
    rubric = copy.deepcopy(passing)
    rubric["annotation_reviews"] = list(rubric["annotation_reviews"].values())
    assert coverage_errors(rs, rubric, artifact) == [
        "not keyed: annotation_reviews must be a mapping from key to entry"
    ]


def test_passing_rubric_has_nothing_unfilled(rs, passing):
    assert unfilled_errors(rs, passing) == []


def test_problems_carry_keys(rs, failing, artifact):
    errors = coverage_errors(rs, failing, artifact)
    assert [e.keys for e in errors] == [
        ("publications_checked",),
        ("annotation_reviews",),
        (
            "annotation_reviews",
            "GO:0051018|IEA|GO_REF:0000120|ARBA:ARBA00088054,UniProtKB:G3UWD5,ensembl:ENSMUSP00000131134|enables|||",
        ),
    ]
    invalid = validation_errors(rs, failing)
    assert ("curated_lines_weighed", "evidence", "0") in [e.keys for e in invalid]
