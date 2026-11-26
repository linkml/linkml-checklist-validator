"""Paths into an artifact, and key templates for parametrized rubric items.

A path is a dot-separated list of field names; a field followed by ``[]``
fans out over a list. This is the jq-style notation linkml-data-qc uses for
its aggregated paths (e.g. ``phenotypes[].phenotype_term.term``).

>>> doc = {"refs": [{"id": "PMID:1"}, {"id": "PMID:2"}], "gene": {"id": "P1"}}
>>> select(doc, "refs[].id")
['PMID:1', 'PMID:2']
>>> select(doc, "gene.id")
['P1']

A missing or null field yields nothing rather than an error, so an artifact
with no annotations simply has no keys:

>>> select({"refs": None}, "refs[].id")
[]

Stages can be piped with ``|``, as in jq, and a ``select(...)`` stage keeps
only the values its predicate holds for. A predicate compares a field of the
value (written with a leading dot) to a literal with ``==`` or ``!=``;
comparisons combine with ``and`` / ``or`` (``and`` binds tighter, no
parentheses). A missing field compares as ``null``.

>>> anns = {"anns": [
...     {"id": 1, "ev": "IEA", "review": {"action": "ACCEPT"}},
...     {"id": 2, "ev": "IDA", "review": {"action": "ACCEPT"}},
...     {"id": 3, "ev": "IEA", "review": {"action": "REMOVE"}},
...     {"id": 4, "ev": "IEA"}]}
>>> select(anns, 'anns[] | select(.review.action != "ACCEPT" or .ev != "IEA") | .id')
[2, 3, 4]
>>> select(anns, 'anns[] | select(.ev == "IEA" and .review.action == "ACCEPT") | .id')
[1]
"""

import re
from dataclasses import dataclass
from typing import Any, NamedTuple

_TOKEN = re.compile(
    r"""(?P<string>"(?:[^"\\]|\\.)*")
      | (?P<number>-?\d+(?:\.\d+)?)
      | (?P<op>==|!=)
      | (?P<list>\[\])
      | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
      | (?P<punct>[.|()])""",
    re.VERBOSE,
)
_FIELD = re.compile(r"\{([^{}]+)\}")
_LITERALS = {"true": True, "false": False, "null": None}

Fields = tuple[tuple[str, bool], ...]  # (field name, fans out over a list)


@dataclass(frozen=True)
class Comparison:
    """``.field.path == literal`` or ``!=``, as used inside ``select(...)``."""

    fields: tuple[str, ...]
    op: str
    value: Any

    def holds(self, item: Any) -> bool:
        located = _walk([("", item)], tuple((name, False) for name in self.fields))
        actual = located[0][1] if located else None
        return (actual == self.value) == (self.op == "==")


@dataclass(frozen=True)
class Path:
    """A parsed path: ``("fields", Fields)`` and ``("select", predicate)`` stages.

    A predicate is in disjunctive form: a tuple of conjunctions of comparisons.
    """

    stages: tuple[tuple[str, Any], ...]


def parse(path: str) -> Path:
    """Parse a path, raising ValueError with the first problem.

    >>> parse("a[].b").stages
    (('fields', (('a', True), ('b', False))),)
    >>> parse("a[0]")
    Traceback (most recent call last):
    ...
    ValueError: bad path 'a[0]': unexpected character at position 1
    """
    parsed, problem = _parse(path)
    if problem is not None:
        raise ValueError(problem)
    return parsed


def path_problem(path: str) -> str | None:
    """The first problem with a path, or None if it parses.

    >>> path_problem('xs[] | select(.a == "b")') is None
    True
    >>> path_problem("xs[] | select(.a = 1)")
    "bad path 'xs[] | select(.a = 1)': unexpected character at position 17"
    >>> path_problem("xs[] | select(.a[] == 1)")
    "bad path 'xs[] | select(.a[] == 1)': predicate fields cannot fan out at position 16"
    >>> print(path_problem("x|select(.a==B)"))
    bad path 'x|select(.a==B)': expected a quoted string, number, true, false or null at position 13
    """
    return _parse(path)[1]


