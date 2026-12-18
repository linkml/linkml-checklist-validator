"""The stages of ``lcv check``. Each returns a list of :class:`Problem` lines.

1. :func:`coverage_errors`: the filled rubric has exactly one entry per
   parametrized key, coverage checks account for every value they cover, and
   every ``about`` still matches the artifact (``stale:``).
2. :func:`unfilled_errors`: no skeleton placeholder (``FILL_IN``,
   ``INSTRUCTIONS: ...``) is left.
3. :func:`validation_errors`: ``linkml validate`` against the project schema
   (skipped by ``lcv check`` while anything is unfilled).
4. :func:`conformance_errors`: the project schema follows the LCV shapes it
   claims to implement (also ``lcv validate-schema``).

>>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA, RubricSchema
>>> conformance_errors(RubricSchema(EXAMPLE_SCHEMA))
[]
"""

import os
from typing import Any

from linkml.validator import validate

from linkml_checklist_validator.paths import (
    KeyedItem,
    distinguishing_fields,
    keyed_items,
    path_problem,
    select,
    template_fields,
    template_problems,
)
from linkml_checklist_validator.rubric import (
    ANNOTATION_TAGS,
    CLASS_ANNOTATION_TAGS,
    LCV_NS,
    UNITS,
    RubricSchema,
    annotations,
)
from linkml_checklist_validator.skeleton import about, is_placeholder


class Problem(str):
    """An error line, plus the keys locating it in the filled rubric (if any).

    >>> p = Problem("missing: X [a]", ("a",))
    >>> p == "missing: X [a]", p.keys
    (True, ('a',))
    """

    keys: tuple[str, ...]

    def __new__(cls, message: str, keys: tuple[str, ...] = ()):
        problem = super().__new__(cls, message)
        problem.keys = keys
        return problem


