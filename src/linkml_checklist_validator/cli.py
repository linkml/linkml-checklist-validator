"""The ``lcv`` command: ``skeleton`` (alias ``stubs``), ``check`` and ``validate-schema``."""

from enum import Enum
from pathlib import Path
from typing import Annotated

import typer
import yaml

from linkml_checklist_validator.checks import (
    conformance_errors,
    coverage_errors,
    unfilled_errors,
    validation_errors,
)
from linkml_checklist_validator.report import failed, github_lines, markdown_summary, summary_line
from linkml_checklist_validator.rubric import RubricSchema
from linkml_checklist_validator.skeleton import dump, skeleton

app = typer.Typer(
    help="LinkML checklist validator: fill-in skeletons and checks for review rubrics.",
    no_args_is_help=True,
)

SchemaArg = Annotated[
    Path, typer.Argument(exists=True, dir_okay=False, help="The project's rubric schema.")
]
ArtifactsArg = Annotated[
    list[Path],
    typer.Argument(
        exists=True,
        dir_okay=False,
        help="The artifact under review; several files if the rubric has lcv:unit files.",
    ),
]
FilledArg = Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="The filled rubric.")]
OutputOpt = Annotated[
    Path | None, typer.Option("-o", "--output", help="Write here instead of stdout.")
]


def _load(path: Path):
    with path.open() as f:
        return yaml.safe_load(f)


def _unit(rs: RubricSchema, artifacts: list[Path]):
    if rs.unit() == "file" and len(artifacts) != 1:
        raise typer.BadParameter(
            f"{rs.rubric_class()} reviews one artifact; give one, or set lcv:unit: files",
            param_hint="ARTIFACTS",
        )
    return rs.load_unit(artifacts)


@app.command("skeleton")
def skeleton_cmd(
    rubric_schema: SchemaArg,
    artifacts: ArtifactsArg,
    output: OutputOpt = None,
):
    """Write a stub rubric for ARTIFACTS: one entry per parametrized key, every answer FILL_IN."""
    rs = RubricSchema(rubric_schema)
    subject = ", ".join(str(a) for a in artifacts)
    text = dump(skeleton(rs, _unit(rs, artifacts), subject))
    if output is None:
        typer.echo(text, nl=False)
    else:
        output.write_text(text)
        typer.echo(f"wrote {output}", err=True)


app.command("stubs", help="Alias of skeleton.")(skeleton_cmd)


class Format(str, Enum):
    text = "text"
    github = "github"


@app.command()
def check(
    rubric_schema: SchemaArg,
    filled: FilledArg,
    artifacts: ArtifactsArg,
    format: Annotated[
        Format, typer.Option("--format", help="text, or github for ::error annotations.")
    ] = Format.text,
    warn: Annotated[
        bool, typer.Option("--warn", help="Report problems but exit 0 (for warn-only rollout).")
    ] = False,
    summary: Annotated[
        Path | None,
        typer.Option(help='Append a markdown report here, e.g. "$GITHUB_STEP_SUMMARY".'),
    ] = None,
):
    """Check a filled rubric: coverage, unfilled placeholders, linkml validate, conformance.

    Validation is skipped while placeholders remain, so a stub reports plain
    "unfilled:" lines rather than enum and type errors.
    """
    rs = RubricSchema(rubric_schema)
    data = _load(filled)
    unfilled = unfilled_errors(rs, data)
    stages = {
        "coverage": coverage_errors(rs, data, _unit(rs, artifacts)),
        "unfilled": unfilled,
        "validation": None if unfilled else validation_errors(rs, data),
        "conformance": conformance_errors(rs),
    }
    if format == Format.github:
        lines = github_lines(stages, str(filled), str(rubric_schema), warn)
    else:
        lines = [p for problems in stages.values() for p in problems or []]
    for line in lines:
        typer.echo(line)
    typer.echo(summary_line(stages))
    if summary is not None:
        with summary.open("a") as f:
            f.write(markdown_summary(stages, str(filled), [str(a) for a in artifacts], warn))
    raise typer.Exit(1 if failed(stages) and not warn else 0)


@app.command("validate-schema")
def validate_schema(rubric_schema: SchemaArg):
    """Check a rubric schema against the LCV metamodel (the conformance stage of check)."""
    errors = conformance_errors(RubricSchema(rubric_schema))
    for line in errors:
        typer.echo(line)
    typer.echo(f"{'FAIL' if errors else 'OK'} (conformance: {len(errors)})")
    raise typer.Exit(1 if errors else 0)


if __name__ == "__main__":
    app()
