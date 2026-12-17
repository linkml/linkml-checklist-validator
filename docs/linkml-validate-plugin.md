# Use the `linkml validate` plugin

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

The plugin reports the coverage (`missing:`, `unexpected:`, `duplicate:`) and
unfilled-placeholder stages of the [`lcv check` pipeline](design.md#the-lcv-check-pipeline)
in the same report as the JSON Schema validation.
