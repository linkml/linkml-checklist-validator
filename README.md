# linkml-checklist-validator (LCV)

[![PyPI](https://img.shields.io/pypi/v/linkml-checklist-validator.svg)](https://pypi.org/project/linkml-checklist-validator/)
[![Python versions](https://img.shields.io/pypi/pyversions/linkml-checklist-validator.svg)](https://pypi.org/project/linkml-checklist-validator/)
[![CI](https://github.com/linkml/linkml-checklist-validator/actions/workflows/main.yaml/badge.svg)](https://github.com/linkml/linkml-checklist-validator/actions/workflows/main.yaml)
[![Docs](https://img.shields.io/badge/docs-linkml.github.io-blue)](https://linkml.github.io/linkml-checklist-validator/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/linkml/linkml-checklist-validator/blob/main/LICENSE)

Review rubrics that AI agents (or people) fill in before submitting work, and a
validator, `lcv`, that checks them. Every answer carries a reason and, where it
matters, a checkable receipt: a verbatim quote, a file and line, a command and
its output, or an id with its label. A checklist that skips an item, leaves a
placeholder, or says "pass" without a reason fails, so it can gate a pull request.

LCV is part of the LinkML validator family, alongside
[linkml-term-validator](https://github.com/linkml/linkml-term-validator) and
[linkml-reference-validator](https://github.com/linkml/linkml-reference-validator).

Each project writes its own rubric as a [LinkML](https://linkml.io) schema. LCV provides:

- a metamodel, [`lcv.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/src/linkml_checklist_validator/schema/lcv.yaml),
  of shapes that rubric classes `implements:`: Rubric, BooleanCheck,
  EvidencedCheck, ChoiceCheck and CoverageCheck, plus Evidence;
- `lcv skeleton` (alias `lcv stubs`), which writes a stub rubric for one unit of
  work, with one entry per parametrized item. Every answer in the stub is a
  deliberately invalid placeholder (`FILL_IN`, `INSTRUCTIONS: ...`), so an
  untouched stub can never pass;
- `lcv check`, which checks coverage against the artifact, reports leftover
  placeholders as `unfilled:`, runs `linkml validate`, and checks that the
  schema conforms to LCV. `--format github` writes Actions annotations,
  `--summary` writes a markdown report, and `--warn` reports without failing;
- `lcv validate-schema`, which runs only that last step, so a rubric author
  can check a rubric schema before any filled rubric exists;
- `ChecklistCoveragePlugin`, the coverage check as a `linkml validate` plugin;
- [skills for agents](#skills-for-agents) that write rubrics, fill them in, and
  set LCV up in a repository.

## Install

```bash
pip install linkml-checklist-validator           # or: uv add linkml-checklist-validator
uvx --from linkml-checklist-validator lcv --help # or run it without installing
```

LCV needs Python 3.10 or later.

## Five-minute example

The files are in
[`examples/quickstart/`](https://github.com/linkml/linkml-checklist-validator/tree/main/examples/quickstart).
The artifact is a short literature summary an agent wrote
([`summary.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/quickstart/summary.yaml);
its DOIs are placeholders):

```yaml
title: Sleep in fruit flies
claims:
  - id: C1
    text: Flies show a sleep-like resting state.
    reference: doi:10.5555/example-1
  - id: C2
    text: Flies deprived of rest later rest more.
    reference: doi:10.5555/example-1
references:
  - id: doi:10.5555/example-1
  - id: doi:10.5555/example-2
```

**1. Write a rubric.** It is an ordinary LinkML schema whose classes implement
LCV shapes. The two items that matter in
[`rubric.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/quickstart/rubric.yaml):
every reference must be accounted for, and every claim gets its own check.

```yaml
      references_checked:
        range: Coverage           # implements lcv:CoverageCheck
        annotations:
          lcv:question: Every reference was read, or its omission explained.
          lcv:coverage_over: references[].id
      claims:
        range: ClaimReview        # one entry per claim, keyed by its id
        annotations:
          lcv:parametrize_over: claims[]
          lcv:parametrize_key: "{id}"
```

**2. Generate the skeleton** the agent fills in:

```console
$ lcv skeleton rubric.yaml summary.yaml -o checklist.yaml
$ cat checklist.yaml
status: in_progress
subject: summary.yaml
filled_by: FILL_IN
timestamp: '2026-12-06T14:00:00Z'
# Every reference was read, or its omission explained.
# INSTRUCTIONS: FILL IN AN OBJECT LIKE {reason: "<why>", examined: [<id>], not_examined: [{item: <id>, reason: "<why not>"}]}
references_checked:
  reason: 'INSTRUCTIONS: say why this holds for this artifact, naming what you checked'
  examined: FILL_IN
  not_examined: FILL_IN
claims:
  C1:
    # The cited reference supports the claim as worded. [critical]
    # INSTRUCTIONS: FILL IN AN OBJECT LIKE {verdict: pass, reason: "<why>"} (verdict: pass, fail or not_applicable; a fail also needs remediation)
    claim_supported:
      verdict: FILL_IN
      reason: 'INSTRUCTIONS: say why this holds for this artifact, naming what you checked'
  C2:
    ...
```

**3. Check it.** An untouched skeleton fails and lists what is left to do:

```console
$ lcv check rubric.yaml checklist.yaml summary.yaml
missing: doi:10.5555/example-1 [references_checked]
missing: doi:10.5555/example-2 [references_checked]
unfilled: filled_by
unfilled: references_checked (reason, examined, not_examined)
unfilled: claims[C1].claim_supported (verdict, reason)
unfilled: claims[C2].claim_supported (verdict, reason)
FAIL (coverage: 2, unfilled: 4, validation: skipped, conformance: 0)
```

The filled version,
[`filled.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/quickstart/filled.yaml),
accounts for both references and flags one claim, with a remediation:

```yaml
  C2:
    claim_supported:
      verdict: fail
      reason: The cited paper reports rebound only after mechanical deprivation, not any deprivation.
      remediation: Reword C2 to "Flies mechanically deprived of rest later rest more."
```

```console
$ lcv check rubric.yaml filled.yaml summary.yaml
OK (coverage: 0, unfilled: 0, validation: 0, conformance: 0)
```

A `fail` verdict is an honest answer, so the checklist passes; leaving out the
remediation, the reason, or either reference would not.

## A real example: gene reviews

[`examples/ai-gene-review/`](https://github.com/linkml/linkml-checklist-validator/tree/main/examples/ai-gene-review/) contains a rubric for
[ai-gene-review](https://github.com/monarch-initiative/ai-gene-review) files and
a trimmed AKAIN1 review. Its items come from recurring review failures:

- every action is backed by supporting_text;
- no supporting_text is only a paper title;
- no action contradicts its own reason;
- an empty GOA file is explained;
- curated UniProt and GOA lines are weighed;
- every reference is examined.

A filled rubric belongs to one unit of work: here, the one gene review file a
PR changes, not the whole corpus. Corpus-wide completeness is
[linkml-data-qc](https://github.com/linkml/linkml-data-qc)'s job.

Per-annotation checks are parametrized over the artifact. The filter limits
them to annotations that need judgment, which is everything except IEA
annotations the review simply ACCEPTs:

```yaml
annotation_reviews:
  range: AnnotationReview
  multivalued: true
  inlined: true
  inlined_as_list: false
  annotations:
    lcv:parametrize_over: >-
      existing_annotations[] | select(.review.action != "ACCEPT" or .evidence_type != "IEA")
    lcv:parametrize_key: >-
      {term.id}|{evidence_type}|{original_reference_id?}|{supporting_entities?}|{qualifier?}|{isoform?}|{negated?}|{extensions[].term.id}
```

Of AKAIN1's four annotations, the IEA ACCEPT of GO:0005829 needs no entry. The
key is long because real GOA rows can share term, evidence and reference and
differ only in WITH/FROM, qualifier, isoform, negation or extensions. Rows a
review proposes (NEW) have no reference, so `{original_reference_id?}` is
optional. A list renders sorted and comma-joined, so a selected annotation's
key looks like `GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||`.

Generate the stub:

```bash
cd examples/ai-gene-review
lcv skeleton gene_review_rubric.yaml AKAIN1-ai-review.yaml -o rubric.yaml
```

```yaml
status: in_progress
review_file: AKAIN1-ai-review.yaml
reviewer: FILL_IN
timestamp: '2026-11-25T14:00:00Z'
...
annotation_reviews:
  GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||:
    # The ACCEPT, MODIFY or REMOVE action is backed by at least one supported_by entry ... [critical, deterministic]
    # INSTRUCTIONS: FILL IN AN OBJECT LIKE {verdict: pass, reason: "<why>", evidence: [{reference_id: PMID:..., excerpt: "<quote>"}]} (verdict: pass, fail or not_applicable; a fail also needs remediation)
    action_has_supporting_text:
      verdict: FILL_IN
      reason: 'INSTRUCTIONS: say why this holds for this artifact, naming what you checked'
      evidence: FILL_IN
    ...
```

Checking the untouched stub reports what is left to do, rather than enum and
type errors:

```console
$ lcv check gene_review_rubric.yaml rubric.yaml AKAIN1-ai-review.yaml
...
unfilled: reviewer
unfilled: review_file_validates (verdict, reason, evidence)
...
unfilled: annotation_reviews[GO:0051018|IDA|PMID:25653177||enables|||].action_matches_reason (verdict, reason)
FAIL (coverage: 4, unfilled: 15, validation: skipped, conformance: 0)
```

The agent fills in the rubric (see [`AKAIN1-rubric-pass.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/ai-gene-review/AKAIN1-rubric-pass.yaml)):

```yaml
    action_has_supporting_text:
      verdict: pass
      reason: The REMOVE cites PMID:32296183 with a quote from its abstract.
      evidence:
        - reference_id: PMID:32296183
          excerpt: Here we present a human 'all-by-all'
```

Then checks it:

```console
$ lcv check gene_review_rubric.yaml AKAIN1-rubric-fail.yaml AKAIN1-ai-review.yaml
missing: PMID:32296183 [publications_checked]
missing: GO:0051018|IDA|PMID:25653177||enables||| [annotation_reviews]
unexpected: GO:0051018|IEA|GO_REF:0000120|ARBA:ARBA00088054,UniProtKB:G3UWD5,ensembl:ENSMUSP00000131134|enables||| [annotation_reviews]
invalid: 'excerpt' is a required property in /curated_lines_weighed/evidence/0
invalid: 'reason' is a required property in /curated_lines_weighed
invalid: 'remediation' is a required property in /annotation_reviews/GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||/action_matches_reason
invalid: 'reviewer' is a required property in /
FAIL (coverage: 3, unfilled: 0, validation: 4, conformance: 0)
```

The exit status is non-zero on any failure, so `lcv check` can gate a PR.

### In GitHub Actions

`--format github` turns each problem into an annotation on its line of the
checklist. `--summary "$GITHUB_STEP_SUMMARY"` appends a markdown report to the
job summary, and `--warn` reports everything but exits 0:

```console
$ lcv check gene_review_rubric.yaml AKAIN1-rubric-fail.yaml AKAIN1-ai-review.yaml --format github
::error file=AKAIN1-rubric-fail.yaml,line=26,title=lcv::missing: PMID:32296183 [publications_checked]
...
```

[`templates/github/lcv-checklists.yml`](https://github.com/linkml/linkml-checklist-validator/blob/main/templates/github/lcv-checklists.yml) is
a ready-to-copy workflow. On `pull_request` and `merge_group` it finds the
artifacts a PR changes and requires a checklist for each. It starts
warn-only. The [setup-github-repo](https://github.com/linkml/linkml-checklist-validator/blob/main/.claude/skills/setup-github-repo/SKILL.md)
skill walks through adopting it, from the file layout to making the check
required.

### As a `linkml validate` plugin

Like the term and reference validators, the coverage check also runs inside
plain `linkml validate`
(see [`linkml-validate-config.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/ai-gene-review/linkml-validate-config.yaml)):

```yaml
schema: examples/ai-gene-review/gene_review_rubric.yaml
target_class: GeneReviewRubric
plugins:
  JsonschemaValidationPlugin:
    closed: true
  linkml_checklist_validator.plugins.ChecklistCoveragePlugin:
    artifact: examples/ai-gene-review/AKAIN1-ai-review.yaml  # default: the rubric's subject
```

```bash
linkml validate --config examples/ai-gene-review/linkml-validate-config.yaml \
  examples/ai-gene-review/AKAIN1-rubric-pass.yaml
```

`lcv check` adds the conformance stage on top of this.

## Documentation

The documentation site is at
<https://linkml.github.io/linkml-checklist-validator/>, with a quickstart,
the gene review example, a CLI reference and the metamodel reference.
Its sources are in [`docs/`](https://github.com/linkml/linkml-checklist-validator/tree/main/docs); build it locally with `just docs-serve`.

- [Design](https://github.com/linkml/linkml-checklist-validator/blob/main/docs/design.md):
  the shapes, why there is one schema per rubric, and decisions made along the
  way (such as `pass|fail|not_applicable` rather than yes/no).
- [Prior art](https://github.com/linkml/linkml-checklist-validator/blob/main/docs/prior-art.md):
  how LCV maps onto FHIR Questionnaire/QuestionnaireResponse, reporting
  guidelines (CONSORT, ARRIVE, PRISMA), receipts, and how LCV relates to
  linkml-data-qc.
- [Metamodel](https://github.com/linkml/linkml-checklist-validator/blob/main/src/linkml_checklist_validator/schema/lcv.yaml):
  the shapes a rubric implements.

## Skills for agents

Copy these into a project's `.claude/skills/` so its agents use LCV well:

- [write-rubric](https://github.com/linkml/linkml-checklist-validator/blob/main/.claude/skills/write-rubric/SKILL.md):
  author a project's rubric as a LinkML schema.
- [fill-rubric](https://github.com/linkml/linkml-checklist-validator/blob/main/.claude/skills/fill-rubric/SKILL.md):
  fill in a rubric honestly, with real reasons and verbatim evidence, then run `lcv check`.
- [setup-github-repo](https://github.com/linkml/linkml-checklist-validator/blob/main/.claude/skills/setup-github-repo/SKILL.md):
  adopt LCV in a repository, including a
  [ready-to-copy CI workflow](https://github.com/linkml/linkml-checklist-validator/blob/main/templates/github/lcv-checklists.yml).

## Development

```bash
just install    # uv sync
just test       # lint + pytest (including doctests)
just doctest
just lint
just build      # uv build + twine check
just docs-build # generate reference pages and build the docs site (strict)
```

Releases are made by publishing a GitHub release with a `vX.Y.Z` tag; the
version comes from the tag, and the
[publish workflow](https://github.com/linkml/linkml-checklist-validator/blob/main/.github/workflows/pypi-publish.yaml)
uploads to PyPI with trusted publishing.

Issues and pull requests are welcome at
<https://github.com/linkml/linkml-checklist-validator>.
