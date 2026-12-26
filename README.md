# TerraSig

TerraSig is an early-stage, modular alternative-data intelligence platform for
commodity markets. Its initial research question is whether satellite-derived
observations around Cushing, Oklahoma, can provide useful information about
crude oil storage and supply conditions.

This repository contains the project foundation only. It does not process
satellite imagery, include fabricated observations, or claim that external data
APIs are operational.

## Project structure

```text
src/terrasig/       Importable Python package
tests/              Automated tests
docs/               Project specification, architecture, and research log
research/           Space for research materials and notes
data/
  raw/              Locally retained source observations
  derived/          Locally retained derived measurements
  predictions/      Locally retained model outputs
```

Files placed under `data/` are excluded from Git, except for empty directory
markers. Keep raw observations, derived measurements, and predictions distinct;
document provenance and transformations as this project develops.

## Development

The project targets Python 3.11 or newer and uses a `src`-based package layout.
Install the project and its development tools in an isolated environment:

```console
python -m venv .venv
# Activate the virtual environment using the command for your shell.
python -m pip install -e ".[dev]"
```

Run tests and quality checks:

```console
pytest
ruff check .
ruff format --check .
```

See [docs/PROJECT_SPEC.md](docs/PROJECT_SPEC.md) for scope and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
for the initial data architecture.
