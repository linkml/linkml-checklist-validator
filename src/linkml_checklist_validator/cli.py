"""The ``lcv`` command: ``lcv skeleton``, ``lcv check`` and ``lcv validate-schema``."""

from pathlib import Path
from typing import Annotated

import typer
import yaml

from linkml_checklist_validator.checks import conformance_errors, coverage_errors, validation_errors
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
    """Write a fill-in rubric for ARTIFACTS, one entry per parametrized key."""
    rs = RubricSchema(rubric_schema)
    subject = ", ".join(str(a) for a in artifacts)
    text = dump(skeleton(rs, _unit(rs, artifacts), subject))
    if output is None:
        typer.echo(text, nl=False)
    else:
        output.write_text(text)
        typer.echo(f"wrote {output}", err=True)


@app.command()
def check(
    rubric_schema: SchemaArg,
    filled: FilledArg,
    artifacts: ArtifactsArg,
):
    """Check a filled rubric: coverage, then linkml validate, then LCV conformance."""
    rs = RubricSchema(rubric_schema)
    data = _load(filled)
    stages = {
        "coverage": coverage_errors(rs, data, _unit(rs, artifacts)),
        "validation": validation_errors(rs, data),
        "conformance": conformance_errors(rs),
    }
    for errors in stages.values():
        for line in errors:
            typer.echo(line)
    summary = ", ".join(f"{name}: {len(errors)}" for name, errors in stages.items())
    failed = any(stages.values())
    typer.echo(f"{'FAIL' if failed else 'OK'} ({summary})")
    raise typer.Exit(1 if failed else 0)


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
