"""The ``lcv`` command: ``lcv skeleton`` and ``lcv check``."""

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
ArtifactArg = Annotated[
    Path, typer.Argument(exists=True, dir_okay=False, help="The artifact under review.")
]
FilledArg = Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="The filled rubric.")]
OutputOpt = Annotated[
    Path | None, typer.Option("-o", "--output", help="Write here instead of stdout.")
]


def _load(path: Path):
    with path.open() as f:
        return yaml.safe_load(f)


@app.command("skeleton")
def skeleton_cmd(
    rubric_schema: SchemaArg,
    artifact: ArtifactArg,
    output: OutputOpt = None,
):
    """Write a fill-in rubric for ARTIFACT, one entry per parametrized key."""
    text = dump(skeleton(RubricSchema(rubric_schema), _load(artifact), str(artifact)))
    if output is None:
        typer.echo(text, nl=False)
    else:
        output.write_text(text)
        typer.echo(f"wrote {output}", err=True)


@app.command()
def check(
    rubric_schema: SchemaArg,
    filled: FilledArg,
    artifact: ArtifactArg,
):
    """Check a filled rubric: coverage, then linkml validate, then LCV conformance."""
    rs = RubricSchema(rubric_schema)
    data = _load(filled)
    stages = {
        "coverage": coverage_errors(rs, data, _load(artifact)),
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


if __name__ == "__main__":
    app()
