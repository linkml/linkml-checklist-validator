"""Key templates against shapes seen in real ai-gene-review files.

GOA rows often share term, evidence and reference and differ only in
WITH/FROM (supporting_entities), qualifier, isoform, negation or extensions.
Rows the review proposes (action NEW) have no original_reference_id.
"""

import copy

import pytest

from linkml_checklist_validator.checks import coverage_errors, duplicate_messages
from linkml_checklist_validator.paths import keyed_items, render_key, template_problems

TERM = {"id": "GO:0045429", "label": "positive regulation of nitric oxide biosynthetic process"}
OLD = "{term.id}|{evidence_type}|{original_reference_id}"
PILOT = (
    "{term.id}|{evidence_type}|{original_reference_id?}|{supporting_entities?}"
    "|{qualifier?}|{isoform?}|{negated?}|{extensions[].term.id}"
)


def row(**fields):
    base = {
        "term": TERM,
        "evidence_type": "ISS",
        "original_reference_id": "GO_REF:0000024",
        "qualifier": "involved_in",
        "review": {"action": "ACCEPT", "reason": "Transferred from the rodent ortholog. " * 5},
    }
    return {**base, **fields}


# DDAH1: two ISS rows that differ only in WITH/FROM
DDAH1 = [
    row(supporting_entities=["UniProtKB:P56965"]),
    row(supporting_entities=["UniProtKB:Q9CWS0"]),
]


@pytest.mark.parametrize(
    "template,item,expected",
    [
        (
            "{supporting_entities}",
            row(supporting_entities=["UniProtKB:Q9CWS0", "MGI:MGI:1916469"]),
            "MGI:MGI:1916469,UniProtKB:Q9CWS0",
        ),
        ("{supporting_entities?}", row(), ""),
        ("{supporting_entities?}", row(supporting_entities=[]), ""),
        ("{original_reference_id?}", {"term": TERM, "evidence_type": "NAS"}, ""),
        (
            "{qualifier?}|{isoform?}|{negated?}",
            row(isoform="UniProtKB:P56965-2", negated=True),
            "involved_in|UniProtKB:P56965-2|True",
        ),
        (
            "{extensions[].term.id}",
            row(extensions=[{"term": {"id": "UBERON:0002107"}}, {"term": {"id": "CL:0000182"}}]),
            "CL:0000182,UBERON:0002107",
        ),
        ("{extensions[].term.id}", row(), ""),
    ],
)
def test_render(template, item, expected):
    assert render_key(template, item) == expected


def test_list_order_does_not_change_the_key():
    a = row(supporting_entities=["UniProtKB:P56965", "RGD:70968"])
    b = row(supporting_entities=["RGD:70968", "UniProtKB:P56965"])
    assert render_key(PILOT, a) == render_key(PILOT, b)


def test_new_row_without_reference_needs_optional_field():
    new = {"term": {"id": "GO:0019477"}, "evidence_type": "IDA", "review": {"action": "NEW"}}
    with pytest.raises(ValueError, match=r"write \{original_reference_id\?\} if it is optional"):
        render_key(OLD, new)
    assert render_key(PILOT, new) == "GO:0019477|IDA||||||"


def test_template_problems_accept_optional_and_fan_out():
    assert template_problems(PILOT) == []
    assert template_problems("{qualifier ?}") == []
    assert template_problems("{term..id?}")


def dup(rows, template):
    return duplicate_messages(keyed_items({"anns": rows}, "anns[]", template), template, "reviews")


@pytest.mark.parametrize(
    "rows,differ",
    [
        (DDAH1, "supporting_entities"),
        ([row(qualifier="enables"), row(qualifier="contributes_to")], "qualifier"),
        ([row(), row(isoform="UniProtKB:P56965-2")], "isoform"),
        ([row(), row(negated=True)], "negated"),
        (
            [
                row(extensions=[{"term": {"id": "UBERON:1"}}]),
                row(extensions=[{"term": {"id": "UBERON:2"}}]),
            ],
            "extensions[].term.id",
        ),
    ],
)
def test_collision_names_rows_and_the_field_that_differs(rows, differ):
    template = "{term.id}|{evidence_type}|{original_reference_id?}"
    [message] = dup(rows, template)
    assert message.startswith(
        "duplicate: GO:0045429|ISS|GO_REF:0000024 [reviews] is the key of anns[0], anns[1];"
    )
    assert f"they differ in: {differ}" in message
    assert f"{{{differ}?}}" in message
    # review prose differs between rows but is never suggested as a key field
    assert "review.reason" not in message
    # the pilot template tells them apart
    assert dup(rows, PILOT) == []


def test_identical_rows_stay_a_duplicate():
    [message] = dup([row(), copy.deepcopy(row())], PILOT)
    assert "identical in every short field" in message


def test_ddah1_in_the_pilot(rs, passing, artifact):
    """End to end: DDAH1-style rows give no duplicate with the pilot's key."""
    artifact = copy.deepcopy(artifact)
    ddah1 = [{**r, "review": {"action": "MODIFY", "reason": "x"}} for r in DDAH1]
    artifact["existing_annotations"] += ddah1
    errors = [e for e in coverage_errors(rs, passing, artifact) if "annotation_reviews" in e]
    assert errors == [
        "missing: GO:0045429|ISS|GO_REF:0000024|UniProtKB:P56965|involved_in||| [annotation_reviews]",
        "missing: GO:0045429|ISS|GO_REF:0000024|UniProtKB:Q9CWS0|involved_in||| [annotation_reviews]",
    ]
