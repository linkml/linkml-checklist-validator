# Design

ARR lets each project define a review rubric that an agent fills in before or
while submitting work. Answers carry reasons and checkable evidence, which the
"show me the receipts" post calls receipts
(<https://chrismungall.substack.com/p/show-me-the-receipts-patterns-for>).

## Schema per rubric, not questions as data

A rubric could be a generic `Questionnaire` document listing questions as data,
with answers in a generic `Response`. ARR instead makes each rubric its own
LinkML schema: each item is a slot, and its answer type is the slot's range.

- **Validation comes for free.** `linkml validate` already checks required items,
  enums, conditional requirements (rules) and evidence shape. With questions as
  data, ARR would need its own interpreter for all of that.
- **Answers are typed per item.** A ChoiceCheck's answer ranges over the
  project's own enum, and a coverage check's items are identifiers. A generic
  response would hold untyped strings.
- **Rubrics are versioned like code.** Changing a question changes a schema
  file, which shows up in review diffs and can be tested.
- **Projects need not share names.** The ARR metamodel is a contract, not a
  dependency. A project class says `implements: [arr:EvidencedCheck]`, and a
  slot may say `implements: [arr:filled_by]` to use its own name (the example
  uses `reviewer`). The project schema does not import ARR, so it validates
  alone, and `arr check` verifies that it conforms to the shapes it claims.

The cost is that rubric authors write LinkML. The `write-rubric` skill and the
gene review example keep that small.

## Shapes

| ARR class | Holds | Notes |
|---|---|---|
| Rubric | status, subject, filled_by, timestamp | completed ⇒ filled_by and timestamp required |
| BooleanCheck | verdict, reason, remediation | verdict = fail ⇒ remediation required |
| EvidencedCheck | BooleanCheck + evidence[] | Evidence pairings: reference_id + excerpt, file_path + line, command + output_digest, entity_id + entity_label |
| ChoiceCheck | answer, reason | the project narrows answer to its own enum |
| CoverageCheck | examined[], not_examined[] (item + reason), reason | the slot can carry `arr:coverage_over` |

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
  annotated `arr:coverage_over: references[*].id` makes `arr check` report each
  reference that is neither examined nor listed as not examined with a reason.
- **Conformance is structural.** A class implementing an ARR shape must have a
  slot for each slot of the shape (by name or `implements`), required where ARR
  requires it, and a verdict enum of exactly the ARR values. Check slots must
  carry `arr:question`. Unknown `arr:` annotations and bad severity or check_kind
  values are reported, which catches typos.
- **The skeleton writes questions as comments** above each item, and pre-fills
  status, subject and a quoted timestamp. A skeleton is deliberately invalid
  until it is filled.
- **Key templates are strict.** Each `{field}` must resolve to exactly one value.
  Duplicate keys in the artifact are reported rather than merged.

## The `arr check` pipeline

1. **Coverage.** Keys computed from the artifact are compared with the keys in
   the filled rubric (`missing:`, `unexpected:`, `duplicate:`). CoverageCheck
   lists are compared with `arr:coverage_over` values.
2. **Validation.** This is `linkml validate` against the project schema (the
   Python API with the same JSON Schema plugin the CLI uses).
3. **Conformance.** The project schema is checked against the ARR shapes it implements.

All three stages run, and the exit status is non-zero if any of them reports an
error.