class _Tokens:
    def __init__(self, text: str):
        self.text = text
        self.items: list[tuple[str, str, int]] = []
        self.i = 0
        self.error: str | None = None
        pos = 0
        while True:
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos >= len(text):
                return
            m = _TOKEN.match(text, pos)
            if m is None:
                self.error = f"bad path {text!r}: unexpected character at position {pos}"
                return
            self.items.append((m.lastgroup, m.group(m.lastgroup), pos))
            pos = m.end()

    def peek(self, offset: int = 0) -> tuple[str, str, int] | None:
        j = self.i + offset
        return self.items[j] if j < len(self.items) else None

    def take(self, kind: str, value: str | None = None) -> str | None:
        tok = self.peek()
        if tok is None or tok[0] != kind or (value is not None and tok[1] != value):
            return None
        self.i += 1
        return tok[1]

    def fail(self, message: str) -> str:
        tok = self.peek()
        where = f"at position {tok[2]}" if tok else "at end"
        return f"bad path {self.text!r}: {message} {where}"


def _parse(text: str) -> tuple[Path | None, str | None]:
    t = _Tokens(text)
    if t.error is not None:
        return None, t.error
    if not t.items:
        return None, f"bad path {text!r}: empty"
    stages = []
    while True:
        if (t.peek() or ())[:2] == ("name", "select") and (t.peek(1) or ())[:2] == ("punct", "("):
            t.i += 2
            pred, problem = _predicate(t)
            if problem is None and t.take("punct", ")") is None:
                problem = t.fail("expected )")
            if problem is not None:
                return None, problem
            stages.append(("select", pred))
        else:
            t.take("punct", ".")
            fields, problem = _fields(t, allow_list=True)
            if problem is not None:
                return None, problem
            stages.append(("fields", fields))
        if t.peek() is None:
            return Path(tuple(stages)), None
        if t.take("punct", "|") is None:
            return None, t.fail("unexpected character")


def _fields(t: _Tokens, allow_list: bool) -> tuple[Fields | None, str | None]:
    fields = []
    while True:
        name = t.take("name")
        if name is None:
            return None, t.fail("expected a field name")
        if t.peek() is not None and t.peek()[0] == "list":
            if not allow_list:
                return None, t.fail("predicate fields cannot fan out")
            t.i += 1
            fields.append((name, True))
        else:
            fields.append((name, False))
        if t.take("punct", ".") is None:
            return tuple(fields), None


def _predicate(t: _Tokens) -> tuple[Any, str | None]:
    disjuncts = []
    conjuncts = []
    while True:
        if t.take("punct", ".") is None:
            return None, t.fail("expected .field")
        fields, problem = _fields(t, allow_list=False)
        if problem is not None:
            return None, problem
        op = t.take("op")
        if op is None:
            return None, t.fail("expected == or !=")
        value, problem = _literal(t)
        if problem is not None:
            return None, problem
        conjuncts.append(Comparison(tuple(name for name, _ in fields), op, value))
        if t.take("name", "and") is not None:
            continue
        disjuncts.append(tuple(conjuncts))
        conjuncts = []
        if t.take("name", "or") is None:
            return tuple(disjuncts), None


def _literal(t: _Tokens) -> tuple[Any, str | None]:
    tok = t.peek()
    if tok is not None:
        kind, value, _ = tok
        if kind == "string":
            t.i += 1
            return value[1:-1].replace('\\"', '"').replace("\\\\", "\\"), None
        if kind == "number":
            t.i += 1
            return (float(value) if "." in value else int(value)), None
        if kind == "name" and value in _LITERALS:
            t.i += 1
            return _LITERALS[value], None
    return None, t.fail("expected a quoted string, number, true, false or null")


def _walk(located: list[tuple[str, Any]], fields: Fields) -> list[tuple[str, Any]]:
    """Follow fields from (location, value) pairs, extending each location."""
    for name, fans_out in fields:
        located = [
            (f"{where}.{name}" if where else name, v[name])
            for where, v in located
            if isinstance(v, dict) and v.get(name) is not None
        ]
        if fans_out:
            located = [(f"{where}[{i}]", item) for where, v in located for i, item in enumerate(v)]
    return located


