# Check rubrics in GitHub Actions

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

## The job summary

With `--summary`, each checked rubric appends a section like this to the
markdown file (in Actions, the job summary page):

```markdown
### ❌ lcv check: `AKAIN1-rubric-fail.yaml`

Artifacts: `AKAIN1-ai-review.yaml`.

| stage | problems |
|---|---|
| coverage | 3 |
| unfilled | 0 |
| validation | 4 |
| conformance | 0 |

- `missing: PMID:32296183 [publications_checked]`
- ...
```

## Configuring the template workflow

Copy [`lcv-checklists.yml`](https://github.com/linkml/linkml-checklist-validator/blob/main/templates/github/lcv-checklists.yml) to
`.github/workflows/` and edit its `env` block:

| Variable | Meaning |
|---|---|
| `RUBRIC` | The project's rubric schema |
| `ARTIFACTS` | Git pathspec of the artifacts that need a checklist |
| `CHECKLIST_ROOT` | A checklist for `<dir>/<file>` lives at `$CHECKLIST_ROOT/<dir>/<session-id>.checklist.yaml`, next to the provenance record of the same session |
| `LCV` | How to run lcv; pin the version you have tested |
| `LCV_ENFORCE` | Read from the repository variable of the same name; until it is `true` the job only warns |

For each artifact the PR adds or changes, the job looks for a checklist added
or changed in the same PR under `$CHECKLIST_ROOT/<dir>/` and runs `lcv check`
on it. An artifact with no checklist is reported with the `lcv skeleton`
command that would create one.

To enforce: set the repository variable `LCV_ENFORCE=true` (Settings → Secrets
and variables → Actions → Variables), then mark the job as a required status
check.
