# Prior art

## FHIR Questionnaire / QuestionnaireResponse

HL7 FHIR separates the form (`Questionnaire`) from a filled instance
(`QuestionnaireResponse`). ARR follows the same split: the project rubric schema
plays the Questionnaire, and a filled rubric YAML plays the QuestionnaireResponse.
The two differ in that FHIR keeps questions as data, while ARR makes them schema
elements. The mapping:

| FHIR Questionnaire | ARR / LinkML |
|---|---|
| `item.linkId` | slot name |
| `item.text` | `arr:question` annotation |
| `item.type` (boolean, choice, string, reference…) | slot `range` (a check class or enum) |
| `item.required` | `required: true` |
| `item.repeats` | `multivalued: true` |
| `item.answerOption` / `answerValueSet` | enum permissible values (ChoiceCheck answer) |
| `item.enableWhen` | LinkML `rules` (preconditions / postconditions) |
| `item.definition` | `arr:definition` |
| nested `item` (group) | a slot whose range is a class of further slots |
| `QuestionnaireResponse.status` (in-progress, completed…) | `status` (in_progress, completed) |
| `QuestionnaireResponse.subject` | `subject` |
| `QuestionnaireResponse.author` / `authored` | `filled_by` / `timestamp` |

FHIR has nothing like ARR's parametrized items or evidence receipts. A FHIR
form is fixed in advance. ARR items can expand to one entry per annotation in
the artifact, and an answer can carry quotes and commands that can be checked.

## Reporting guidelines

Biomedical reporting guidelines are checklists a submitter fills in, with the
location of each item in the manuscript as evidence:

- **CONSORT** (randomised trials) and **ARRIVE** (animal research) ask authors to
  point to where each item is reported. That pointer is a receipt. A "not
  reported" answer has to be stated rather than left out, which ARR mirrors with
  `not_applicable` and `not_examined` plus a reason.
- **PRISMA** (systematic reviews) includes a flow of records screened, excluded
  with reasons, and included. This is the CoverageCheck pattern: every candidate
  is accounted for.
- **MIAME / MINSEQE** (minimum information standards) are closer to
  schema-level required fields than to review rubrics.

The lesson ARR takes from these is that checklists work when each answer points
somewhere a reviewer can look, and they fail when they become ticked boxes.
Requiring a reason on every check and evidence on evidenced checks makes a
ticked box with nothing behind it look as empty as it is.

## Receipts

The "show me the receipts" post
(<https://chrismungall.substack.com/p/show-me-the-receipts-patterns-for>)
argues that agent output should not be trusted by inspecting reasoning traces.
Instead, each claim should come with a structured receipt that a verifier can
check: a PMID with a verbatim excerpt, or an identifier with its label (the
label acts as a checksum on the id). The verifier can be deterministic code
(linkml-reference-validator, linkml-term-validator) or a fast classifier, and
humans spot-check the receipts.

ARR applies the pattern to a review process rather than to a single
claim. Its `Evidence` class carries the post's pairings (reference_id +
excerpt, entity_id + entity_label) and adds two of its own: file_path + line,
and command + output_digest. `arr check` makes coverage claims checkable
against the artifact. A natural next step is to run the post's validators over
rubric evidence, so that each excerpt is shown to appear in its reference and
each label to match its id.
