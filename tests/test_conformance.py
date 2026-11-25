import pytest
import yaml

from linkml_checklist_validator.checks import conformance_errors
from linkml_checklist_validator.rubric import RubricSchema, metamodel


def test_metamodel_shapes():
    lcv = metamodel()
    assert lcv.class_ancestors("EvidencedCheck") == ["EvidencedCheck", "BooleanCheck", "Check"]
    assert lcv.induced_slot("reason", "CoverageCheck").required
    assert set(lcv.get_enum("Verdict").permissible_values) == {"pass", "fail", "not_applicable"}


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
            _set(RUBRIC + ["implements"], ["lcv:Rubrik"]),
            "unknown LCV class: lcv:Rubrik (implemented by GeneReviewRubric)",
        ),
        (_set(RUBRIC + ["implements"], []), "no class implements lcv:Rubric"),
        (_delete(["prefixes", "lcv"]), "prefix: declare lcv: https://w3id.org/ai4curation/lcv/"),
        (
            _delete(ATTRS + ["goa_empty_explained", "annotations", "lcv:question"]),
            "no lcv:question on check slot GeneReviewRubric.goa_empty_explained",
        ),
        (
            _set(ATTRS + ["goa_empty_explained", "annotations", "lcv:severity"], "huge"),
            "lcv:severity on GeneReviewRubric.goa_empty_explained must be one of",
        ),
        (
            _set(ATTRS + ["goa_empty_explained", "annotations", "lcv:questoin"], "typo"),
            "unknown annotation: lcv:questoin on GeneReviewRubric.goa_empty_explained",
        ),
        (
            _set(ATTRS + ["review_file", "implements"], ["lcv:subjekt"]),
            "unknown LCV slot: lcv:subjekt (implemented by GeneReviewRubric.review_file)",
        ),
        (
            _set(["slots", "reason", "required"], False),
            "Check.reason plays lcv:reason and must be required",
        ),
        (
            _delete(["classes", "Check", "slots", 2]),
            "Check implements lcv:BooleanCheck but has no slot for lcv:remediation",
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
            _delete(ATTRS + ["annotation_reviews", "annotations", "lcv:parametrize_key"]),
            "lcv:parametrize_over on GeneReviewRubric.annotation_reviews needs lcv:parametrize_key",
        ),
        (
            _set(
                ATTRS + ["literature_depth", "annotations", "lcv:coverage_over"], "references[].id"
            ),
            "lcv:coverage_over on GeneReviewRubric.literature_depth needs a range implementing",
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


@pytest.mark.parametrize(
    "mutate,expected",
    [
        (
            _set(ATTRS + ["annotation_reviews", "annotations", "lcv:parametrize_over"], "anns[*]"),
            "lcv:parametrize_over on GeneReviewRubric.annotation_reviews: bad path 'anns[*]'",
        ),
        (
            _set(
                ATTRS + ["publications_checked", "annotations", "lcv:coverage_over"],
                "references[] | select(.id = 1)",
            ),
            "lcv:coverage_over on GeneReviewRubric.publications_checked: bad path",
        ),
        (
            _set(ATTRS + ["annotation_reviews", "annotations", "lcv:parametrize_key"], "fixed"),
            "GeneReviewRubric.annotation_reviews: key template 'fixed' has no",
        ),
        (
            _set(RUBRIC + ["annotations"], {"lcv:unit": "corpus"}),
            "lcv:unit on GeneReviewRubric must be one of ['file', 'files']",
        ),
        (
            _set(["classes", "Check", "annotations"], {"lcv:unit": "files"}),
            "lcv:unit on Check belongs on the class implementing lcv:Rubric",
        ),
        (
            _set(RUBRIC + ["annotations"], {"lcv:units": "files"}),
            "unknown annotation: lcv:units on class GeneReviewRubric",
        ),
    ],
)
def test_path_and_unit_errors(schema_path, tmp_path, mutate, expected):
    test_conformance_errors(schema_path, tmp_path, mutate, expected)
