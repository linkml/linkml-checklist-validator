---
name: fill-rubric
description: Fill in a project's review rubric (linkml-checklist-validator / LCV) honestly before submitting work, with real reasons and verbatim evidence, then run `lcv check`. Use when a project asks for a filled rubric with a PR or submission, or when you are about to claim a review or curation task is complete.
---

# Filling a review rubric

The rubric is a receipt for your work. A reviewer reads it to decide where to
look. A rubric that says `pass` everywhere with vague reasons wastes their time
and hides problems. A `fail` that you report, with a remediation, is more useful
than a `pass` you cannot back up.

## Steps

1. Generate the skeleton for the exact artifact you are submitting:

   ```bash
   lcv skeleton path/to/rubric_schema.yaml path/to/artifact.yaml -o rubric.yaml
   ```

   The comment above each item is its requirement, with its severity and kind,
   followed by an `INSTRUCTIONS: FILL IN AN OBJECT LIKE {...}` line showing the
   shape of a filled answer. Replace every `FILL_IN` and every reason starting
   `INSTRUCTIONS:`. For a list with nothing in it (no evidence, nothing left
   unexamined), write `[]`. These placeholders are deliberately invalid, and
   `lcv check` reports any you miss as `unfilled: <item path>`. You can delete
   the instruction comments once you have filled the items.
   If the rubric's unit is several files (`lcv:unit: files`), pass every file the
   change touches. Items the rubric filters out (for example IEA annotations a
   review simply accepts) get no entry. Do not add entries for them.
2. Fill each item. Do this **after** the artifact is final. If you edit the
   artifact, regenerate or recheck, because parametrized keys follow the artifact.
   An `about:` field, where the rubric has one, records what the item is judged
   against. Leave it as the skeleton wrote it. If `lcv check` reports it `stale:`,
   the artifact changed after you judged the item: judge it again against the new
   value, then copy that value into `about`.
3. Set `status: completed`, fill in the filled_by slot and timestamp, and run:

   ```bash
   lcv check path/to/rubric_schema.yaml rubric.yaml path/to/artifact.yaml
   ```

   Fix every line it prints. Do not edit keys to make coverage pass; a `missing:`
   key means you have not reviewed that item.

## Verdicts

- `pass`: you checked, and the requirement holds. The reason says what you checked.
- `fail`: it does not hold. Say why in `reason` and what you will do in `remediation`.
  If you fix it before submitting, re-examine and change the verdict to `pass`.
- `not_applicable`: the requirement does not apply to this artifact. The reason says
  why. Use it rather than guessing. Never use it for "I did not get to this".

## Reasons

A reason is specific to this artifact. It names the thing you looked at.

- Bad: "Checked." / "Looks good." / "Consistent."
- Good: "The REMOVE cites PMID:32296183 with a quote from its abstract; the reason
  argues the term is uninformative, which matches REMOVE."

## Evidence

Evidence must let someone else check your claim without trusting you:

- `reference_id` + `excerpt`: copy the excerpt **verbatim** from the source. Do not
  paraphrase, tidy or join non-adjacent sentences. Never use a paper's title as the excerpt.
- `file_path` + `line`: a real path and line number.
- `command` + `output_digest`: a command you actually ran, with the relevant part
  of its real output. Do not write a command you did not run.
- `entity_id` + `entity_label`: the label as the source gives it, so a wrong id shows up.

## Coverage checks

List every item you examined under `examined`. For each item you did not examine,
add an entry under `not_examined` with its own reason ("full text not available;
abstract does not mention the gene"). Leaving an item out of both lists is
reported as `missing:`.

## YAML pitfalls

- Quote timestamps: `timestamp: '2026-11-25T14:00:00Z'`. Unquoted, YAML reads them
  as datetimes and validation fails.
- Keys containing `:` or `|` are fine as the skeleton writes them. Do not retype them.
