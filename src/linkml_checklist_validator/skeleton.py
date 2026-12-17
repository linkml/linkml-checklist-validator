"""Build a stub rubric for one unit of work (an artifact, or several files).

Every parametrized slot gets one entry per item its path selects. Every value
the agent must supply is a deliberately invalid placeholder: ``FILL_IN``, or a
reason starting ``INSTRUCTIONS:``. An untouched stub can therefore never pass
``lcv check``, which reports each one as ``unfilled:``. Each check is preceded
by a comment carrying its ``lcv:question`` and a filled example object for its
shape.

>>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA, RubricSchema
>>> artifact = {"existing_annotations": [
...     {"term": {"id": "GO:0005515"}, "evidence_type": "IPI", "original_reference_id": "PMID:1"}]}
>>> sk = skeleton(RubricSchema(EXAMPLE_SCHEMA), artifact, "x.yaml")
>>> sk["status"], sk["review_file"], sk["reviewer"]
('in_progress', 'x.yaml', 'FILL_IN')
>>> list(sk["annotation_reviews"])
['GO:0005515|IPI|PMID:1|||||']
>>> check = sk["annotation_reviews"]["GO:0005515|IPI|PMID:1|||||"]["action_matches_reason"]
>>> check["verdict"]
'FILL_IN'
>>> print(check["reason"])
INSTRUCTIONS: say why this holds for this artifact, naming what you checked
>>> sk["publications_checked"]["examined"], sk["publications_checked"]["not_examined"]
('FILL_IN', 'FILL_IN')
"""

from datetime import datetime, timezone
from io import StringIO
from typing import Any

from linkml_runtime.linkml_model import SlotDefinition
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from linkml_checklist_validator.paths import keyed_items, render_key
from linkml_checklist_validator.rubric import RubricSchema, annotations

#: The placeholder for values the agent must supply. It is deliberately invalid
#: wherever it lands: not a verdict or answer enum value, and a string where a
#: list is expected.
FILL_IN = "FILL_IN"
#: Prefix of placeholder reasons, which carry the instructions inline.
INSTRUCTIONS = "INSTRUCTIONS:"

#: LCV roles written as FILL_IN for the agent to replace.
FILL_ROLES = {"verdict", "answer", "filled_by", "evidence", "examined", "not_examined"}
#: LCV roles that are only filled when needed.
OPTIONAL_ROLES = {"remediation"}
#: Order in which a check's fields are written; other fields come last.
ROLE_ORDER = ["verdict", "answer", "reason", "evidence", "examined", "not_examined"]


def is_placeholder(value: Any) -> bool:
    """Whether a value is a skeleton placeholder left unfilled.

    >>> is_placeholder("FILL_IN"), is_placeholder("INSTRUCTIONS: say why")
    (True, True)
    >>> is_placeholder("pass"), is_placeholder(None)
    (False, False)
    """
    return isinstance(value, str) and (value == FILL_IN or value.startswith(INSTRUCTIONS))


def skeleton(rs: RubricSchema, context: Any, subject: str) -> CommentedMap:
    """A stub rubric following the schema's rubric class.

    Every value the agent must supply is a placeholder that cannot validate.
    ``context`` is the unit as :meth:`RubricSchema.unit_context` builds it;
    entries nested in a parametrized entry are computed from that entry's item.
    """
    return _build(rs, rs.rubric_class(), context, subject, depth=0)


def _build(rs: RubricSchema, cls: str, context: Any, subject: str, depth: int) -> CommentedMap:
    out = CommentedMap()
    identifier = rs.sv.get_identifier_slot(cls)
    for slot in rs.slots(cls):
        name = str(slot.name)
        if identifier is not None and slot.name == identifier.name:
            continue
        kind = rs.kind(cls, slot.name)
        if kind == "parametrized":
            ann = annotations(slot)
            entries = CommentedMap()
            for k in keyed_items(context, ann["parametrize_over"], ann["parametrize_key"]):
                entries[k.key] = _with_about(
                    rs, slot, _build(rs, slot.range, k.item, subject, depth + 2), k.item
                )
            out[name] = entries
        elif kind == "check":
            out[name] = _with_about(rs, slot, _stub_check(rs, slot.range), context)
            shown = example(rs, slot.range)
            extra = hint(rs, slot.range)
            _comment(out, name, annotations(slot), shown + (f" ({extra})" if extra else ""), depth)
        elif kind == "group":
            out[name] = _with_about(
                rs, slot, _build(rs, slot.range, context, subject, depth + 1), context
            )
        else:
            role = rs.role(slot)
            if role == "status":
                out[name] = "in_progress"
            elif role == "subject":
                out[name] = subject
            elif role == "timestamp":
                out[name] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            elif role in FILL_ROLES or slot.required:
                out[name] = FILL_IN
    return out


def about(rs: RubricSchema, slot: SlotDefinition, context: Any) -> tuple[str, str] | None:
    """The ``about`` field a slot's ``lcv:about`` template gives for ``context``.

    Returns the name of the slot playing ``lcv:about`` in the slot's range and
    the rendered value, or None if the slot has no ``lcv:about``. The template
    is a key template, so ``{field?}`` may be empty and lists render sorted
    and comma-joined.
    """
    ann = annotations(slot)
    if "about" not in ann:
        return None
    return str(rs.roles(slot.range)["about"]), render_key(ann["about"], context)


