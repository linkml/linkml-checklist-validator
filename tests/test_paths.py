import pytest

from linkml_checklist_validator.paths import keyed_items, path_problem, render_key, select


@pytest.mark.parametrize(
    "path,expected",
    [
        (
            "references[].id",
            [
                "GO_REF:0000107",
                "PMID:25653177",
                "PMID:32296183",
                "file:genes/human/AKAIN1/AKAIN1-uniprot.txt",
            ],
        ),
        ("taxon.id", ["NCBITaxon:9606"]),
        (
            "existing_annotations[].term.id",
            ["GO:0005515", "GO:0005829", "GO:0008104", "GO:0051018"],
        ),
        ("no_such_field[].id", []),
    ],
)
def test_select(artifact, path, expected):
    assert select(artifact, path) == expected


@pytest.mark.parametrize("path", ["", "a[0]", "a[*]", "a.[]", "a-b"])
def test_select_rejects_bad_paths(path):
    with pytest.raises(ValueError, match="bad path"):
        select({}, path)


def test_keyed_items(artifact):
    pairs = keyed_items(
        artifact, "existing_annotations[]", "{term.id}|{evidence_type}|{original_reference_id}"
    )
    keys = [k.key for k in pairs]
    assert [k.where for k in pairs] == [f"existing_annotations[{i}]" for i in range(4)]
    assert keys == [
        "GO:0005515|IPI|PMID:32296183",
        "GO:0005829|IEA|GO_REF:0000107",
        "GO:0008104|IDA|PMID:25653177",
        "GO:0051018|IDA|PMID:25653177",
    ]


def test_render_key_literal_text():
    assert render_key("ann:{a}/{b.c}", {"a": 1, "b": {"c": "x"}}) == "ann:1/x"


def test_render_key_rejects_objects():
    with pytest.raises(ValueError, match="must resolve to scalars or a list of scalars"):
        render_key("{xs}", {"xs": [{"a": 1}]})


@pytest.mark.parametrize(
    "path,expected",
    [
        ('existing_annotations[] | select(.review.action == "REMOVE") | .term.id', ["GO:0005515"]),
        ('existing_annotations[] | select(.evidence_type == "IEA") | .term.id', ["GO:0005829"]),
        (
            "existing_annotations[]"
            ' | select(.review.action == "ACCEPT" and .evidence_type != "IEA") | .term.id',
            ["GO:0008104"],
        ),
        (
            'existing_annotations[] | select(.review.action == "MODIFY" or .evidence_type == "IPI")'
            " | .term.id",
            ["GO:0005515", "GO:0051018"],
        ),
        (
            "existing_annotations[] | select(.no_such_field == null) | .term.id",
            ["GO:0005515", "GO:0005829", "GO:0008104", "GO:0051018"],
        ),
        (
            '.references[] | select(.id != "GO_REF:0000107") | .id',
            ["PMID:25653177", "PMID:32296183", "file:genes/human/AKAIN1/AKAIN1-uniprot.txt"],
        ),
    ],
)
def test_select_filter(artifact, path, expected):
    assert select(artifact, path) == expected


@pytest.mark.parametrize(
    "path,problem",
    [
        ("xs[] | select(.a == 1", "expected )"),
        ("xs[] | select(a == 1)", "expected .field"),
        ("xs[] | select(.a 1)", "expected == or !="),
        ("xs[] | select(.a == B)", "expected a quoted string"),
        ("xs[] | select(.a[] == 1)", "predicate fields cannot fan out"),
        ("xs[] |", "expected a field name at end"),
        ("xs[] b", "unexpected character at position 5"),
    ],
)
def test_path_problems(path, problem):
    assert problem in path_problem(path)
