"""Paths into an artifact, and key templates for parametrized rubric items.

A path is a dot-separated list of field names; a field followed by ``[]``
fans out over a list. This is the jq-style notation linkml-data-qc uses for
its aggregated paths (e.g. ``phenotypes[].phenotype_term.term``).

>>> doc = {"refs": [{"id": "PMID:1"}, {"id": "PMID:2"}], "gene": {"id": "P1"}}
>>> select(doc, "refs[].id")
['PMID:1', 'PMID:2']
>>> select(doc, "gene.id")
['P1']
>>> select(doc, "refs[]")
[{'id': 'PMID:1'}, {'id': 'PMID:2'}]

A missing or null field yields nothing rather than an error, so an artifact
with no annotations simply has no keys:

>>> select({"refs": None}, "refs[].id")
[]
>>> select({}, "refs[].id")
[]
"""

import re
from typing import Any

_SEGMENT = re.compile(r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?P<lst>\[\])?$")
_FIELD = re.compile(r"\{([^{}]+)\}")


def select(data: Any, path: str) -> list[Any]:
    """Return the values that ``path`` reaches in ``data``.

    >>> select({"a": [{"b": [1, 2]}, {"b": [3]}]}, "a[].b[]")
    [1, 2, 3]
    >>> select({"a": 1}, "a[")
    Traceback (most recent call last):
    ...
    ValueError: bad path segment 'a[' in 'a['
    """
    values = [data]
    for segment in path.split("."):
        m = _SEGMENT.match(segment)
        if m is None:
            raise ValueError(f"bad path segment {segment!r} in {path!r}")
        name = m.group("name")
        nxt = [v[name] for v in values if isinstance(v, dict) and v.get(name) is not None]
        if m.group("lst"):
            nxt = [item for v in nxt for item in v]
        values = nxt
    return values


def render_key(template: str, item: Any) -> str:
    """Fill a key template like ``{term.id}|{evidence_type}`` from one item.

    >>> ann = {"term": {"id": "GO:0005515"}, "evidence_type": "IPI"}
    >>> render_key("{term.id}|{evidence_type}", ann)
    'GO:0005515|IPI'

    Every field must resolve to exactly one value:

    >>> render_key("{term.label}", ann)
    Traceback (most recent call last):
    ...
    ValueError: key field 'term.label' resolves to 0 values, not 1
    """

    def fill(m: re.Match) -> str:
        values = select(item, m.group(1))
        if len(values) != 1:
            raise ValueError(f"key field {m.group(1)!r} resolves to {len(values)} values, not 1")
        return str(values[0])

    return _FIELD.sub(fill, template)


def artifact_keys(artifact: Any, over: str, key_template: str) -> list[str]:
    """Keys for every item that ``over`` selects, in artifact order.

    >>> doc = {"anns": [{"t": "GO:1", "e": "IDA"}, {"t": "GO:2", "e": "IEA"}]}
    >>> artifact_keys(doc, "anns[]", "{t}|{e}")
    ['GO:1|IDA', 'GO:2|IEA']
    """
    return [render_key(key_template, item) for item in select(artifact, over)]
