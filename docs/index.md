# linkml-checklist-validator (LCV)

Review rubrics that AI agents (or people) fill in before submitting work, and a
validator, `lcv`, that checks them. Every answer carries a reason and, where it
matters, a checkable receipt: a verbatim quote, a file and line, a command and
its output, or an id with its label. A checklist that skips an item, leaves a
placeholder, or says "pass" without a reason fails, so it can gate a pull request.

LCV is part of the LinkML validator family, alongside
[linkml-term-validator](https://linkml.github.io/linkml-term-validator/) and
[linkml-reference-validator](https://linkml.github.io/linkml-reference-validator/).

## What LCV provides

Each project writes its own rubric as a [LinkML](https://linkml.io) schema. LCV provides:

- a metamodel, [`lcv.yaml`](metamodel/index.md), of shapes that rubric classes
  `implements:`: Rubric, BooleanCheck, EvidencedCheck, ChoiceCheck and
  CoverageCheck, plus Evidence;
- [`lcv skeleton`](cli.md#lcv-skeleton) (alias `lcv stubs`), which writes a stub
  rubric for one unit of work, with one entry per parametrized item. Every
  answer in the stub is a deliberately invalid placeholder (`FILL_IN`,
  `INSTRUCTIONS: ...`), so an untouched stub can never pass;
- [`lcv check`](cli.md#lcv-check), which checks coverage against the artifact,
  reports leftover placeholders as `unfilled:`, runs `linkml validate`, and
  checks that the schema conforms to LCV. `--format github` writes Actions
  annotations, `--summary` writes a markdown report, and `--warn` reports
  without failing;
- [`lcv validate-schema`](cli.md#lcv-validate-schema), which runs only that last
  step, so a rubric author can check a rubric schema before any filled rubric exists;
- [`ChecklistCoveragePlugin`](linkml-validate-plugin.md), the coverage check as a
  `linkml validate` plugin;
- [skills for agents](skills.md) that write rubrics, fill them in, and set LCV up
  in a repository.

## Install

```bash
pip install linkml-checklist-validator           # or: uv add linkml-checklist-validator
uvx --from linkml-checklist-validator lcv --help # or run it without installing
```

LCV needs Python 3.10 or later.

## Where to go next

- [Quickstart](quickstart.md): a five-minute example, from rubric to passing check.
- [Worked example: gene reviews](gene-review-example.md): a rubric for real
  curation data, with parametrized per-annotation checks.
- [GitHub Actions](github-actions.md): gate pull requests on filled checklists.
- [Design](design.md): the shapes, why there is one schema per rubric, and the
  decisions made along the way.
- [Prior art](prior-art.md): FHIR Questionnaire, reporting guidelines, receipts,
  and how LCV relates to linkml-data-qc.

Source, issues and releases: <https://github.com/linkml/linkml-checklist-validator>.
