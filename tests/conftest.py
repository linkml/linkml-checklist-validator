from pathlib import Path

import pytest
import yaml

from linkml_checklist_validator.rubric import RubricSchema

EXAMPLE = Path(__file__).parents[1] / "examples" / "ai-gene-review"


@pytest.fixture
def example_dir() -> Path:
    return EXAMPLE


@pytest.fixture
def schema_path() -> Path:
    return EXAMPLE / "gene_review_rubric.yaml"


@pytest.fixture
def rs(schema_path) -> RubricSchema:
    return RubricSchema(schema_path)


@pytest.fixture
def artifact_path() -> Path:
    return EXAMPLE / "AKAIN1-ai-review.yaml"


@pytest.fixture
def artifact(artifact_path):
    return yaml.safe_load(artifact_path.read_text())


@pytest.fixture
def passing():
    return yaml.safe_load((EXAMPLE / "AKAIN1-rubric-pass.yaml").read_text())


@pytest.fixture
def failing():
    return yaml.safe_load((EXAMPLE / "AKAIN1-rubric-fail.yaml").read_text())
