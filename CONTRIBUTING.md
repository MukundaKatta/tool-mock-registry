# Contributing to tool-mock-registry

Thanks for your interest in contributing! `tool-mock-registry` is a mock tool
registry for testing agent tool-calling flows. This guide explains how to set up
your environment, make changes, and submit them.

## Development setup

This project requires **Python 3.10 or newer**. After cloning the repository,
install it in editable mode together with the development dependencies:

```bash
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

The package source lives under `src/tool_mock_registry/` and the tests live
under `tests/`.

## Running checks locally

The CI pipeline runs the same two checks on every push and pull request, so it
helps to run them locally before submitting:

```bash
# Lint
ruff check src/ tests/

# Tests
pytest -v --tb=short
```

Please make sure both commands pass before opening a pull request.

## Submitting changes

1. Fork the repository and create a topic branch from `main`
   (e.g. `feature/my-change` or `fix/some-bug`).
2. Make your change, keeping commits focused and well described.
3. Add or update tests so the behavior is covered.
4. Run `ruff` and `pytest` locally and confirm they pass.
5. Open a pull request against the `main` branch describing **what** changed and
   **why**.

## Reporting issues

If you find a bug or have a feature request, please open an issue and include:

- A clear description of the problem or proposal.
- Steps to reproduce (for bugs), including the Python version you are using.
- Any relevant logs or error output.

## Code style

- Follow the existing code style; `ruff` enforces linting rules for the project.
- Keep public APIs documented with clear docstrings.
- Prefer small, reviewable changes over large, sweeping ones.

## License

By contributing, you agree that your contributions will be licensed under the
[MIT License](LICENSE) that covers this project.
