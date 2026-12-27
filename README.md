# TerraSig

TerraSig is an early-stage, modular alternative-data intelligence platform for
commodity markets. Its initial research question is whether satellite-derived
observations around Cushing, Oklahoma, can provide useful information about
crude oil storage and supply conditions.

The first functional module searches the public Copernicus Data Space STAC
catalogue for Sentinel-1 GRD and Sentinel-2 L2A item metadata. It does not
download or process imagery, include fabricated observations, or infer a
facility boundary from its identifier.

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

## Satellite catalogue availability search

Supply a WGS84 bounding box in west, south, east, north order and the actual
date range of interest. The facility identifier is only included in the report;
the module does not look up facility boundaries.

```python
from terrasig.satellite_feasibility import (
    SatelliteCollection,
    SatelliteFeasibilityClient,
    availability_report_json,
    observation_catalogue_json,
)

client = SatelliteFeasibilityClient(timeout=20)
# Get this bbox from an authoritative facility or area-of-interest source.
result = client.search(
    facility_identifier="facility-identifier",
    bbox_wgs84=your_authoritative_wgs84_bbox,
    start_date="2025-01-01",
    end_date="2025-01-31",
    collection=[
        SatelliteCollection.SENTINEL_1_GRD,
        SatelliteCollection.SENTINEL_2_L2A,
    ],
)
print(availability_report_json(result))
print(observation_catalogue_json(result))
```

The **availability summary** is a compact per-collection report: normalized
observation counts (`observation_counts` / `normalized_counts`) and instant
dates, items received, rejected-item counts and
reasons, duplicate counts, successful/failed/incomplete collections, errors,
and query status.
`complete` means the requested catalogue pages completed; it does not mean all
returned items were valid. `partial` indicates retained results with an
incomplete collection (at least one valid response page was read but retrieval
did not complete), or a completed collection alongside a collection that failed
before its first valid page. `failed_collections` lists only collections that
failed before any valid page; `incomplete_collections` lists collections that
returned one or more valid pages but could not finish. Such collections are
never listed as successful. `failed` means no collection completed or returned
a valid page.

The **observation catalogue** is a separate, provenance-rich export of each
normalized STAC item, including temporal instant or interval metadata, geometry,
bounding box, platform, applicable cloud cover, and processing properties.
Missing metadata remains null. Rejected items appear in the summary with their
item ID when available and a reason; they are not emitted as observations.
Repeated `(collection, item_id)` entries are represented once, keeping the
first valid occurrence; duplicate occurrences and their page numbers are
reported separately for audit. Both reports record the query timestamp, source
endpoint, requested area/CRS, date range and collections, page/item counts, and
TerraSig version.

Geometry checks verify GeoJSON structure, coordinate values and ranges, and
polygon ring closure/minimum length. This is structural validation only, not a
full geometry or topology validity check; that belongs in a future geospatial
processing module.

The search performs STAC metadata queries only. Metadata availability is not
proof that imagery is suitable for measuring tank inventory. Sentinel-1 radar
and Sentinel-2 optical observations have different characteristics;
Sentinel-2 cloud cover is not a radar-quality metric. Catalogue coverage over
a bounding box does not establish that a terminal is fully covered or
representative of all Cushing storage. Tank fill-level detection and inventory
calculation are not implemented. Bounding boxes that cross the antimeridian
are not supported.
