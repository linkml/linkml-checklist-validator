"""A project rubric schema, read through the ARR metamodel.

Project classes say which ARR shape they follow with ``implements:``; project
slots play an ARR role either by having the ARR slot's name or by declaring
``implements: [arr:<slot>]``.

>>> rs = RubricSchema(EXAMPLE_SCHEMA)
>>> rs.rubric_class()
'GeneReviewRubric'
>>> sorted(rs.shapes("SourcedCheck"))
['BooleanCheck', 'Check', 'EvidencedCheck']
>>> rs.roles("GeneReviewRubric")["subject"]
'review_file'
>>> rs.kind("GeneReviewRubric", "annotation_reviews")
'parametrized'
>>> rs.kind("GeneReviewRubric", "publications_checked")
'check'
>>> rs.kind("GeneReviewRubric", "status")
'field'
"""

from functools import cache
from importlib.resources import files
from pathlib import Path

from jsonasobj2 import items
from linkml_runtime import SchemaView
from linkml_runtime.linkml_model import SlotDefinition

ARR_NS = "https://w3id.org/ai4curation/arr/"
METAMODEL = Path(str(files("agent_review_rubric") / "schema" / "arr.yaml"))
EXAMPLE_SCHEMA = (
    Path(__file__).parents[2] / "examples" / "ai-gene-review" / "gene_review_rubric.yaml"
)

#: Annotation tags (without the ``arr:`` prefix) that ARR understands.
ANNOTATION_TAGS = {
    "question",
    "rationale",
    "severity",
    "check_kind",
    "definition",
    "parametrize_over",
    "parametrize_key",
    "coverage_over",
}


@cache
def metamodel() -> SchemaView:
    """The ARR metamodel.

    >>> metamodel().get_class("EvidencedCheck").is_a
    'BooleanCheck'
    """
    return SchemaView(str(METAMODEL))


def annotations(slot: SlotDefinition) -> dict[str, str]:
    """ARR annotations on a slot, keyed by tag without the ``arr:`` prefix.

    >>> rs = RubricSchema(EXAMPLE_SCHEMA)
    >>> annotations(rs.slot("GeneReviewRubric", "literature_depth"))["severity"]
    'minor'
    """
    return {
        tag.removeprefix("arr:"): str(a.value)
        for tag, a in items(slot.annotations)
        if tag.startswith("arr:")
    }


class RubricSchema:
    """A project rubric schema plus the ARR metamodel it follows."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.sv = SchemaView(str(self.path))
        self.arr = metamodel()

    def arr_name(self, curie: str) -> str | None:
        """Local name of an ``arr:`` reference, or None if it is not one.

        >>> rs = RubricSchema(EXAMPLE_SCHEMA)
        >>> rs.arr_name("arr:Rubric")
        'Rubric'
        >>> rs.arr_name("linkml:Any") is None
        True
        """
        uri = self.sv.expand_curie(curie)
        return uri.removeprefix(ARR_NS) if uri.startswith(ARR_NS) else None

    def shapes(self, cls: str) -> set[str]:
        """ARR classes that ``cls`` follows, through implements on it or its ancestors."""
        found = set()
        for ancestor in self.sv.class_ancestors(cls):
            for target in self.sv.get_class(ancestor).implements:
                name = self.arr_name(target)
                if name is not None and name in self.arr.all_classes():
                    found.update(self.arr.class_ancestors(name))
        return found

    def is_check(self, cls: str | None) -> bool:
        return cls is not None and cls in self.sv.all_classes() and "Check" in self.shapes(cls)

    def slots(self, cls: str) -> list[SlotDefinition]:
        return self.sv.class_induced_slots(cls)

    def slot(self, cls: str, slot_name: str) -> SlotDefinition:
        return self.sv.induced_slot(slot_name, cls)

    def role(self, slot: SlotDefinition) -> str | None:
        """The ARR slot this slot plays the role of, if any."""
        for target in slot.implements:
            name = self.arr_name(target)
            if name is not None:
                return name
        return slot.name if slot.name in self.arr.all_slots() else None

    def roles(self, cls: str) -> dict[str, str]:
        """Map of ARR role to the project slot name playing it in ``cls``."""
        return {self.role(s): s.name for s in self.slots(cls) if self.role(s) is not None}

    def kind(self, cls: str, slot_name: str) -> str:
        """How a slot takes part in a rubric.

        ``parametrized`` (one entry per artifact item), ``check`` (holds one
        answered item), ``group`` (a nested object of further slots) or
        ``field`` (anything else).
        """
        slot = self.slot(cls, slot_name)
        if "parametrize_over" in annotations(slot):
            return "parametrized"
        if self.is_check(slot.range):
            return "check"
        if slot.range in self.sv.all_classes() and not slot.multivalued:
            return "group"
        return "field"

    def rubric_class(self) -> str:
        """The class implementing ``arr:Rubric``; a tree_root wins if there are several."""
        candidates = [
            c.name
            for c in self.sv.all_classes().values()
            if not c.abstract and "Rubric" in self.shapes(c.name)
        ]
        if not candidates:
            raise ValueError(f"no class in {self.path} implements arr:Rubric")
        roots = [c for c in candidates if self.sv.get_class(c).tree_root]
        return (roots or candidates)[0]
