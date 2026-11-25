"""Build a fill-in rubric instance for one unit of work (an artifact, or several files).

Every check gets a blank verdict (or answer) and reason, and every
parametrized slot gets one entry per item its path selects. Each
check is preceded by a comment carrying its ``lcv:question``.

>>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA, RubricSchema
>>> artifact = {"existing_annotations": [
...     {"term": {"id": "GO:0005515"}, "evidence_type": "IPI", "original_reference_id": "PMID:1"}]}
>>> sk = skeleton(RubricSchema(EXAMPLE_SCHEMA), artifact, "x.yaml")
>>> sk["status"], sk["review_file"]
('in_progress', 'x.yaml')
>>> list(sk["annotation_reviews"])
['GO:0005515|IPI|PMID:1']
>>> dict(sk["annotation_reviews"]["GO:0005515|IPI|PMID:1"]["action_matches_reason"])
{'verdict': None, 'reason': None}
>>> dict(sk["publications_checked"])
{'reason': None, 'examined': [], 'not_examined': []}
"""

from datetime import datetime, timezone
from io import StringIO
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from linkml_checklist_validator.paths import keyed_items
from linkml_checklist_validator.rubric import RubricSchema, annotations

#: LCV roles left blank for the agent to fill.
BLANK_ROLES = {"verdict", "answer", "reason", "filled_by"}
#: LCV roles that start as empty lists.
LIST_ROLES = {"evidence", "examined", "not_examined"}
#: LCV roles that are only filled when needed.
OPTIONAL_ROLES = {"remediation"}
#: Order in which a check's fields are written; other fields come last.
ROLE_ORDER = ["verdict", "answer", "reason", "evidence", "examined", "not_examined"]


def skeleton(rs: RubricSchema, context: Any, subject: str) -> CommentedMap:
    """A blank rubric following the schema's rubric class.

    ``context`` is the unit as :meth:`RubricSchema.unit_context` builds it;
    entries nested in a parametrized entry are computed from that entry's item.
    """
    return _build(rs, rs.rubric_class(), context, subject, depth=0)


def _build(rs: RubricSchema, cls: str, context: Any, subject: str, depth: int) -> CommentedMap:
    out = CommentedMap()
    identifier = rs.sv.get_identifier_slot(cls)
    for slot in rs.slots(cls):
        if identifier is not None and slot.name == identifier.name:
            continue
        kind = rs.kind(cls, slot.name)
        if kind == "parametrized":
            ann = annotations(slot)
            entries = CommentedMap()
            for key, item in keyed_items(context, ann["parametrize_over"], ann["parametrize_key"]):
                entries[key] = _build(rs, slot.range, item, subject, depth + 2)
            out[str(slot.name)] = entries
        elif kind == "check":
            out[str(slot.name)] = _blank_check(rs, slot.range)
            _comment(out, str(slot.name), annotations(slot), depth)
        elif kind == "group":
            out[str(slot.name)] = _build(rs, slot.range, context, subject, depth + 1)
        else:
            role = rs.role(slot)
            if role == "status":
                out[str(slot.name)] = "in_progress"
            elif role == "subject":
                out[str(slot.name)] = subject
            elif role == "timestamp":
                out[str(slot.name)] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            elif role in BLANK_ROLES or slot.required:
                out[str(slot.name)] = None
    return out


def _blank_check(rs: RubricSchema, cls: str) -> CommentedMap:
    out = CommentedMap()

    def position(slot):
        role = rs.role(slot)
        return ROLE_ORDER.index(role) if role in ROLE_ORDER else len(ROLE_ORDER)

    for slot in sorted(rs.slots(cls), key=position):
        role = rs.role(slot)
        if role in LIST_ROLES:
            out[str(slot.name)] = []
        elif role in OPTIONAL_ROLES:
            continue
        elif role in BLANK_ROLES or slot.required:
            out[str(slot.name)] = None
    return out


def _comment(out: CommentedMap, key: str, ann: dict[str, str], depth: int) -> None:
    if "question" not in ann:
        return
    tags = ", ".join(ann[t] for t in ("severity", "check_kind") if t in ann)
    text = " ".join(ann["question"].split())
    out.yaml_set_comment_before_after_key(
        key, before=f"{text}" + (f" [{tags}]" if tags else ""), indent=2 * depth
    )


def dump(data: CommentedMap) -> str:
    """Serialize a skeleton as YAML, keeping the question comments.

    Strings that YAML would read as another type (like timestamps) are quoted:

    >>> print(dump(CommentedMap(timestamp="2026-11-25T10:00:00Z", verdict=None)), end="")
    timestamp: '2026-11-25T10:00:00Z'
    verdict:
    """
    yaml = YAML()
    yaml.width = 100
    buf = StringIO()
    yaml.dump(data, buf)
    return buf.getvalue()
