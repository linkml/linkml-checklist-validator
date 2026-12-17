"""A project rubric schema, read through the LCV metamodel.

Project classes say which LCV shape they follow with ``implements:``; project
slots play an LCV role either by having the LCV slot's name or by declaring
``implements: [lcv:<slot>]``.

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
from typing import Any

import yaml
from jsonasobj2 import items
from linkml_runtime import SchemaView
from linkml_runtime.linkml_model import Element, SchemaDefinition, SlotDefinition

LCV_NS = "https://w3id.org/ai4curation/lcv/"
METAMODEL = Path(str(files("linkml_checklist_validator") / "schema" / "lcv.yaml"))
EXAMPLE_SCHEMA = (
    Path(__file__).parents[2] / "examples" / "ai-gene-review" / "gene_review_rubric.yaml"
)

#: Annotation tags (without the ``lcv:`` prefix) that LCV understands.
ANNOTATION_TAGS = {
    "question",
    "rationale",
    "severity",
    "check_kind",
    "definition",
    "parametrize_over",
    "parametrize_key",
    "coverage_over",
    "about",
}

#: Annotation tags LCV understands on the rubric class.
CLASS_ANNOTATION_TAGS = {"unit"}

#: Values of ``lcv:unit``: one artifact (the default), or several files whose
#: paths and contents are exposed as ``files[].path`` / ``files[].content``.
UNITS = {"file", "files"}


@cache
def metamodel() -> SchemaView:
    """The LCV metamodel.

    >>> metamodel().get_class("EvidencedCheck").is_a
    'BooleanCheck'
    """
    return SchemaView(str(METAMODEL))


def annotations(element: Element) -> dict[str, str]:
    """LCV annotations on a slot or class, keyed by tag without the ``lcv:`` prefix.

    >>> rs = RubricSchema(EXAMPLE_SCHEMA)
    >>> annotations(rs.slot("GeneReviewRubric", "literature_depth"))["severity"]
    'minor'
    """
    return {
        tag.removeprefix("lcv:"): str(a.value)
        for tag, a in items(element.annotations)
        if tag.startswith("lcv:")
    }


class RubricSchema:
    """A project rubric schema plus the LCV metamodel it follows."""

    def __init__(self, schema: Path | str | SchemaView):
        """Wrap a rubric schema given as a path or an existing SchemaView.

        ``source`` is what LinkML validation is given: the path when there is
        one (so relative imports resolve), else the schema itself.
        """
        if isinstance(schema, SchemaView):
            self.sv = schema
            self.source: Path | SchemaDefinition = schema.schema
        else:
            self.sv = SchemaView(str(schema))
            self.source = Path(schema)
        self.lcv = metamodel()

    def lcv_name(self, curie: str) -> str | None:
        """Local name of an ``lcv:`` reference, or None if it is not one.

        >>> rs = RubricSchema(EXAMPLE_SCHEMA)
        >>> rs.lcv_name("lcv:Rubric")
        'Rubric'
        >>> rs.lcv_name("linkml:Any") is None
        True
        """
        uri = self.sv.expand_curie(curie)
        return uri.removeprefix(LCV_NS) if uri.startswith(LCV_NS) else None

    def shapes(self, cls: str) -> set[str]:
        """LCV classes that ``cls`` follows, through implements on it or its ancestors."""
        found = set()
        for ancestor in self.sv.class_ancestors(cls):
            for target in self.sv.get_class(ancestor).implements:
                name = self.lcv_name(target)
                if name is not None and name in self.lcv.all_classes():
                    found.update(self.lcv.class_ancestors(name))
        return found

    def is_check(self, cls: str | None) -> bool:
        return cls is not None and cls in self.sv.all_classes() and "Check" in self.shapes(cls)

    def slots(self, cls: str) -> list[SlotDefinition]:
        return self.sv.class_induced_slots(cls)

    def slot(self, cls: str, slot_name: str) -> SlotDefinition:
        return self.sv.induced_slot(slot_name, cls)

    def role(self, slot: SlotDefinition) -> str | None:
        """The LCV slot this slot plays the role of, if any."""
        for target in slot.implements:
            name = self.lcv_name(target)
            if name is not None:
                return name
        return slot.name if slot.name in self.lcv.all_slots() else None

    def roles(self, cls: str) -> dict[str, str]:
        """Map of LCV role to the project slot name playing it in ``cls``."""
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
        """The class implementing ``lcv:Rubric``; a tree_root wins if there are several."""
        candidates = [
            c.name
            for c in self.sv.all_classes().values()
            if not c.abstract and "Rubric" in self.shapes(c.name)
        ]
        if not candidates:
            raise ValueError(f"no class in {self.sv.schema.name} implements lcv:Rubric")
        roots = [c for c in candidates if self.sv.get_class(c).tree_root]
        return (roots or candidates)[0]

    def unit(self) -> str:
        """What one filled rubric is about: ``file`` (default) or ``files``.

        >>> RubricSchema(EXAMPLE_SCHEMA).unit()
        'file'
        """
        return annotations(self.sv.get_class(self.rubric_class())).get("unit", "file")

    def unit_context(self, artifacts: list[tuple[str, Any]]) -> Any:
        """The object top-level paths are evaluated against, from (path, content) pairs.

        For a single-file rubric this is the artifact's content; for
        ``lcv:unit: files`` it is ``{"files": [{"path": ..., "content": ...}]}``.

        >>> rs = RubricSchema(EXAMPLE_SCHEMA)
        >>> rs.unit_context([("a.yaml", {"id": "P1"})])
        {'id': 'P1'}
        >>> rs.unit_context([("a.yaml", {}), ("b.yaml", {})])
        Traceback (most recent call last):
        ...
        ValueError: GeneReviewRubric reviews one artifact (lcv:unit file); got 2
        """
        if self.unit() == "files":
            return {"files": [{"path": path, "content": content} for path, content in artifacts]}
        if len(artifacts) != 1:
            raise ValueError(
                f"{self.rubric_class()} reviews one artifact (lcv:unit file); got {len(artifacts)}"
            )
        return artifacts[0][1]

    def load_unit(self, paths: list[str] | list[Path]) -> Any:
        """Read the unit's YAML files and build its context (see :meth:`unit_context`)."""
        return self.unit_context([(str(p), yaml.safe_load(Path(p).read_text())) for p in paths])
