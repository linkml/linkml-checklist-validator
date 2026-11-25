# Pilot: ai-gene-review

| File | What it is |
|---|---|
| `gene_review_rubric.yaml` | The GeneReviewRubric schema, self-contained and implementing the ARR shapes |
| `AKAIN1-ai-review.yaml` | A sample artifact trimmed from ai-gene-review (4 annotations, 4 references) |
| `AKAIN1-rubric-pass.yaml` | A filled rubric that passes `arr check` |
| `AKAIN1-rubric-fail.yaml` | A filled rubric that fails coverage and validation; its header lists each deliberate failure |

```bash
arr skeleton gene_review_rubric.yaml AKAIN1-ai-review.yaml -o rubric.yaml
arr check gene_review_rubric.yaml AKAIN1-rubric-pass.yaml AKAIN1-ai-review.yaml
```

The `review_file_validates` receipt in the passing rubric is real: it was
produced by running ai-gene-review's GeneReview schema over the trimmed file.
