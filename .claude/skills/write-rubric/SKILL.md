---
name: write-rubric
description: Author a project's review rubric as a LinkML schema following the linkml-checklist-validator (LCV) shapes. Use when a project wants a checklist that agents fill in before submitting work, or when adding, rewording or restructuring rubric items.
---

# Writing a review rubric

A rubric is a LinkML schema owned by the project. Agents fill one instance of it
per artifact they submit; `lcv check` then checks the filled rubric against the
artifact. Start from `examples/ai-gene-review/gene_review_rubric.yaml` in the
linkml-checklist-validator repo and the metamodel `src/linkml_checklist_validator/schema/lcv.yaml`.

## Gather items from real failures

Find the items in what has actually gone wrong: review comments, reverted PRs,
curator complaints. Each item should prevent a failure you have seen. Put that
failure in `lcv:rationale`. A rubric of generic virtues ("is the work high quality?")
gets generic answers.

## Prefer lists over booleans

An agent can answer "did you check all the publications?" with `pass` without
having checked anything. Turn questions like that into something checkable:

| Instead of | Use |
|---|---|
| "All publications were checked" (boolean) | A CoverageCheck with `lcv:coverage_over: references[].id`, so each reference is listed under `examined` or under `not_examined` with a reason |
| "Every annotation has supporting text" (one boolean) | A parametrized item, one entry per annotation (`lcv:parametrize_over`) |
| "Sources were consulted" | An EvidencedCheck whose evidence holds verbatim excerpts |
| A yes/no question with three real answers | A ChoiceCheck with a project enum |

Use a plain BooleanCheck only when nothing more checkable fits.

## Structure

1. Declare the prefix `lcv: https://w3id.org/ai4curation/lcv/`. Do not import lcv.yaml;
   the project schema stands alone and `linkml validate` works on it directly.
2. One class `implements: [lcv:Rubric]`, marked `tree_root: true`, with slots for
   status, subject, filled_by and timestamp. A slot with an LCV slot's name plays
   that role; to use another name, write `implements: [lcv:subject]` on the slot.
3. Check classes implement `lcv:BooleanCheck`, `lcv:EvidencedCheck`, `lcv:ChoiceCheck`
   or `lcv:CoverageCheck`, and must have a slot for every slot of that shape.
   **reason is always required.** Copy the LCV rules (fail requires remediation,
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
    lcv:question: The action does not contradict its own reason.
    lcv:rationale: Contradictory action/reason pairs are a recurring editing error.
    lcv:severity: critical        # critical | major | minor
    lcv:check_kind: judgment      # deterministic | judgment
    lcv:definition: https://...   # the rule being enforced, if written down
```

Phrase `lcv:question` as a requirement that `pass` affirms. Mark an item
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
    lcv:parametrize_over: existing_annotations[]
    lcv:parametrize_key: "{term.id}|{evidence_type}|{original_reference_id}"
```

Paths are dot-separated field names, with `[]` fanning out over a list (the
jq-style notation linkml-data-qc uses).

The key must be unique per item and stable when the artifact is edited.
Build it from identity fields, never from review prose or position:

- `{field}` must have a value. `{field?}` renders as empty when the field is
  missing, for example `{original_reference_id?}` for rows that a review
  proposes and that have no reference.
- A list renders sorted and comma-joined: `{supporting_entities?}`.
- `{extensions[].term.id}` joins a sub-field across a list of objects, and
  renders as empty when there are none.
- Run `lcv skeleton` (or `lcv check`) over a few real artifacts. A
  `duplicate:` error names the colliding rows and the fields that differ
  between them. Add those fields to the template, as in this real gene-review
  key:

  ```
  {term.id}|{evidence_type}|{original_reference_id?}|{supporting_entities?}|{qualifier?}|{isoform?}|{negated?}|{extensions[].term.id}
  ```

  If the rows are identical, the artifact has a repeated row; fix the artifact.
  Never add a row number: it changes whenever a row is inserted.

### Pinning what an item is about

A key ties an entry to the item it judged: change the item and its key changes,
so the old entry shows up as `unexpected:`. A single-valued thing (a label, a
definition) has no key, and a keyed entry may be judged on more than its
identity (an id's label, a mapping's predicate). Pin those with `lcv:about`,
a key template rendered from the artifact:

```yaml
definition:
  range: DefinitionReview      # needs a slot named about (or implements: [lcv:about])
  annotations:
    lcv:about: "{definition.text?}"
parents:
  range: ParentReview
  annotations:
    lcv:parametrize_over: is_a[]
    lcv:parametrize_key: "{id}"
    lcv:about: "{label}"
```

`lcv skeleton` writes `about:` first in the group, check or entry, so the
checklist reads on its own. `lcv check` reports `stale:` when the artifact no
longer renders the same value: the verdict was about something else, and the
item must be judged again. Keep keys to identity fields and put whatever else a
judgment depends on (prose, labels, predicates) in `lcv:about`.

### Scope and filters

A filled rubric covers **one unit of work**: the artifact a PR changes, not the
corpus. Corpus-wide completeness belongs in linkml-data-qc. Even within one
artifact, require per-item entries only where an agent made a judgment, by
adding a jq-style filter:

```yaml
lcv:parametrize_over: >-
  existing_annotations[] | select(.review.action != "ACCEPT" or .evidence_type != "IEA")
```

Filters compare `.field.path` with `==` or `!=` against a quoted string, a
number, `true`, `false` or `null`, and combine comparisons with `and` / `or`.
A missing field is `null`.

### Several files in one unit

If one change touches several files, set `lcv:unit: files` on the rubric class.
Then parametrize over `files[]` with key `{path}`, and nest per-item blocks in
the file entry, with paths relative to the file: `content.existing_annotations[]`.
See "Scope" in `docs/design.md` and `tests/data/multi_file_rubric.yaml`.

## Try it

```bash
lcv validate-schema my_rubric.yaml     # the schema alone, against the LCV metamodel
lcv skeleton my_rubric.yaml some_artifact.yaml -o /tmp/skeleton.yaml
lcv check my_rubric.yaml /tmp/skeleton.yaml some_artifact.yaml
```

To run the coverage check inside plain `linkml validate`, add
`linkml_checklist_validator.plugins.ChecklistCoveragePlugin` to the validate
config's `plugins` (see `examples/ai-gene-review/linkml-validate-config.yaml`).

`lcv validate-schema` should print `OK (conformance: 0)`. On the fresh stub,
`lcv check` lists every item as `unfilled:`. That is expected, and it is a quick
way to read the rubric as an agent will see it. Then fill a rubric by hand for
one good artifact and one bad one, keep both as test fixtures, and check that the
bad one fails for the reasons you intended. To adopt the rubric in a
repository's PRs and CI, see the setup-github-repo skill.
