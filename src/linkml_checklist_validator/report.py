"""Formatting ``lcv check`` results: plain text, GitHub annotations, markdown.

Stage results map a stage name to its problems, or to None if it was skipped.

>>> from linkml_checklist_validator.checks import Problem
>>> stages = {"coverage": [Problem("missing: K [a]", ("a",))], "validation": None}
>>> print(summary_line(stages))
FAIL (coverage: 1, validation: skipped)
>>> print(github_annotation(Problem("missing: K, x [a]"), "r.yaml", 3, warn=False))
::error file=r.yaml,line=3,title=lcv::missing: K, x [a]
"""

from typing import Any

from ruamel.yaml import YAML

from linkml_checklist_validator.checks import Problem

Stages = dict[str, list[Problem] | None]


def failed(stages: Stages) -> bool:
    return any(problems for problems in stages.values())


def summary_line(stages: Stages) -> str:
    counts = ", ".join(
        f"{name}: {'skipped' if problems is None else len(problems)}"
        for name, problems in stages.items()
    )
    return f"{'FAIL' if failed(stages) else 'OK'} ({counts})"


def line_of(doc: Any, keys: tuple[str, ...]) -> int:
    """1-based line of the deepest of ``keys`` found in a ruamel round-trip document.

    >>> doc = YAML().load("a: 1\\nb:\\n  c: 2\\n")
    >>> line_of(doc, ("b", "c")), line_of(doc, ("b", "nope")), line_of(doc, ())
    (3, 2, 1)
    """
    line = 1
    node = doc
    for key in keys:
        if hasattr(node, "lc") and isinstance(node, dict) and key in node:
            line = node.lc.key(key)[0] + 1
            node = node[key]
        elif hasattr(node, "lc") and isinstance(node, list) and key.isdigit():
            if int(key) >= len(node):
                break
            line = node.lc.item(int(key))[0] + 1
            node = node[int(key)]
        else:
            break
    return line


def _escape_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_property(text: str) -> str:
    return _escape_data(text).replace(":", "%3A").replace(",", "%2C")


def github_annotation(problem: Problem, file: str, line: int | None, warn: bool) -> str:
    """A GitHub Actions workflow command annotating ``file`` at ``line``."""
    level = "warning" if warn else "error"
    where = f"file={_escape_property(file)}"
    if line is not None:
        where += f",line={line}"
    return f"::{level} {where},title=lcv::{_escape_data(problem)}"


def github_lines(stages: Stages, filled: str, schema: str, warn: bool) -> list[str]:
    """Annotations for every problem, on the filled file (or the schema, for conformance)."""
    with open(filled) as f:
        doc = YAML().load(f)
    lines = []
    for name, problems in stages.items():
        for problem in problems or []:
            if name == "conformance":
                lines.append(github_annotation(problem, schema, None, warn))
            else:
                lines.append(github_annotation(problem, filled, line_of(doc, problem.keys), warn))
    return lines


def markdown_summary(stages: Stages, filled: str, artifacts: list[str], warn: bool) -> str:
    """A markdown report for ``$GITHUB_STEP_SUMMARY``.

    >>> stages = {"coverage": [Problem("missing: K [a]")], "validation": None}
    >>> print(markdown_summary(stages, "c.yaml", ["a.yaml"], warn=True))
    ### ⚠️ lcv check: `c.yaml`
    <BLANKLINE>
    Artifacts: `a.yaml`. Warn-only: failures do not fail the job.
    <BLANKLINE>
    | stage | problems |
    |---|---|
    | coverage | 1 |
    | validation | skipped |
    <BLANKLINE>
    - `missing: K [a]`
    <BLANKLINE>
    """
    icon = ("⚠️" if warn else "❌") if failed(stages) else "✅"
    out = [f"### {icon} lcv check: `{filled}`", ""]
    note = " Warn-only: failures do not fail the job." if warn else ""
    out += [f"Artifacts: {', '.join(f'`{a}`' for a in artifacts)}.{note}", ""]
    out += ["| stage | problems |", "|---|---|"]
    for name, problems in stages.items():
        out.append(f"| {name} | {'skipped' if problems is None else len(problems)} |")
    out.append("")
    for problems in stages.values():
        out += [f"- `{p}`" for p in problems or []]
    out.append("")
    return "\n".join(out)
