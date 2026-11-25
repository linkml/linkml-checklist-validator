"""The three stages of ``lcv check``. Each returns a list of plain error lines.

1. :func:`coverage_errors`: the filled rubric has exactly one entry per
   parametrized key, and coverage checks account for every value they cover.
2. :func:`validation_errors`: ``linkml validate`` against the project schema.
3. :func:`conformance_errors`: the project schema follows the LCV shapes it
   claims to implement.

>>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA, RubricSchema
>>> conformance_errors(RubricSchema(EXAMPLE_SCHEMA))
[]
"""

from collections import Counter
from typing import Any

from linkml.validator import validate

from linkml_checklist_validator.paths import keyed_items, path_problem, select, template_problems
from linkml_checklist_validator.rubric import (
    ANNOTATION_TAGS,
    CLASS_ANNOTATION_TAGS,
    LCV_NS,
    UNITS,
    RubricSchema,
    annotations,
)


def coverage_errors(rs: RubricSchema, filled: Any, artifact: Any) -> list[str]:
    """Compare the keys an artifact calls for with those a filled rubric has.

    ``artifact`` is the unit under review as :meth:`RubricSchema.unit_context`
    builds it. Paths on slots of a parametrized entry are evaluated relative to
    the item that entry is about, so a block over ``files[]`` can hold a nested
    block over each file's ``content.existing_annotations[]``.

    >>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA
    >>> rs = RubricSchema(EXAMPLE_SCHEMA)
    >>> artifact = {"existing_annotations": [
    ...     {"term": {"id": "GO:1"}, "evidence_type": "IDA", "original_reference_id": "PMID:1"}],
    ...     "references": [{"id": "PMID:1"}, {"id": "PMID:2"}]}
    >>> filled = {"annotation_reviews": {"GO:9|IDA|PMID:1": {}},
    ...           "publications_checked": {"examined": ["PMID:1"], "not_examined": []}}
    >>> for e in coverage_errors(rs, filled, artifact):
    ...     print(e)
    missing: PMID:2 [publications_checked]
    missing: GO:1|IDA|PMID:1 [annotation_reviews]
    unexpected: GO:9|IDA|PMID:1 [annotation_reviews]
    """
    return _coverage(rs, rs.rubric_class(), filled, artifact, prefix="")


def _coverage(rs: RubricSchema, cls: str, data: Any, context: Any, prefix: str) -> list[str]:
    errors = []
    data = data if isinstance(data, dict) else {}
    for slot in rs.slots(cls):
        where = f"{prefix}{slot.name}"
        value = data.get(slot.name)
        kind = rs.kind(cls, slot.name)
        ann = annotations(slot)
        if kind == "parametrized":
            pairs = keyed_items(context, ann["parametrize_over"], ann["parametrize_key"])
            items = dict(pairs)
            expected = [k for k, _ in pairs]
            for key, n in Counter(expected).items():
                if n > 1:
                    errors.append(f"duplicate: {key} [{where}] appears {n} times in the artifact")
            if value is not None and not isinstance(value, dict):
                errors.append(f"not keyed: {where} must be a mapping from key to entry")
                continue
            filled = value or {}
            errors += [
                f"missing: {k} [{where}]" for k in dict.fromkeys(expected) if k not in filled
            ]
            errors += [f"unexpected: {k} [{where}]" for k in filled if k not in expected]
            for key, entry in filled.items():
                if key in items:
                    errors += _coverage(rs, slot.range, entry, items[key], f"{where}[{key}].")
        elif kind == "check" and "coverage_over" in ann:
            covered = _covered(rs, slot.range, value)
            errors += [
                f"missing: {v} [{where}]"
                for v in dict.fromkeys(select(context, ann["coverage_over"]))
                if str(v) not in covered
            ]
        elif kind == "group":
            errors += _coverage(rs, slot.range, value, context, f"{where}.")
    return errors


def _covered(rs: RubricSchema, cls: str, check: Any) -> set[str]:
    """Values a coverage check lists as examined or not examined (with a reason)."""
    if not isinstance(check, dict):
        return set()
    roles = rs.roles(cls)
    covered = {str(v) for v in check.get(roles.get("examined")) or []}
    if "not_examined" in roles:
        item_slot = rs.roles(rs.slot(cls, roles["not_examined"]).range).get("item")
        covered |= {
            str(n.get(item_slot))
            for n in check.get(roles["not_examined"]) or []
            if isinstance(n, dict)
        }
    return covered


def validation_errors(rs: RubricSchema, filled: Any) -> list[str]:
    """Errors from validating the filled rubric with LinkML (as ``linkml validate``)."""
    report = validate(filled, rs.source, target_class=rs.rubric_class())
    return [f"invalid: {r.message}" for r in report.results]


