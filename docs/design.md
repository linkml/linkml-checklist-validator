# Design

LCV lets each project define a review rubric that an agent fills in before or
while submitting work. Answers carry reasons and checkable evidence, which the
"show me the receipts" post calls receipts
(<https://chrismungall.substack.com/p/show-me-the-receipts-patterns-for>).

## Schema per rubric, not questions as data

A rubric could be a generic `Questionnaire` document listing questions as data,
with answers in a generic `Response`. LCV instead makes each rubric its own
LinkML schema: each item is a slot, and its answer type is the slot's range.

- **Validation comes for free.** `linkml validate` already checks required items,
  enums, conditional requirements (rules) and evidence shape. With questions as
  data, LCV would need its own interpreter for all of that.
- **Answers are typed per item.** A ChoiceCheck's answer ranges over the
  project's own enum, and a coverage check's items are identifiers. A generic
  response would hold untyped strings.
- **Rubrics are versioned like code.** Changing a question changes a schema
  file, which shows up in review diffs and can be tested.
- **Projects need not share names.** The LCV metamodel is a contract, not a
  dependency. A project class says `implements: [lcv:EvidencedCheck]`, and a
  slot may say `implements: [lcv:filled_by]` to use its own name (the example
  uses `reviewer`). The project schema does not import LCV, so it validates
  alone, and `lcv check` verifies that it conforms to the shapes it claims.

The cost is that rubric authors write LinkML. The `write-rubric` skill and the
gene review example keep that small.

## Scope: one unit of work

A filled rubric attests to **one unit of work**: usually the one artifact a PR
changes, such as one gene review file. It is never about the whole corpus.
Requiring a rubric entry for every annotation in every file would cost N files
× M annotations and would mostly restate what nobody touched. Checking
corpus-wide completeness, meaning how fully the records populate recommended
slots, is [linkml-data-qc](https://github.com/linkml/linkml-data-qc)'s job.
LCV asks what was judged in this change and how.

Two features keep a unit small and focused.

**Filters.** `lcv:parametrize_over` accepts a jq-style `select(...)` stage, so
per-item entries are required only where judgment is needed:

```yaml
lcv:parametrize_over: >-
  existing_annotations[] | select(.review.action != "ACCEPT" or .evidence_type != "IEA")
```

The predicate syntax is deliberately small:

- comparisons `.field.path == literal` and `!=`;
- literals are a quoted string, a number, `true`, `false` or `null`;
- comparisons combine with `and` and `or` (`and` binds tighter, no parentheses);
- a missing field compares as `null`, so an unreviewed annotation (no
  `review.action`) is selected;
- predicate fields cannot fan out (`[]`).

Stages are piped with `|`, so a path can continue after a filter, e.g.
`references[] | select(.id != "GO_REF:0000107") | .id`.

**Multi-file units.** When a change touches several files, set
`lcv:unit: files` on the rubric class and pass every file
(`lcv skeleton SCHEMA a.yaml b.yaml`, `lcv check SCHEMA FILLED a.yaml b.yaml`).
Paths then see `{"files": [{"path": ..., "content": ...}]}`. Parametrize over
`files[]` keyed by `{path}`, and nest per-item blocks inside. Paths on slots of
a parametrized entry are evaluated relative to that entry's item:

```yaml
PullRequestRubric:
  implements: [lcv:Rubric]
  annotations:
    lcv:unit: files
  attributes:
    file_reviews:
      range: FileReview            # identifier: path
      multivalued: true
      inlined: true
      inlined_as_list: false
      annotations:
        lcv:parametrize_over: files[]
        lcv:parametrize_key: "{path}"
FileReview:
  attributes:
    path: {identifier: true}
    publications_checked:          # a CoverageCheck, per file
      annotations:
        lcv:coverage_over: content.references[].id
    annotation_reviews:            # per annotation, per file, filtered
      annotations:
        lcv:parametrize_over: >-
          content.existing_annotations[] | select(.review.action != "ACCEPT" or .evidence_type != "IEA")
        lcv:parametrize_key: "{term.id}|{evidence_type}|{original_reference_id?}|{supporting_entities?}"
```

Coverage errors name the nesting, e.g.
`missing: GO:0003677|IEA|GO_REF:0000002 [file_reviews[b.yaml].annotation_reviews]`.
A full example is `tests/data/multi_file_rubric.yaml`.

## Shapes

| LCV class | Holds | Notes |
|---|---|---|
| Rubric | status, subject, filled_by, timestamp | completed ⇒ filled_by and timestamp required |
| BooleanCheck | verdict, reason, remediation | verdict = fail ⇒ remediation required |
| EvidencedCheck | BooleanCheck + evidence[] | Evidence pairings: reference_id + excerpt, file_path + line, command + output_digest, entity_id + entity_label |
| ChoiceCheck | answer, reason | the project narrows answer to its own enum |
| CoverageCheck | examined[], not_examined[] (item + reason), reason | the slot can carry `lcv:coverage_over` |

`reason` is required on every check.

## Decisions made while building v0.1

- **Verdicts are `pass | fail | not_applicable`, not yes/no.** YAML 1.1, which
  PyYAML and so `linkml validate` use, reads an unquoted `yes`/`no` as a boolean.
  The result is an opaque enum error. Questions are phrased as requirements, so
  `pass` affirms them.
- **`in_progress`, not `in-progress`.** This follows LinkML naming conventions
  (`linkml lint` flags hyphens).
- **Check classes are leaves.** A range class with `is_a` descendants becomes a
  JSON Schema `anyOf`, and every error inside it degrades to "not valid under any
  of the given schemas". The example shares slots through top-level `slots:`
  instead of `is_a`.
- **Coverage checks are checked against the artifact too.** A CoverageCheck slot
  annotated `lcv:coverage_over: references[].id` makes `lcv check` report each
  reference that is neither examined nor listed as not examined with a reason.
- **Conformance is structural.** A class implementing an LCV shape must have a
  slot for each slot of the shape (by name or `implements`), required where LCV
  requires it, and a verdict enum of exactly the LCV values. Check slots must
  carry `lcv:question`. Unknown `lcv:` annotations and bad severity or check_kind
  values are reported, which catches typos.
- **Stubs are agent-proof.** `lcv skeleton` (alias `stubs`) pre-fills only
  status, subject and a quoted timestamp. Every value the agent must supply is
  a placeholder chosen to be invalid: `FILL_IN` is not a verdict or answer, and
  is a string where a list is expected, so even plain `linkml validate` rejects
  every untouched check. Reasons are written as `INSTRUCTIONS: ...`. Above each
  item, a comment gives its question and an `INSTRUCTIONS: FILL IN AN OBJECT
  LIKE {...}` example for that check's shape, using the project's own slot
  names and enum values.
- **Unfilled items are reported plainly.** `lcv check` lists each item that
  still holds a placeholder as `unfilled: <item path> (fields)`. While any are
  left it skips LinkML validation, so the agent sees what to fill rather than
  enum and type errors. The `linkml validate` plugin reports them too, because
  an `INSTRUCTIONS:` reason is a valid string as far as LinkML is concerned.
- **CI output.** `--format github` emits `::error file=...,line=...::`
  annotations: rubric problems point at their line in the checklist, and
  conformance problems at the schema. `--summary FILE` appends a markdown
  report, for `$GITHUB_STEP_SUMMARY`. `--warn` reports everything (as
  `::warning`) and exits 0, for a warn-only rollout.
- **Paths use jq-style `[]`**, as in linkml-data-qc: `existing_annotations[]`
  or `references[].id`. These are dot-separated field names, where `name[]`
  fans out over a list. A `| select(...)` stage filters (see Scope above).
  An optional leading dot is allowed, as in jq.
- **Schema conformance is its own command**, `lcv validate-schema`, and `lcv
  check` runs it as its third stage. It also reports paths and key templates
  that do not parse, and bad `lcv:unit` values.
- **The coverage check is also a `linkml validate` plugin**
  (`linkml_checklist_validator.plugins.ChecklistCoveragePlugin`), like the term
  and reference validators. It takes an `artifact` path. Without one, it uses
  the value of the rubric's subject slot as the path.
- **Key templates.** A key template is literal text with `{path}` fields:
  - **Lists** render sorted and comma-joined, whether the value is a list
    (`{supporting_entities}`) or the path fans out (`{extensions[].term.id}`).
    Reordering a list therefore does not change the key.
  - **Optional fields.** A field marked `{field?}` renders as empty when it is
    missing or null. A path with `[]` renders as empty when it reaches nothing.
    Any other missing field is an error. That keeps a misspelt field name from
    silently giving every item the same empty segment.
  - **Duplicates are a hard failure.** If two items render the same key, the
    filled checklist cannot say which one an entry is about. The error names
    the colliding rows (e.g. `existing_annotations[5], existing_annotations[6]`)
    and lists the short fields (identifiers, not prose) whose values differ, as
    candidates for the template. Rows that are identical in every short field
    are reported as repeated rows to remove from the artifact.
  - **No ordinal suffixes.** A key such as `...#2` would change whenever a row
    was inserted above it, invalidating every later entry.

  In the ai-gene-review corpus, two judged rows often share
  `{term.id}|{evidence_type}|{original_reference_id}` and differ only in
  WITH/FROM. An example is DDAH1's two `GO:0045429|ISS|GO_REF:0000024` rows,
  with P56965 and Q9CWS0. Others differ in qualifier, isoform, negation or
  extensions, which is why the pilot's key lists all of these.

- **`lcv:about` pins what an item was judged against.** A key ties a
  parametrized entry to its item, so editing the item invalidates the entry.
  Single-valued items (a label, a definition) have no key, and a keyed entry can
  depend on more than its identity (an id's label, a mapping's predicate).
  Making those keys would put prose into keys, so instead a check, group or
  parametrized slot can carry `lcv:about`, a key template rendered from the
  artifact. `lcv skeleton` writes the value as the first field (`about:`) of
  the item; `lcv check` reports `stale:` when the artifact no longer renders
  the same value. The value is a string, rendered like a key: `{field?}` may be
  empty, and lists are sorted and comma-joined, so reordering is not a change.
  The range class needs a slot playing `lcv:about`, which conformance checks.

## The `lcv check` pipeline

1. **Coverage.** Keys computed from the artifact are compared with the keys in
   the filled rubric (`missing:`, `unexpected:`, `duplicate:`). CoverageCheck
   lists are compared with `lcv:coverage_over` values, and `about` fields with
   their `lcv:about` templates (`stale:`).
2. **Unfilled.** Stub placeholders that are still present (`unfilled:`).
3. **Validation**, skipped while anything is unfilled. This is `linkml validate` against the project schema (the
   Python API with the same JSON Schema plugin the CLI uses).
4. **Conformance.** The project schema is checked against the LCV shapes it
   implements. This is the same check as `lcv validate-schema`.

All stages run, and the exit status is non-zero if any of them reports an
error. `linkml validate` with `ChecklistCoveragePlugin` gives stages 1 and 2 in a
single report.
