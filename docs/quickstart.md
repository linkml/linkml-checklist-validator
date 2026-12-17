# Quickstart

This page walks through the smallest complete example: an artifact, a rubric,
the skeleton an agent fills in, and the check. First [install LCV](index.md#install).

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

To run it yourself:

```bash
cd examples/quickstart
lcv skeleton rubric.yaml summary.yaml -o checklist.yaml   # the stub an agent fills in
lcv check rubric.yaml checklist.yaml summary.yaml         # fails: nothing filled yet
lcv check rubric.yaml filled.yaml summary.yaml            # OK
```

Next: a rubric for real data in the [gene review example](gene-review-example.md),
or how to [write your own rubric](skills.md).
