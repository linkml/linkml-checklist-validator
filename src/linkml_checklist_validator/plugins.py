"""LCV checks packaged as LinkML validator plugins.

The coverage check that ``lcv check`` runs first is also available as a
plugin for ``linkml validate``. The approach follows linkml-term-validator and
linkml-reference-validator. Put it in a validate config:

.. code-block:: yaml

    schema: gene_review_rubric.yaml
    target_class: GeneReviewRubric
    plugins:
      JsonschemaValidationPlugin:
        closed: true
      linkml_checklist_validator.plugins.ChecklistCoveragePlugin:
        artifact: AKAIN1-ai-review.yaml   # optional; defaults to the rubric's subject

and run ``linkml validate --config that.yaml filled-rubric.yaml``.

>>> from linkml.validator import Validator
>>> from linkml_checklist_validator.rubric import EXAMPLE_SCHEMA
>>> artifact = EXAMPLE_SCHEMA.parent / "AKAIN1-ai-review.yaml"
>>> validator = Validator(str(EXAMPLE_SCHEMA),
...     validation_plugins=[ChecklistCoveragePlugin(artifact=str(artifact))])
>>> report = validator.validate({"annotation_reviews": {}}, "GeneReviewRubric")
>>> report.results[0].message
'missing: GO_REF:0000107 [publications_checked]'
"""

from collections.abc import Iterator

from linkml.validator.plugins import ValidationPlugin
from linkml.validator.report import Severity, ValidationResult
from linkml.validator.validation_context import ValidationContext

from linkml_checklist_validator.checks import coverage_errors, unfilled_errors
from linkml_checklist_validator.rubric import RubricSchema


class ChecklistCoveragePlugin(ValidationPlugin):
    """Check that a filled rubric covers every item of the artifact it is about,
    and that no skeleton placeholder (``FILL_IN``, ``INSTRUCTIONS: ...``) is left.

    :param artifact: path of the artifact under review, or a list of paths for a
        rubric with ``lcv:unit: files``. If omitted, the value of the rubric's
        subject slot (the slot playing ``lcv:subject``) is used as the path,
        resolved against the current directory.
    """

    def __init__(self, artifact: str | list[str] | None = None):
        self.artifact = artifact

    def process(self, instance: dict, context: ValidationContext) -> Iterator[ValidationResult]:
        rs = RubricSchema(context.schema_view)
        for error in unfilled_errors(rs, instance):
            yield self._result(error, "lcv-unfilled")
        paths = self.artifact or instance.get(rs.roles(rs.rubric_class()).get("subject"))
        if paths is None:
            yield self._result("no artifact: configure `artifact` or fill the subject slot")
            return
        paths = [paths] if isinstance(paths, str) else paths
        if rs.unit() == "file" and len(paths) != 1:
            yield self._result(f"{rs.rubric_class()} reviews one artifact; got {len(paths)}")
            return
        for error in coverage_errors(rs, instance, rs.load_unit(paths)):
            yield self._result(error)

    @staticmethod
    def _result(message: str, kind: str = "lcv-coverage") -> ValidationResult:
        return ValidationResult(type=kind, severity=Severity.ERROR, message=message)
