# agent-review-rubric tasks. Run `just` to list them.

example := "examples/ai-gene-review"

default:
    @just --list

# Install dependencies
install:
    uv sync

# Run the full test suite (pytest, which includes doctests)
test: lint
    uv run pytest

# Run only the doctests in the package
doctest:
    uv run pytest --doctest-modules src

# Lint Python and the LinkML schemas
lint:
    uv run ruff check src tests
    uv run ruff format --check src tests
    uv run linkml lint src/agent_review_rubric/schema/arr.yaml
    # the example's checks carry their text in arr:question, so missing descriptions are only warnings
    uv run linkml lint --ignore-warnings {{example}}/gene_review_rubric.yaml

# Format Python code
format:
    uv run ruff format src tests
    uv run ruff check --fix src tests

# Regenerate the example skeleton for the AKAIN1 sample review
example-skeleton:
    uv run arr skeleton {{example}}/gene_review_rubric.yaml {{example}}/AKAIN1-ai-review.yaml -o {{example}}/AKAIN1-rubric-skeleton.yaml

# Check the passing example rubric
example-check:
    uv run arr check {{example}}/gene_review_rubric.yaml {{example}}/AKAIN1-rubric-pass.yaml {{example}}/AKAIN1-ai-review.yaml
