---
name: setup-github-repo
description: Adopt linkml-checklist-validator (LCV) in a project's GitHub repository. Covers where rubric schemas live, the one-checklist-per-unit-of-work file convention next to the provenance record, how agents create checklists with `lcv skeleton` before opening a PR, a ready-to-copy GitHub Actions workflow (warn-only first, then a required check), and how an AI reviewer should use filled checklists. Use when setting up LCV in a repo, or changing its CI or reviewer workflows.
---

# Setting up LCV in a GitHub repository

LCV is on PyPI. To run it without installing, use
`uvx --from linkml-checklist-validator lcv ...` (or
`uvx linkml-checklist-validator ...`). To add it to the project, use
`uv add --dev linkml-checklist-validator` or
`pip install linkml-checklist-validator`. The command is `lcv`.

The source, this skill, the `write-rubric` and `fill-rubric` skills, and the
workflow template below live at
<https://github.com/linkml/linkml-checklist-validator>. To give the project's
agents the skills, copy the three directories under
[`.claude/skills/`](https://github.com/linkml/linkml-checklist-validator/tree/main/.claude/skills)
into the project's own `.claude/skills/`.

## 1. Rubric schemas: `rubrics/`

Put each rubric schema (one per kind of artifact) under `rubrics/`, e.g.
`rubrics/gene_review_rubric.yaml`. Write it with the `write-rubric` skill, then
check it in the project's own test suite:

```bash
lcv validate-schema rubrics/gene_review_rubric.yaml
```

## 2. One checklist per unit of work, next to its provenance record

A filled checklist attests to **one unit of work**, usually the artifact one
PR changes. It is never about the whole corpus. Corpus-wide completeness is
linkml-data-qc's job. Name the file after the session that did the work, and
put it next to that session's provenance or history record:

```
history/genes/human/AKAIN1/2026-11-25T140000Z-claude-abc123.yaml            # provenance record
history/genes/human/AKAIN1/2026-11-25T140000Z-claude-abc123.checklist.yaml  # its checklist
genes/human/AKAIN1/AKAIN1-ai-review.yaml                                    # the artifact
```

The rule is `$CHECKLIST_ROOT/<artifact's directory>/<session-id>.checklist.yaml`,
with the same session id as the provenance record. Checklists are append-only,
like history records: a later session adds its own checklist and does not edit
an earlier one. If the project has no history mechanism yet, use
`CHECKLIST_ROOT=checklists` and a session id of the form
`<UTC timestamp>-<agent>-<short random id>`.

For a change spanning several files, give the rubric `lcv:unit: files` and
write one checklist for the unit. Put it next to the provenance record of the
session, and pass every changed file to `lcv skeleton` and `lcv check`.

## 3. What agents do before opening a PR

Add this to the project's `AGENTS.md` / `CLAUDE.md`:

```markdown
## Checklists

Every PR that adds or changes a gene review must add a checklist for it.

1. Create the session's history record as usual and note its session id.
2. `lcv skeleton rubrics/gene_review_rubric.yaml <artifact> -o history/<artifact dir>/<session-id>.checklist.yaml`
3. Fill it in following the fill-rubric skill: replace every `FILL_IN` and
   every `INSTRUCTIONS:` reason, and use `[]` for an empty list.
4. `lcv check rubrics/gene_review_rubric.yaml <checklist> <artifact>` must print OK.
5. Commit the checklist with the artifact and the history record.
```

A stub is deliberately invalid until it is filled: `lcv check` reports each
untouched item as `unfilled: <item path>`. A just recipe saves typing:

```just
checklist artifact session:
    lcv skeleton rubrics/gene_review_rubric.yaml {{artifact}} -o history/$(dirname {{artifact}})/{{session}}.checklist.yaml
```

## 4. CI: the checklist workflow

Copy this to `.github/workflows/lcv-checklists.yml` and edit the `env` block.
The same file is
[`templates/github/lcv-checklists.yml`](https://github.com/linkml/linkml-checklist-validator/blob/main/templates/github/lcv-checklists.yml)
in the LCV repository.
It runs on `pull_request` and on `merge_group`, so it works with a merge
queue. It works out which artifacts the PR adds or changes by running
`git diff` against the base sha, and finds each one's checklists added in the
same PR. It fails when an artifact has none, and runs `lcv check
--format github` on each one it finds. Problems appear as annotations on the
checklist lines, with a markdown report in the job summary.

```yaml
# Copy to .github/workflows/lcv-checklists.yml and edit the env block.
#
# For every artifact a PR adds or changes, require a checklist added in the
# same PR, and run `lcv check` on it. Starts warn-only: set the repository
# variable LCV_ENFORCE=true (Settings > Secrets and variables > Actions >
# Variables) to make failures fail the job, then mark the job as a required
# status check.
name: Checklists

on:
  pull_request:
  merge_group:

permissions:
  contents: read

env:
  # The project's rubric schema.
  RUBRIC: rubrics/gene_review_rubric.yaml
  # Git pathspec of the artifacts that need a checklist.
  ARTIFACTS: "genes/*/*/*-ai-review.yaml"
  # A checklist for <dir>/<file> lives at $CHECKLIST_ROOT/<dir>/<session-id>.checklist.yaml,
  # next to the provenance record of the same session.
  CHECKLIST_ROOT: history
  # How to run lcv; pin the version you have tested.
  LCV: uvx --from linkml-checklist-validator==0.1.* lcv
  LCV_ENFORCE: ${{ vars.LCV_ENFORCE || 'false' }}

jobs:
  checklists:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: astral-sh/setup-uv@v6
      - name: Check the checklist of every changed artifact
        env:
          BASE_SHA: ${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha }}
        run: |
          set -euo pipefail
          warn=""; level=error
          if [ "$LCV_ENFORCE" != "true" ]; then warn="--warn"; level=warning; fi
          summary="${GITHUB_STEP_SUMMARY:-/dev/null}"
          status=0
          changed=$(git diff --name-only --diff-filter=AMR "$BASE_SHA"...HEAD -- "$ARTIFACTS")
          if [ -z "$changed" ]; then
            echo "No changed artifacts match $ARTIFACTS."
            exit 0
          fi
          while IFS= read -r artifact; do
            dir="$CHECKLIST_ROOT/$(dirname "$artifact")"
            checklists=$(git diff --name-only --diff-filter=AMR "$BASE_SHA"...HEAD -- "$dir/*.checklist.yaml")
            if [ -z "$checklists" ]; then
              echo "::$level file=$artifact::no checklist: this PR changes $artifact but adds no $dir/<session-id>.checklist.yaml (create one with: lcv skeleton $RUBRIC $artifact -o $dir/<session-id>.checklist.yaml)"
              printf -- '- %s `%s`: no checklist in `%s/`\n' "$([ -n "$warn" ] && echo ⚠️ || echo ❌)" "$artifact" "$dir" >> "$summary"
              [ -n "$warn" ] || status=1
              continue
            fi
            while IFS= read -r checklist; do
              $LCV check "$RUBRIC" "$checklist" "$artifact" --format github $warn --summary "$summary" || status=1
            done <<< "$checklists"
          done <<< "$changed"
          exit $status
```

### Roll out warn-only, then require it

1. **Warn-only (default).** With `LCV_ENFORCE` unset, every problem is a
   `::warning` and the job passes. Leave it like this for a week or two, read
   the job summaries, and fix the rubric where its items are noisy or unclear.
2. **Enforce.** Set the repository variable `LCV_ENFORCE=true` (Settings >
   Secrets and variables > Actions > Variables). Problems become `::error` and
   fail the job.
3. **Require.** Add the `checklists` job as a required status check in the
   branch protection rule or ruleset for `main`. If you use a merge queue, keep
   the `merge_group` trigger, or queued PRs will wait forever for the check.

Pin the version in `LCV` and bump it deliberately. A new LCV release can add
checks.

## 5. AI reviewers: start from the checklist

An AI reviewer workflow (for example one using `anthropics/claude-code-action`)
should read the PR's checklist before the diff. Include something like this
in its prompt:

```markdown
This PR includes a filled checklist (`history/**/*.checklist.yaml`) for each
changed artifact. Treat it as the author's claims, not as facts.

1. Review `fail` items first. Is the remediation done in this PR, or only promised?
2. Then `not_applicable` items. Does the reason really show the requirement
   does not apply, or is it an item the author skipped?
3. For `pass` items, verify the evidence. Each `excerpt` must appear verbatim in
   its `reference_id`. Rerun the `command` entries where you can and compare
   with `output_digest`. Each `entity_id` must match its `entity_label`. Report
   any pass whose evidence does not hold up.
4. For a pass without evidence, spot-check the claim against the artifact,
   starting with critical-severity items.
5. In coverage checks, look at `not_examined` reasons. "No time" is not a reason.

Report discrepancies between the checklist and the artifact as review comments
on the checklist line.
```

The reviewer does not need to recheck what CI already enforces: coverage,
unfilled items and schema validity. Its time is better spent on the evidence
behind each verdict.
