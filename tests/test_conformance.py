import pytest
import yaml

from agent_review_rubric.checks import conformance_errors
from agent_review_rubric.rubric import RubricSchema, metamodel


def test_metamodel_shapes():
    arr = metamodel()
    assert arr.class_ancestors("EvidencedCheck") == ["EvidencedCheck", "BooleanCheck", "Check"]
    assert arr.induced_slot("reason", "CoverageCheck").required
    assert set(arr.get_enum("Verdict").permissible_values) == {"pass", "fail", "not_applicable"}


def _set(path, value):
    def mutate(schema):
        target = schema
        for p in path[:-1]:
            target = target[p]
        target[path[-1]] = value

    return mutate


def _delete(path):
    def mutate(schema):
        target = schema
        for p in path[:-1]:
            target = target[p]
        del target[path[-1]]

    return mutate


RUBRIC = ["classes", "GeneReviewRubric"]
ATTRS = RUBRIC + ["attributes"]


@pytest.mark.parametrize(
    "mutate,expected",
    [
        (
            _set(RUBRIC + ["implements"], ["arr:Rubrik"]),
            "unknown ARR class: arr:Rubrik (implemented by GeneReviewRubric)",
        ),
        (_set(RUBRIC + ["implements"], []), "no class implements arr:Rubric"),
        (_delete(["prefixes", "arr"]), "prefix: declare arr: https://w3id.org/ai4curation/arr/"),
        (
            _delete(ATTRS + ["goa_empty_explained", "annotations", "arr:question"]),
            "no arr:question on check slot GeneReviewRubric.goa_empty_explained",
        ),
        (
            _set(ATTRS + ["goa_empty_explained", "annotations", "arr:severity"], "huge"),
            "arr:severity on GeneReviewRubric.goa_empty_explained must be one of",
        ),
        (
            _set(ATTRS + ["goa_empty_explained", "annotations", "arr:questoin"], "typo"),
            "unknown annotation: arr:questoin on GeneReviewRubric.goa_empty_explained",
        ),
        (
            _set(ATTRS + ["review_file", "implements"], ["arr:subjekt"]),
            "unknown ARR slot: arr:subjekt (implemented by GeneReviewRubric.review_file)",
        ),
        (
            _set(["slots", "reason", "required"], False),
            "Check.reason plays arr:reason and must be required",
        ),
        (
            _delete(["classes", "Check", "slots", 2]),
            "Check implements arr:BooleanCheck but has no slot for arr:remediation",
        ),
        (
            _set(["enums", "Verdict", "permissible_values"], {"yes": {}, "no": {}}),
            "Check.verdict must range over an enum of ['fail', 'not_applicable', 'pass']",
        ),
        (
            _set(ATTRS + ["annotation_reviews", "inlined_as_list"], True),
            "GeneReviewRubric.annotation_reviews is parametrized: make it multivalued",
        ),
        (
            _delete(ATTRS + ["annotation_reviews", "annotations", "arr:parametrize_key"]),
            "arr:parametrize_over on GeneReviewRubric.annotation_reviews needs arr:parametrize_key",
        ),
        (
            _set(
                ATTRS + ["literature_depth", "annotations", "arr:coverage_over"], "references[*].id"
            ),
            "arr:coverage_over on GeneReviewRubric.literature_depth needs a range implementing",
        ),
    ],
)
def test_conformance_errors(schema_path, tmp_path, mutate, expected):
    schema = yaml.safe_load(schema_path.read_text())
    mutate(schema)
    broken = tmp_path / "rubric.yaml"
    broken.write_text(yaml.safe_dump(schema, sort_keys=False))
    errors = conformance_errors(RubricSchema(broken))
    assert any(expected in e for e in errors), errors