def _with_about(rs: RubricSchema, slot: SlotDefinition, built: CommentedMap, context: Any):
    """Put the rendered ``about`` field first in a stubbed entry, check or group."""
    found = about(rs, slot, context)
    if found is not None:
        built.insert(0, *found)
    return built


def _stub_check(rs: RubricSchema, cls: str) -> CommentedMap:
    out = CommentedMap()

    def position(slot):
        role = rs.role(slot)
        return ROLE_ORDER.index(role) if role in ROLE_ORDER else len(ROLE_ORDER)

    for slot in sorted(rs.slots(cls), key=position):
        role = rs.role(slot)
        if role == "reason":
            out[str(slot.name)] = (
                f"{INSTRUCTIONS} say why this holds for this artifact, naming what you checked"
            )
        elif role in OPTIONAL_ROLES:
            continue
        elif role in FILL_ROLES or slot.required:
            out[str(slot.name)] = FILL_IN
    return out


def example(rs: RubricSchema, cls: str) -> str:
    """A filled example object for a check class, in YAML flow style.

    >>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA
    >>> rs = RubricSchema(EXAMPLE_SCHEMA)
    >>> print(example(rs, "Check"))
    {verdict: pass, reason: "<why>"}
    >>> print(example(rs, "SourcedCheck"))
    {verdict: pass, reason: "<why>", evidence: [{reference_id: PMID:..., excerpt: "<quote>"}]}
    >>> print(example(rs, "LiteratureDepthCheck"))
    {answer: abstract_only, reason: "<why>"}
    >>> print(example(rs, "PublicationCoverage"))
    {reason: "<why>", examined: [<id>], not_examined: [{item: <id>, reason: "<why not>"}]}
    """
    roles = rs.roles(cls)
    shapes = rs.shapes(cls)
    parts = []
    if "CoverageCheck" in shapes:
        parts.append(f'{roles["reason"]}: "<why>"')
        if "examined" in roles:
            parts.append(f"{roles['examined']}: [<id>]")
        if "not_examined" in roles:
            nr = rs.roles(rs.slot(cls, roles["not_examined"]).range)
            parts.append(
                f"{roles['not_examined']}: [{{{nr.get('item', 'item')}: <id>, "
                f'{nr.get("reason", "reason")}: "<why not>"}}]'
            )
        return "{" + ", ".join(parts) + "}"
    for role, value in (("verdict", "pass"), ("answer", None)):
        if role in roles:
            enum = rs.sv.get_enum(rs.slot(cls, roles[role]).range)
            first = value or (next(iter(enum.permissible_values)) if enum else "<answer>")
            parts.append(f"{roles[role]}: {first}")
    parts.append(f'{roles["reason"]}: "<why>"')
    if "evidence" in roles:
        er = rs.roles(rs.slot(cls, roles["evidence"]).range)
        parts.append(
            f"{roles['evidence']}: [{{{er.get('reference_id', 'reference_id')}: PMID:..., "
            f'{er.get("excerpt", "excerpt")}: "<quote>"}}]'
        )
    return "{" + ", ".join(parts) + "}"


def hint(rs: RubricSchema, cls: str) -> str | None:
    """The allowed values for a check's verdict or answer, as a reminder.

    >>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA
    >>> rs = RubricSchema(EXAMPLE_SCHEMA)
    >>> print(hint(rs, "Check"))
    verdict: pass, fail or not_applicable; a fail also needs remediation
    >>> print(hint(rs, "LiteratureDepthCheck"))
    answer: one of abstract_only, mixed, full_text
    """
    roles = rs.roles(cls)
    if "verdict" in roles:
        text = f"{roles['verdict']}: pass, fail or not_applicable"
        if "remediation" in roles:
            text += f"; a fail also needs {roles['remediation']}"
        return text
    if "answer" in roles:
        enum = rs.sv.get_enum(rs.slot(cls, roles["answer"]).range)
        if enum is not None:
            return f"{roles['answer']}: one of {', '.join(enum.permissible_values)}"
    return None


def _comment(out: CommentedMap, key: str, ann: dict[str, str], shown: str, depth: int) -> None:
    lines = []
    if "question" in ann:
        tags = ", ".join(ann[t] for t in ("severity", "check_kind") if t in ann)
        lines.append(" ".join(ann["question"].split()) + (f" [{tags}]" if tags else ""))
    lines.append(f"{INSTRUCTIONS} FILL IN AN OBJECT LIKE {shown}")
    out.yaml_set_comment_before_after_key(key, before="\n".join(lines), indent=2 * depth)


def dump(data: CommentedMap) -> str:
    """Serialize a skeleton as YAML, keeping the question comments.

    Strings that YAML would read as another type (like timestamps) are quoted:

    >>> print(dump(CommentedMap(timestamp="2026-11-25T10:00:00Z", verdict=FILL_IN)), end="")
    timestamp: '2026-11-25T10:00:00Z'
    verdict: FILL_IN
    """
    yaml = YAML()
    yaml.width = 100
    buf = StringIO()
    yaml.dump(data, buf)
    return buf.getvalue()
