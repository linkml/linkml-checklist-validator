# Worked example: gene reviews

[`examples/ai-gene-review/`](https://github.com/linkml/linkml-checklist-validator/tree/main/examples/ai-gene-review/) contains a rubric for
[ai-gene-review](https://github.com/monarch-initiative/ai-gene-review) files and
a trimmed AKAIN1 review. Its items come from recurring review failures:

- every action is backed by supporting_text;
- no supporting_text is only a paper title;
- no action contradicts its own reason;
- an empty GOA file is explained;
- curated UniProt and GOA lines are weighed;
- every reference is examined.

A filled rubric belongs to one unit of work: here, the one gene review file a
PR changes, not the whole corpus. Corpus-wide completeness is
[linkml-data-qc](https://github.com/linkml/linkml-data-qc)'s job.

Per-annotation checks are parametrized over the artifact. The filter limits
them to annotations that need judgment, which is everything except IEA
annotations the review simply ACCEPTs:

```yaml
annotation_reviews:
  range: AnnotationReview
  multivalued: true
  inlined: true
  inlined_as_list: false
  annotations:
    lcv:parametrize_over: >-
      existing_annotations[] | select(.review.action != "ACCEPT" or .evidence_type != "IEA")
    lcv:parametrize_key: >-
      {term.id}|{evidence_type}|{original_reference_id?}|{supporting_entities?}|{qualifier?}|{isoform?}|{negated?}|{extensions[].term.id}
```

Of AKAIN1's four annotations, the IEA ACCEPT of GO:0005829 needs no entry. The
key is long because real GOA rows can share term, evidence and reference and
differ only in WITH/FROM, qualifier, isoform, negation or extensions. Rows a
review proposes (NEW) have no reference, so `{original_reference_id?}` is
optional. A list renders sorted and comma-joined, so a selected annotation's
key looks like `GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||`.

Generate the stub:

```bash
cd examples/ai-gene-review
lcv skeleton gene_review_rubric.yaml AKAIN1-ai-review.yaml -o rubric.yaml
```

```yaml
status: in_progress
review_file: AKAIN1-ai-review.yaml
reviewer: FILL_IN
timestamp: '2026-11-25T14:00:00Z'
...
annotation_reviews:
  GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||:
    # The ACCEPT, MODIFY or REMOVE action is backed by at least one supported_by entry ... [critical, deterministic]
    # INSTRUCTIONS: FILL IN AN OBJECT LIKE {verdict: pass, reason: "<why>", evidence: [{reference_id: PMID:..., excerpt: "<quote>"}]} (verdict: pass, fail or not_applicable; a fail also needs remediation)
    action_has_supporting_text:
      verdict: FILL_IN
      reason: 'INSTRUCTIONS: say why this holds for this artifact, naming what you checked'
      evidence: FILL_IN
    ...
```

Checking the untouched stub reports what is left to do, rather than enum and
type errors:

```console
$ lcv check gene_review_rubric.yaml rubric.yaml AKAIN1-ai-review.yaml
...
unfilled: reviewer
unfilled: review_file_validates (verdict, reason, evidence)
...
unfilled: annotation_reviews[GO:0051018|IDA|PMID:25653177||enables|||].action_matches_reason (verdict, reason)
FAIL (coverage: 4, unfilled: 15, validation: skipped, conformance: 0)
```

The agent fills in the rubric (see [`AKAIN1-rubric-pass.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/ai-gene-review/AKAIN1-rubric-pass.yaml)):

```yaml
    action_has_supporting_text:
      verdict: pass
      reason: The REMOVE cites PMID:32296183 with a quote from its abstract.
      evidence:
        - reference_id: PMID:32296183
          excerpt: Here we present a human 'all-by-all'
```

Then checks it:

```console
$ lcv check gene_review_rubric.yaml AKAIN1-rubric-fail.yaml AKAIN1-ai-review.yaml
missing: PMID:32296183 [publications_checked]
missing: GO:0051018|IDA|PMID:25653177||enables||| [annotation_reviews]
unexpected: GO:0051018|IEA|GO_REF:0000120|ARBA:ARBA00088054,UniProtKB:G3UWD5,ensembl:ENSMUSP00000131134|enables||| [annotation_reviews]
invalid: 'excerpt' is a required property in /curated_lines_weighed/evidence/0
invalid: 'reason' is a required property in /curated_lines_weighed
invalid: 'remediation' is a required property in /annotation_reviews/GO:0005515|IPI|PMID:32296183|UniProtKB:Q9HAT0|enables|||/action_matches_reason
invalid: 'reviewer' is a required property in /
FAIL (coverage: 3, unfilled: 0, validation: 4, conformance: 0)
```

The exit status is non-zero on any failure, so `lcv check` can gate a PR.

| File | What it is |
|---|---|
| [`gene_review_rubric.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/ai-gene-review/gene_review_rubric.yaml) | The GeneReviewRubric schema, self-contained and implementing the LCV shapes |
| [`AKAIN1-ai-review.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/ai-gene-review/AKAIN1-ai-review.yaml) | A sample artifact trimmed from ai-gene-review (4 annotations, 4 references) |
| [`AKAIN1-rubric-pass.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/ai-gene-review/AKAIN1-rubric-pass.yaml) | A filled rubric that passes `lcv check` |
| [`AKAIN1-rubric-fail.yaml`](https://github.com/linkml/linkml-checklist-validator/blob/main/examples/ai-gene-review/AKAIN1-rubric-fail.yaml) | A filled rubric that fails coverage and validation; its header lists each deliberate failure |

The `review_file_validates` receipt in the passing rubric is real: it was
produced by running ai-gene-review's GeneReview schema over the trimmed file.

To check this rubric in CI, see [GitHub Actions](github-actions.md).
