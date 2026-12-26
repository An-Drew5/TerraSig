# Project specification

## Goal

Investigate whether satellite-derived observations around Cushing, Oklahoma,
can provide useful information about crude oil storage and supply conditions.
This is a research question, not an established capability or a claim that a
forecast is possible.

## Initial context

Cushing is an important crude oil storage and pipeline hub. EIA Cushing
inventory figures are regional aggregates; they are not measurements of
individual terminals or tanks. Any comparison between remote observations and
those figures must account for the difference in spatial scope and measurement
meaning.

## Initial scope

- Establish a maintainable Python project and document data boundaries.
- Research the availability, limitations, and validation needs of relevant
  satellite-derived observations and public reference data.
- Keep provenance and known uncertainty explicit as research progresses.

## Out of scope for this foundation

- Satellite imagery acquisition, processing, or interpretation.
- Claims that any external API or data source is connected or working.
- Fabricated satellite observations, measurements, or predictions.
- An operational forecasting or trading system.

## Data principles

Raw observations, derived measurements, and predictions must remain separate
artifacts with traceable lineage. An observed or reported inventory value must
not be represented as a terminal-level satellite measurement. Local data files
belong under `data/` and are excluded from version control.
