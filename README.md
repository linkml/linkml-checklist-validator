# agent-review-rubric (ARR)

Review rubrics that agents fill in before submitting work. Every answer carries
a reason and, where it matters, a checkable receipt: a verbatim quote, a file
and line, a command and its output, or an id with its label.

Each project writes its own rubric as a LinkML schema. ARR provides:

- a metamodel, [`arr.yaml`](src/agent_review_rubric/schema/arr.yaml), of shapes
  that rubric classes `implements:`: Rubric, BooleanCheck, EvidencedCheck,
  ChoiceCheck and CoverageCheck, plus Evidence;
- `arr skeleton`, which writes a fill-in rubric for one artifact, with one entry
  per parametrized item;
- `arr check`, which checks coverage against the artifact, then runs `linkml
  validate`, then checks that the schema conforms to ARR;
- skills for agents: [write-rubric](.claude/skills/write-rubric/SKILL.md) and
  [fill-rubric](.claude/skills/fill-rubric/SKILL.md).

## Install

```bash
uv add git+https://github.com/ai4curation/agent-review-rubric   # or, in this repo: uv sync
```

## Worked example: gene reviews

[`examples/ai-gene-review/`](examples/ai-gene-review/) contains a rubric for
[ai-gene-review](https://github.com/monarch-initiative/ai-gene-review) files and
a trimmed AKAIN1 review. Its items come from recurring review failures:

- every action is backed by supporting_text;
- no supporting_text is only a paper title;
- no action contradicts its own reason;
- an empty GOA file is explained;
- curated UniProt and GOA lines are weighed;
- every reference is examined.

Per-annotation checks are parametrized over the artifact:

```yaml
annotation_reviews:
  range: AnnotationReview
  multivalued: true
  inlined: true
  inlined_as_list: false
  annotations:
    arr:parametrize_over: existing_annotations[*]
    arr:parametrize_key: "{term.id}|{evidence_type}|{original_reference_id}"
```

Generate the skeleton:

```bash
cd examples/ai-gene-review
arr skeleton gene_review_rubric.yaml AKAIN1-ai-review.yaml -o rubric.yaml
```

```yaml
status: in_progress
review_file: AKAIN1-ai-review.yaml
reviewer:
timestamp: '2026-11-25T14:00:00Z'
...
annotation_reviews:
  GO:0005515|IPI|PMID:32296183:
    # The ACCEPT, MODIFY or REMOVE action is backed by at least one supported_by entry ... [critical, deterministic]
    action_has_supporting_text:
      verdict:
      reason:
      evidence: []
    ...
```

The agent fills in the rubric (see [`AKAIN1-rubric-pass.yaml`](examples/ai-gene-review/AKAIN1-rubric-pass.yaml)):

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
$ arr check gene_review_rubric.yaml AKAIN1-rubric-fail.yaml AKAIN1-ai-review.yaml
missing: PMID:32296183 [publications_checked]
missing: GO:0051018|IDA|PMID:25653177 [annotation_reviews]
unexpected: GO:0051018|IEA|GO_REF:0000120 [annotation_reviews]
invalid: 'excerpt' is a required property in /curated_lines_weighed/evidence/0
invalid: 'reason' is a required property in /curated_lines_weighed
invalid: 'remediation' is a required property in /annotation_reviews/GO:0005515|IPI|PMID:32296183/action_matches_reason
invalid: 'reviewer' is a required property in /
FAIL (coverage: 3, validation: 4, conformance: 0)
```

The exit status is non-zero on any failure, so `arr check` can gate a PR.

## Docs

- [Design](docs/design.md): the shapes, why there is one schema per rubric, and
  decisions made along the way (such as `pass|fail|not_applicable` rather than
  yes/no).
- [Prior art](docs/prior-art.md): how ARR maps onto FHIR
  Questionnaire/QuestionnaireResponse, reporting guidelines (CONSORT, ARRIVE,
  PRISMA) and receipts.

## Development

```bash
just test       # lint + pytest (including doctests)
just doctest
just lint
```