def select_located(data: Any, path: str) -> list[tuple[str, Any]]:
    """Like :func:`select`, with each value's location in ``data``.

    >>> select_located({"a": [{"b": 1}, {"b": 2}, {"b": 3}]}, "a[] | select(.b != 2)")
    [('a[0]', {'b': 1}), ('a[2]', {'b': 3})]
    """
    located = [("", data)]
    for kind, stage in parse(path).stages:
        if kind == "fields":
            located = _walk(located, stage)
        else:
            located = [
                (where, v)
                for where, v in located
                if any(all(c.holds(v) for c in conj) for conj in stage)
            ]
    return located


def select(data: Any, path: str) -> list[Any]:
    """Return the values that ``path`` reaches in ``data``.

    >>> select({"a": [{"b": [1, 2]}, {"b": [3]}]}, "a[].b[]")
    [1, 2, 3]
    >>> select({"a": 1}, "a[")
    Traceback (most recent call last):
    ...
    ValueError: bad path 'a[': unexpected character at position 1
    """
    return [v for _, v in select_located(data, path)]


def render_key(template: str, item: Any) -> str:
    """Fill a key template like ``{term.id}|{evidence_type}`` from one item.

    >>> ann = {"term": {"id": "GO:0005515"}, "evidence_type": "IPI",
    ...        "supporting_entities": ["UniProtKB:Q9CWS0", "UniProtKB:P56965"]}
    >>> render_key("{term.id}|{evidence_type}", ann)
    'GO:0005515|IPI'

    A field that resolves to a list (or fans out to several values) renders
    as its values sorted and comma-separated, so the key does not depend on
    the order the list was written in:

    >>> render_key("{term.id}|{supporting_entities}", ann)
    'GO:0005515|UniProtKB:P56965,UniProtKB:Q9CWS0'

    A path that fans out with ``[]`` joins what it reaches, and renders as
    empty when it reaches nothing (a list may be empty or absent):

    >>> ann["extensions"] = [{"term": {"id": "UBERON:2"}}, {"term": {"id": "CL:1"}}]
    >>> render_key("{extensions[].term.id}", ann)
    'CL:1,UBERON:2'
    >>> render_key("{extensions[].term.id}", {})
    ''

    Any other field must resolve to something, unless it is marked optional
    with a trailing ``?``, in which case it renders as empty. Requiring the
    ``?`` keeps a misspelt field name from silently producing empty keys:

    >>> render_key("{term.id}|{original_reference_id?}", ann)
    'GO:0005515|'
    >>> render_key("{original_reference_id}", ann)  # doctest: +ELLIPSIS
    Traceback (most recent call last):
    ...
    ValueError: key field 'original_reference_id' has no value; write {original_reference_id?} ...
    """

    def fill(m: re.Match) -> str:
        field, optional = _field(m.group(1))
        values = []
        for v in select(item, field):
            values += v if isinstance(v, list) else [v]
        if any(isinstance(v, (dict, list)) for v in values):
            raise ValueError(f"key field {field!r} must resolve to scalars or a list of scalars")
        if not values and not optional and not _fans_out(field):
            raise ValueError(
                f"key field {field!r} has no value; write {{{field}?}} if it is optional"
            )
        return ",".join(sorted(str(v) for v in values))

    return _FIELD.sub(fill, template)


def _field(text: str) -> tuple[str, bool]:
    """Split a template field into its path and whether it is optional (``?``)."""
    text = text.strip()
    return (text[:-1].rstrip(), True) if text.endswith("?") else (text, False)


def _fans_out(path: str) -> bool:
    """Whether a path has a ``[]`` stage.

    >>> _fans_out("extensions[].term.id"), _fans_out("term.id")
    (True, False)
    """
    return any(
        fans_out for kind, stage in parse(path).stages if kind == "fields" for _, fans_out in stage
    )


def template_fields(template: str) -> list[str]:
    """The paths a key template reads.

    >>> template_fields("{term.id}|{original_reference_id?}")
    ['term.id', 'original_reference_id']
    """
    return [_field(f)[0] for f in _FIELD.findall(template)]


