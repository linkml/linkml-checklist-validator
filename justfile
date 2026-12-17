# linkml-checklist-validator tasks. Run `just` to list them.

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
    uv run linkml lint src/linkml_checklist_validator/schema/lcv.yaml
    # the example's checks carry their text in lcv:question, so missing descriptions are only warnings
    uv run linkml lint --ignore-warnings {{example}}/gene_review_rubric.yaml
    uv run linkml lint --ignore-warnings examples/quickstart/rubric.yaml

# Build the sdist and wheel into dist/ and check their metadata for PyPI
build:
    rm -rf dist
    uv build
    uvx twine check --strict dist/*

# Generate the reference pages: the metamodel from lcv.yaml, and the CLI from the Typer app
gen-doc:
    rm -rf docs/metamodel
    uv run gen-doc src/linkml_checklist_validator/schema/lcv.yaml -d docs/metamodel --subfolder-type-separation --hierarchical-class-view
    # typer escapes quotes as HTML entities, which code spans would show literally
    uv run typer linkml_checklist_validator.cli utils docs --name lcv --title "CLI reference" \
        | uv run python -c "import html, sys; sys.stdout.write(html.unescape(sys.stdin.read()))" > docs/cli.md

# Build the documentation site into site/, failing on broken links or nav
docs-build: gen-doc
    uv run --group docs mkdocs build --strict

# Serve the documentation locally with live reload
docs-serve: gen-doc
    uv run --group docs mkdocs serve

# Format Python code
format:
    uv run ruff format src tests
    uv run ruff check --fix src tests

# Regenerate the example skeleton for the AKAIN1 sample review
example-skeleton:
    uv run lcv skeleton {{example}}/gene_review_rubric.yaml {{example}}/AKAIN1-ai-review.yaml -o {{example}}/AKAIN1-rubric-skeleton.yaml

# Check the passing example rubric
example-check:
    uv run lcv check {{example}}/gene_review_rubric.yaml {{example}}/AKAIN1-rubric-pass.yaml {{example}}/AKAIN1-ai-review.yaml

# Check the passing example rubric with plain `linkml validate` plus the LCV coverage plugin
example-validate:
    uv run linkml validate --config {{example}}/linkml-validate-config.yaml {{example}}/AKAIN1-rubric-pass.yaml
