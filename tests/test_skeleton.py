import yaml

from linkml_checklist_validator.checks import coverage_errors, unfilled_errors, validation_errors
from linkml_checklist_validator.skeleton import dump, skeleton


def test_one_entry_per_annotation_needing_judgment(rs, artifact):
    sk = skeleton(rs, artifact, "a.yaml")
    # the IEA annotation the review ACCEPTs (GO:0005829) is filtered out
    assert list(sk["annotation_reviews"]) == [
        "GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||",
        "GO:0008104|IDA|PMID:25653177||involved_in|||",
        "GO:0051018|IDA|PMID:25653177||enables|||",
    ]


def test_every_answer_is_a_placeholder(rs, artifact):
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    for entry in sk["annotation_reviews"].values():
        for check in entry.values():
            assert check["verdict"] == "FILL_IN"
            assert check["reason"].startswith("INSTRUCTIONS:")
    assert sk["literature_depth"]["answer"] == "FILL_IN"
    assert sk["publications_checked"]["examined"] == "FILL_IN"
    assert sk["reviewer"] == "FILL_IN"
    assert sk["status"] == "in_progress"
    assert sk["review_file"] == "a.yaml"


def test_untouched_stub_is_all_unfilled(rs, artifact):
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    errors = unfilled_errors(rs, sk)
    # reviewer, 5 rubric-level checks, 3 checks for each of 3 selected annotations
    assert len(errors) == 1 + 5 + 3 * 3
    assert (
        "unfilled: annotation_reviews[GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||].action_matches_reason"
        in [e.split(" (")[0] for e in errors]
    )


def test_untouched_stub_fails_plain_linkml_validate(rs, artifact):
    """Even without lcv, every check in a stub is invalid: FILL_IN is not a
    verdict or answer value, and is a string where lists are expected."""
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    errors = validation_errors(rs, sk)
    for check in [
        "review_file_validates",
        "goa_empty_explained",
        "curated_lines_weighed",
        "publications_checked",
        "literature_depth",
    ]:
        assert any(f"in /{check}" in e for e in errors), check


def test_half_filled_check_is_unfilled(rs, artifact):
    sk = yaml.safe_load(dump(skeleton(rs, artifact, "a.yaml")))
    sk["goa_empty_explained"]["verdict"] = "not_applicable"
    errors = unfilled_errors(rs, sk)
    assert "unfilled: goa_empty_explained (reason)" in errors


def test_instructions_comment_shows_example(rs, artifact):
    text = dump(skeleton(rs, artifact, "a.yaml"))
    assert (
        '# INSTRUCTIONS: FILL IN AN OBJECT LIKE {verdict: pass, reason: "<why>", evidence: '
        '[{reference_id: PMID:..., excerpt: "<quote>"}]} (verdict: pass, fail or not_applicable;'
        " a fail also needs remediation)"
    ) in text
    assert "(answer: one of abstract_only, mixed, full_text)" in text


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


def test_empty_artifact(rs):
    sk = skeleton(rs, {"existing_annotations": []}, "a.yaml")
    assert dict(sk["annotation_reviews"]) == {}