def template_problems(template: str) -> list[str]:
    """Problems with the fields of a key template.

    >>> template_problems("{term.id}|{evidence_type}|{supporting_entities?}")
    []
    >>> template_problems("{term id}")
    ["bad path 'term id': unexpected character at position 5"]
    >>> template_problems("no fields")
    ["key template 'no fields' has no {field}"]
    """
    fields = template_fields(template)
    if not fields:
        return [f"key template {template!r} has no {{field}}"]
    return [p for p in map(path_problem, fields) if p is not None]


class KeyedItem(NamedTuple):
    key: str
    item: Any
    where: str


def keyed_items(context: Any, over: str, key_template: str) -> list[KeyedItem]:
    """A :class:`KeyedItem` for every item that ``over`` selects in ``context``, in order.

    >>> doc = {"anns": [{"t": "GO:1", "e": "IDA"}, {"t": "GO:2", "e": "IEA"}]}
    >>> [k.key for k in keyed_items(doc, "anns[]", "{t}|{e}")]
    ['GO:1|IDA', 'GO:2|IEA']
    >>> keyed_items(doc, 'anns[] | select(.e != "IEA")', "{t}")
    [KeyedItem(key='GO:1', item={'t': 'GO:1', 'e': 'IDA'}, where='anns[0]')]
    """
    return [
        KeyedItem(render_key(key_template, item), item, where)
        for where, item in select_located(context, over)
    ]


def distinguishing_fields(items: list[Any], exclude: list[str], limit: int = 5) -> list[str]:
    """Short fields whose values differ between items that share a key.

    Only identifier-like values are considered: scalars and lists of scalars
    that are short and contain no whitespace. Identifiers make stable keys;
    prose does not. Fields already in the key template are left out.

    >>> rows = [
    ...     {"term": {"id": "GO:1"}, "supporting_entities": ["UniProtKB:P56965"],
    ...      "review": {"reason": "A long explanation " * 10}},
    ...     {"term": {"id": "GO:1"}, "supporting_entities": ["UniProtKB:Q9CWS0"],
    ...      "review": {"reason": "Another long explanation " * 10}}]
    >>> distinguishing_fields(rows, exclude=["term.id"])
    ['supporting_entities']

    Sub-fields of a list of objects are named as a key template reads them:

    >>> rows = [{"extensions": [{"term": {"id": "UBERON:1"}}]},
    ...         {"extensions": [{"term": {"id": "UBERON:2"}}]}]
    >>> distinguishing_fields(rows, exclude=[])
    ['extensions[].term.id']
    """
    leaves = [_leaves(item) for item in items]
    names = sorted({n for leaf in leaves for n in leaf}, key=lambda n: (n.count("."), n))
    differing = [
        n for n in names if n not in exclude and len({repr(leaf.get(n)) for leaf in leaves}) > 1
    ]
    return differing[:limit]


def _leaves(value: Any, prefix: str = "", max_len: int = 100) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(value, dict):
        for k, v in value.items():
            out |= _leaves(v, f"{prefix}{k}.", max_len)
    elif isinstance(value, list) and all(not isinstance(v, (dict, list)) for v in value):
        if len(repr(value)) <= max_len and not any(_is_prose(v) for v in value):
            out[prefix[:-1]] = sorted(map(str, value))
    elif isinstance(value, list):
        # a list of objects: one leaf per sub-field, named as a template would read it
        gathered: dict[str, list[str]] = {}
        for element in value:
            for sub, v in _leaves(element, "", max_len).items():
                gathered.setdefault(sub, []).extend(v if isinstance(v, list) else [str(v)])
        for sub, vs in gathered.items():
            if len(repr(vs)) <= max_len:
                out[f"{prefix[:-1]}[].{sub}"] = sorted(vs)
    elif not isinstance(value, list) and len(str(value)) <= max_len and not _is_prose(value):
        out[prefix[:-1]] = value
    return out


def _is_prose(value: Any) -> bool:
    return isinstance(value, str) and any(c.isspace() for c in value)
