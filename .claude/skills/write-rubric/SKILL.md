---
name: write-rubric
description: Author a project's review rubric as a LinkML schema following the agent-review-rubric (ARR) shapes. Use when a project wants a checklist that agents fill in before submitting work, or when adding, rewording or restructuring rubric items.
---

# Writing a review rubric

A rubric is a LinkML schema owned by the project. Agents fill one instance of it
per artifact they submit; `arr check` then checks the filled rubric against the
artifact. Start from `examples/ai-gene-review/gene_review_rubric.yaml` in the
agent-review-rubric repo and the metamodel `src/agent_review_rubric/schema/arr.yaml`.

## Gather items from real failures

Find the items in what has actually gone wrong: review comments, reverted PRs,
curator complaints. Each item should prevent a failure you have seen. Put that
failure in `arr:rationale`. A rubric of generic virtues ("is the work high quality?")
gets generic answers.

## Prefer lists over booleans

An agent can answer "did you check all the publications?" with `pass` without
having checked anything. Turn questions like that into something checkable:

| Instead of | Use |
|---|---|
| "All publications were checked" (boolean) | A CoverageCheck with `arr:coverage_over: references[*].id`, so each reference is listed under `examined` or under `not_examined` with a reason |
| "Every annotation has supporting text" (one boolean) | A parametrized item, one entry per annotation (`arr:parametrize_over`) |
| "Sources were consulted" | An EvidencedCheck whose evidence holds verbatim excerpts |
| A yes/no question with three real answers | A ChoiceCheck with a project enum |

Use a plain BooleanCheck only when nothing more checkable fits.

## Structure

1. Declare the prefix `arr: https://w3id.org/ai4curation/arr/`. Do not import arr.yaml;
   the project schema stands alone and `linkml validate` works on it directly.
2. One class `implements: [arr:Rubric]`, marked `tree_root: true`, with slots for
   status, subject, filled_by and timestamp. A slot with an ARR slot's name plays
   that role; to use another name, write `implements: [arr:subject]` on the slot.
3. Check classes implement `arr:BooleanCheck`, `arr:EvidencedCheck`, `arr:ChoiceCheck`
   or `arr:CoverageCheck`, and must have a slot for every slot of that shape.
   **reason is always required.** Copy the ARR rules (fail requires remediation,
   completed requires filled_by and timestamp, Evidence pairings) into your classes.
4. Keep check classes as leaves: no `is_a` between them. A range class with
   subclasses becomes a JSON Schema `anyOf`, and every validation error turns into
   "not valid under any of the given schemas". Share slots via top-level `slots:`.
5. The verdict enum must be exactly `pass`, `fail`, `not_applicable`. Not yes/no:
   YAML reads an unquoted `yes` as a boolean.

## Items

Each rubric item is a slot on the rubric class (or on a parametrized item class)
whose range is a check class. Give it annotations:

```yaml
action_matches_reason:
  range: Check
  inlined: true
  required: true
  annotations:
    arr:question: The action does not contradict its own reason.
    arr:rationale: Contradictory action/reason pairs are a recurring editing error.
    arr:severity: critical        # critical | major | minor
    arr:check_kind: judgment      # deterministic | judgment
    arr:definition: https://...   # the rule being enforced, if written down
```

Phrase `arr:question` as a requirement that `pass` affirms. Mark an item
`deterministic` if a script could decide it. Those items are the first to automate.

## Parametrized items

For per-thing checks, use a multivalued slot inlined as a dict, keyed by a
template over the artifact:

```yaml
annotation_reviews:
  range: AnnotationReview          # has an identifier slot, e.g. `key`
  multivalued: true
  inlined: true
  inlined_as_list: false
  annotations:
    arr:parametrize_over: existing_annotations[*]
    arr:parametrize_key: "{term.id}|{evidence_type}|{original_reference_id}"
```

Paths are dot-separated field names, with `[*]` fanning out over a list. Choose a
key that is unique per item. `arr check` reports duplicate keys.

## Try it

```bash
arr skeleton my_rubric.yaml some_artifact.yaml -o /tmp/skeleton.yaml
arr check my_rubric.yaml /tmp/skeleton.yaml some_artifact.yaml
```

On a fresh skeleton the conformance count should be 0. Coverage and validation
errors are expected because nothing is filled yet. Then fill a rubric by hand for
one good artifact and one bad one, keep both as test fixtures, and check that the
bad one fails for the reasons you intended.