def conformance_errors(rs: RubricSchema) -> list[str]:
    """Ways in which the project schema does not follow the LCV shapes.

    A class implementing an LCV shape must have a slot for every slot of that
    shape (by name or via ``implements``), required where LCV requires it.
    """
    errors = []
    lcv_uri = rs.sv.schema.prefixes.get("lcv")
    if lcv_uri is None or lcv_uri.prefix_reference != LCV_NS:
        errors.append(f"prefix: declare lcv: {LCV_NS}")
    if not any("Rubric" in rs.shapes(c) for c in rs.sv.all_classes()):
        errors.append("no class implements lcv:Rubric")
    for cls in rs.sv.all_classes().values():
        for target in cls.implements:
            name = rs.lcv_name(target)
            if name is not None and name not in rs.lcv.all_classes():
                errors.append(f"unknown LCV class: {target} (implemented by {cls.name})")
        errors += _shape_errors(rs, cls.name)
        errors += _class_annotation_errors(rs, cls.name)
        own = list(cls.slots) + list(cls.attributes)
        for slot_name in own:
            errors += _slot_errors(rs, cls.name, slot_name)
    return list(dict.fromkeys(errors))


def _shape_errors(rs: RubricSchema, cls: str) -> list[str]:
    errors = []
    roles = rs.roles(cls)
    for shape in sorted(rs.shapes(cls)):
        for lcv_slot in rs.lcv.class_induced_slots(shape):
            if lcv_slot.name not in roles:
                errors.append(
                    f"{cls} implements lcv:{shape} but has no slot for lcv:{lcv_slot.name}"
                )
            elif lcv_slot.required and not rs.slot(cls, roles[lcv_slot.name]).required:
                errors.append(
                    f"{cls}.{roles[lcv_slot.name]} plays lcv:{lcv_slot.name} and must be required"
                )
    if "verdict" in roles and "BooleanCheck" in rs.shapes(cls):
        verdicts = set(rs.lcv.get_enum("Verdict").permissible_values)
        enum = rs.sv.get_enum(rs.slot(cls, roles["verdict"]).range)
        if enum is None or set(enum.permissible_values) != verdicts:
            errors.append(f"{cls}.{roles['verdict']} must range over an enum of {sorted(verdicts)}")
    return errors


def _class_annotation_errors(rs: RubricSchema, cls: str) -> list[str]:
    ann = annotations(rs.sv.get_class(cls))
    errors = [
        f"unknown annotation: lcv:{tag} on class {cls}"
        for tag in sorted(set(ann) - CLASS_ANNOTATION_TAGS)
    ]
    if "unit" in ann:
        if ann["unit"] not in UNITS:
            errors.append(f"lcv:unit on {cls} must be one of {sorted(UNITS)}")
        if "Rubric" not in rs.shapes(cls):
            errors.append(f"lcv:unit on {cls} belongs on the class implementing lcv:Rubric")
    return errors


def _slot_errors(rs: RubricSchema, cls: str, slot_name: str) -> list[str]:
    errors = []
    slot = rs.slot(cls, slot_name)
    where = f"{cls}.{slot_name}"
    for target in slot.implements:
        name = rs.lcv_name(target)
        if name is not None and name not in rs.lcv.all_slots():
            errors.append(f"unknown LCV slot: {target} (implemented by {where})")
    ann = annotations(slot)
    for tag in sorted(set(ann) - ANNOTATION_TAGS):
        errors.append(f"unknown annotation: lcv:{tag} on {where}")
    for tag, enum in (("severity", "Severity"), ("check_kind", "CheckKind")):
        allowed = set(rs.lcv.get_enum(enum).permissible_values)
        if tag in ann and ann[tag] not in allowed:
            errors.append(f"lcv:{tag} on {where} must be one of {sorted(allowed)}")
    for tag in ("parametrize_over", "coverage_over"):
        if tag in ann and path_problem(ann[tag]) is not None:
            errors.append(f"lcv:{tag} on {where}: {path_problem(ann[tag])}")
    if "parametrize_key" in ann:
        errors += [
            f"lcv:parametrize_key on {where}: {p}"
            for p in template_problems(ann["parametrize_key"])
        ]
    kind = rs.kind(cls, slot_name)
    if kind == "check" and "question" not in ann:
        errors.append(f"no lcv:question on check slot {where}")
    if "coverage_over" in ann and "CoverageCheck" not in rs.shapes(slot.range):
        errors.append(f"lcv:coverage_over on {where} needs a range implementing lcv:CoverageCheck")
    if kind == "parametrized":
        if "parametrize_key" not in ann:
            errors.append(f"lcv:parametrize_over on {where} needs lcv:parametrize_key")
        if not (slot.multivalued and slot.inlined and not slot.inlined_as_list):
            errors.append(
                f"{where} is parametrized: make it multivalued, inlined, inlined_as_list: false"
            )
        if slot.range not in rs.sv.all_classes() or rs.sv.get_identifier_slot(slot.range) is None:
            errors.append(f"{where} is parametrized: its range needs an identifier slot")
    return errors