def coverage_errors(rs: RubricSchema, filled: Any, artifact: Any) -> list[Problem]:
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
    missing: GO:1|IDA|PMID:1||||| [annotation_reviews]
    unexpected: GO:9|IDA|PMID:1 [annotation_reviews]
    """
    return _coverage(rs, rs.rubric_class(), filled, artifact, prefix="", keys=())


def _coverage(
    rs: RubricSchema, cls: str, data: Any, context: Any, prefix: str, keys: tuple[str, ...]
) -> list[Problem]:
    errors = []
    data = data if isinstance(data, dict) else {}
    for slot in rs.slots(cls):
        where = f"{prefix}{slot.name}"
        here = (*keys, str(slot.name))
        value = data.get(slot.name)
        kind = rs.kind(cls, slot.name)
        ann = annotations(slot)
        if kind == "parametrized":
            keyed = keyed_items(context, ann["parametrize_over"], ann["parametrize_key"])
            items = {k.key: k.item for k in keyed}
            expected = [k.key for k in keyed]
            errors += [
                Problem(message, here)
                for message in duplicate_messages(keyed, ann["parametrize_key"], where)
            ]
            if value is not None and not isinstance(value, dict):
                errors.append(
                    Problem(f"not keyed: {where} must be a mapping from key to entry", here)
                )
                continue
            filled = value or {}
            errors += [
                Problem(f"missing: {k} [{where}]", here)
                for k in dict.fromkeys(expected)
                if k not in filled
            ]
            errors += [
                Problem(f"unexpected: {k} [{where}]", (*here, str(k)))
                for k in filled
                if k not in expected
            ]
            for key, entry in filled.items():
                if key in items:
                    entry_keys = (*here, str(key))
                    errors += _stale(rs, slot, entry, items[key], f"{where}[{key}]", entry_keys)
                    errors += _coverage(
                        rs, slot.range, entry, items[key], f"{where}[{key}].", entry_keys
                    )
        elif kind == "check" and "coverage_over" in ann:
            covered = _covered(rs, slot.range, value)
            errors += [
                Problem(f"missing: {v} [{where}]", here)
                for v in dict.fromkeys(select(context, ann["coverage_over"]))
                if str(v) not in covered
            ]
        elif kind == "group":
            errors += _coverage(rs, slot.range, value, context, f"{where}.", here)
        if kind in ("check", "group"):
            errors += _stale(rs, slot, value, context, where, here)
    return errors


def _stale(
    rs: RubricSchema, slot: Any, data: Any, context: Any, where: str, keys: tuple[str, ...]
) -> list[Problem]:
    """A ``stale:`` line if an item's ``about`` no longer matches the artifact.

    The ``about`` field records what the item was judged against, rendered from
    the artifact by the slot's ``lcv:about`` template. If the artifact has
    changed since, the verdict is about something else and must be redone.
    An item that is absent altogether is left to validation.
    """
    found = about(rs, slot, context)
    if found is None or not isinstance(data, dict):
        return []
    name, expected = found
    actual = data.get(name)
    if actual == expected:
        return []
    if actual is None:
        message = (
            f"stale: {where}.{name} is missing; the artifact gives {_clip(expected)!r};"
            f" judge the item against that, then copy it into {name}"
        )
    else:
        was, now = _differing(str(actual), expected)
        message = (
            f"stale: {where}.{name} is {was!r} but the artifact now gives {now!r};"
            f" re-examine the item, then copy the new {name}"
        )
    return [Problem(message, keys)]


def _clip(value: str, width: int = 60) -> str:
    """Shorten a long string for a message.

    >>> _clip("x" * 70)
    'xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx…'
    """
    return value[: width - 1] + "…" if len(value) > width else value


def _differing(was: str, now: str, width: int = 60, lead: int = 20) -> tuple[str, str]:
    """Clip two strings to the part where they first differ, for a message.

    Long values that differ late would otherwise clip to the same text. Each
    side keeps ``lead`` characters before the first difference:

    >>> _differing("Any disorder in which the cause is a variation in GENE.",
    ...            "Any disorder in which the cause is a mutation in GENE.", width=40)
    ('…hich the cause is a variation in GENE.', '…hich the cause is a mutation in GENE.')

    Short or early-differing values are left alone:

    >>> _differing("first disease", "second disease")
    ('first disease', 'second disease')
    """
    i = len(os.path.commonprefix([was, now]))
    start = max(0, i - lead) if max(len(was), len(now)) > width else 0

    def window(text: str) -> str:
        return ("…" if start else "") + _clip(text[start:], width - (1 if start else 0))

    return window(was), window(now)


def unfilled_errors(rs: RubricSchema, filled: Any) -> list[Problem]:
    """Items still holding skeleton placeholders, one line per item.

    >>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA
    >>> rs = RubricSchema(EXAMPLE_SCHEMA)
    >>> filled = {"reviewer": "FILL_IN", "annotation_reviews": {"K": {
    ...     "action_matches_reason": {"verdict": "pass", "reason": "INSTRUCTIONS: say why"}}}}
    >>> for e in unfilled_errors(rs, filled):
    ...     print(e)
    unfilled: reviewer
    unfilled: annotation_reviews[K].action_matches_reason (reason)
    """
    return _unfilled(rs, rs.rubric_class(), filled, prefix="", keys=())


def _unfilled(
    rs: RubricSchema, cls: str, data: Any, prefix: str, keys: tuple[str, ...]
) -> list[Problem]:
    errors = []
    data = data if isinstance(data, dict) else {}
    for slot in rs.slots(cls):
        where = f"{prefix}{slot.name}"
        here = (*keys, str(slot.name))
        value = data.get(slot.name)
        kind = rs.kind(cls, slot.name)
        if kind == "parametrized" and isinstance(value, dict):
            for key, entry in value.items():
                errors += _unfilled(rs, slot.range, entry, f"{where}[{key}].", (*here, str(key)))
        elif kind == "group":
            errors += _unfilled(rs, slot.range, value, f"{where}.", here)
        elif kind == "check" and isinstance(value, dict):
            fields = [str(k) for k, v in value.items() if _contains_placeholder(v)]
            if fields:
                errors.append(Problem(f"unfilled: {where} ({', '.join(fields)})", here))
        elif _contains_placeholder(value):
            errors.append(Problem(f"unfilled: {where}", here))
    return errors


def _contains_placeholder(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_placeholder(v) for v in value.values())
    if isinstance(value, list):
        return any(_contains_placeholder(v) for v in value)
    return is_placeholder(value)


def duplicate_messages(keyed: list[KeyedItem], key_template: str, where: str) -> list[str]:
    r"""One message per key that several artifact items share.

    Duplicates are a hard failure: an entry cannot say which of the rows it is
    about, and numbering them would not survive the artifact being edited.
    The message names the colliding rows and the short fields that differ
    between them, which are candidates to add to the key template.

    >>> from linkml_checklist_validator.paths import keyed_items
    >>> doc = {"anns": [
    ...     {"t": "GO:1", "with": ["UniProtKB:P56965"], "qualifier": "enables"},
    ...     {"t": "GO:2"},
    ...     {"t": "GO:1", "with": ["UniProtKB:Q9CWS0"], "qualifier": "enables"},
    ...     {"t": "GO:2"}]}
    >>> import textwrap
    >>> for m in duplicate_messages(keyed_items(doc, "anns[]", "{t}"), "{t}", "reviews"):
    ...     print(textwrap.fill(m, 88))
    duplicate: GO:1 [reviews] is the key of anns[0], anns[2]; they differ in: with (add e.g.
    {with?} to lcv:parametrize_key, using only fields that stay fixed while the artifact is
    reviewed)
    duplicate: GO:2 [reviews] is the key of anns[1], anns[3]; they are identical in every
    short field, so remove the repeated row from the artifact
    """
    groups: dict[str, list[KeyedItem]] = {}
    for k in keyed:
        groups.setdefault(k.key, []).append(k)
    messages = []
    for key, group in groups.items():
        if len(group) < 2:
            continue
        rows = ", ".join(k.where for k in group)
        differing = distinguishing_fields([k.item for k in group], template_fields(key_template))
        if differing:
            example = "|".join(f"{{{f}?}}" for f in differing[:2])
            advice = (
                f"they differ in: {', '.join(differing)}"
                f" (add e.g. {example} to lcv:parametrize_key, using only fields"
                " that stay fixed while the artifact is reviewed)"
            )
        else:
            advice = (
                "they are identical in every short field,"
                " so remove the repeated row from the artifact"
            )
        messages.append(f"duplicate: {key} [{where}] is the key of {rows}; {advice}")
    return messages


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


def validation_errors(rs: RubricSchema, filled: Any) -> list[Problem]:
    """Errors from validating the filled rubric with LinkML (as ``linkml validate``)."""
    report = validate(filled, rs.source, target_class=rs.rubric_class())
    return [
        Problem(f"invalid: {r.message}", _pointer_keys(r.message, filled)) for r in report.results
    ]


def _pointer_keys(message: str, data: Any) -> tuple[str, ...]:
    """Keys of the location a jsonschema message ends with (`` in /a/b``).

    Keys may themselves contain ``/``, so segments are rejoined greedily
    against the data.

    >>> _pointer_keys("x is bad in /a/b|c/d", {"a": {"b|c": {"d": 1}}})
    ('a', 'b|c', 'd')
    >>> _pointer_keys("x is bad in /refs/file:a/b.txt", {"refs": {"file:a/b.txt": 1}})
    ('refs', 'file:a/b.txt')
    >>> _pointer_keys("x is bad in /", {})
    ()
    """
    if " in /" not in message:
        return ()
    segments = message.rsplit(" in /", 1)[1].split("/")
    keys: list[str] = []
    node = data
    i = 0
    while i < len(segments) and segments[i]:
        for j in range(len(segments), i, -1):
            key = "/".join(segments[i:j])
            if isinstance(node, dict) and key in node:
                keys.append(key)
                node = node[key]
                i = j
                break
            if isinstance(node, list) and key.isdigit() and int(key) < len(node):
                keys.append(key)
                node = node[int(key)]
                i = j
                break
        else:
            break
    return tuple(keys)


def conformance_errors(rs: RubricSchema) -> list[Problem]:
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
    return [Problem(e) for e in dict.fromkeys(errors)]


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
    if "about" in ann:
        errors += [f"lcv:about on {where}: {p}" for p in template_problems(ann["about"])]
        if kind == "field":
            errors.append(f"lcv:about on {where} belongs on a check, group or parametrized slot")
        elif "about" not in rs.roles(slot.range):
            errors.append(f"lcv:about on {where} needs a slot for lcv:about in {slot.range}")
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
