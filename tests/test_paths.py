import pytest

from linkml_checklist_validator.paths import artifact_keys, render_key, select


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
    with pytest.raises(ValueError, match="bad path segment"):
        select({}, path)


def test_artifact_keys(artifact):
    keys = artifact_keys(
        artifact, "existing_annotations[]", "{term.id}|{evidence_type}|{original_reference_id}"
    )
    assert keys == [
        "GO:0005515|IPI|PMID:32296183",
        "GO:0005829|IEA|GO_REF:0000107",
        "GO:0008104|IDA|PMID:25653177",
        "GO:0051018|IDA|PMID:25653177",
    ]


def test_render_key_literal_text():
    assert render_key("ann:{a}/{b.c}", {"a": 1, "b": {"c": "x"}}) == "ann:1/x"


def test_render_key_needs_single_value():
    with pytest.raises(ValueError, match="resolves to 2 values"):
        render_key("{xs[]}", {"xs": [1, 2]})
