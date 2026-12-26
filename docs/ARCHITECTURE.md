# Initial architecture

## Package layout

The Python package uses a `src` layout: importable code lives under
`src/terrasig/`, with tests in `tests/`. Runtime dependencies are intentionally
empty at this stage. Pytest and Ruff are optional development dependencies
configured in `pyproject.toml`.

## Data boundaries

The local `data/` workspace has separate locations for:

- `raw/`: source observations retained as received, with source and collection
  metadata.
- `derived/`: measurements created by documented transformations of source
  observations.
- `predictions/`: estimates or forecasts produced by future analytical models.

These are storage boundaries, not implemented processing pipelines. Local data
is Git-ignored; only empty directory markers are tracked. Do not mix prediction
outputs with source observations or derived measurements.

## Research framing

The initial investigation concerns satellite-derived observations near Cushing,
Oklahoma, and possible information about crude oil storage and supply
conditions. EIA Cushing inventory figures are regional aggregates, not direct
measurements of individual terminals. They may serve as a regional reference,
but comparisons must not imply terminal-level ground truth.

No satellite processing, external integration, model, or data feed is included
in this foundation. See [PROJECT_SPEC.md](PROJECT_SPEC.md) for scope and
[RESEARCH_LOG.md](RESEARCH_LOG.md) for research status.
