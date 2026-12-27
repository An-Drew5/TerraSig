"""Tests for STAC item normalization."""

import pytest

from terrasig.satellite_feasibility import (
    MalformedCatalogueResponseError,
    SatelliteCollection,
)
from terrasig.satellite_feasibility.normalization import normalize_feature


def _feature(properties: dict[str, object] | None = None) -> dict[str, object]:
    return {
        "type": "Feature",
        "id": "synthetic-item-1",
        "collection": "sentinel-2-l2a",
        "geometry": {"type": "Point", "coordinates": [-96.0, 36.0]},
        "bbox": [-96.0, 35.0, -95.0, 36.0],
        "properties": {
            "datetime": "2025-01-02T10:00:00Z",
            "platform": "sentinel-2a",
            "eo:cloud_cover": 12.5,
            "processing:level": "L2A",
            **(properties or {}),
        },
    }


def test_normalizes_optional_observation_metadata() -> None:
    record = normalize_feature(
        _feature(),
        SatelliteCollection.SENTINEL_2_L2A,
        "https://stac.example/v1/",
    )

    assert record.item_id == "synthetic-item-1"
    assert record.collection == "sentinel-2-l2a"
    assert record.acquisition_datetime == "2025-01-02T10:00:00Z"
    assert record.bbox == [-96.0, 35.0, -95.0, 36.0]
    assert record.cloud_cover == 12.5
    assert record.platform == "sentinel-2a"
    assert record.processing_metadata == {"processing:level": "L2A"}
    assert record.source_catalogue == "https://stac.example/v1/"


def test_cloud_cover_is_not_used_for_sentinel_1() -> None:
    record = normalize_feature(
        {**_feature(), "collection": "sentinel-1-grd"},
        SatelliteCollection.SENTINEL_1_GRD,
    )

    assert record.cloud_cover is None


def test_normalizes_timezone_aware_timestamp_to_utc() -> None:
    record = normalize_feature(
        _feature({"datetime": "2025-01-02T12:30:00+02:30"}),
        SatelliteCollection.SENTINEL_2_L2A,
    )

    assert record.acquisition_datetime == "2025-01-02T10:00:00Z"
    assert record.temporal_status == "instant"
    assert record.temporal_metadata == {"datetime": "2025-01-02T12:30:00+02:30"}


def test_rejects_malformed_timestamp_values() -> None:
    for timestamp in ("yesterday", "2025-01-02", "2025-01-02T10:00:00"):
        with pytest.raises(MalformedCatalogueResponseError, match="RFC-3339"):
            normalize_feature(
                _feature({"datetime": timestamp}),
                SatelliteCollection.SENTINEL_2_L2A,
            )


def test_normalizes_interval_without_inventing_an_acquisition_instant() -> None:
    record = normalize_feature(
        _feature(
            {
                "datetime": None,
                "start_datetime": "2025-01-02T10:00:00+02:00",
                "end_datetime": "2025-01-02T12:00:00+02:00",
            }
        ),
        SatelliteCollection.SENTINEL_2_L2A,
    )

    assert record.temporal_status == "interval"
    assert record.acquisition_datetime is None
    assert record.interval_start == "2025-01-02T08:00:00Z"
    assert record.interval_end == "2025-01-02T10:00:00Z"
    assert record.temporal_metadata == {
        "datetime": None,
        "start_datetime": "2025-01-02T10:00:00+02:00",
        "end_datetime": "2025-01-02T12:00:00+02:00",
    }


def test_missing_temporal_metadata_is_explicit() -> None:
    record = normalize_feature(
        _feature({"datetime": None}),
        SatelliteCollection.SENTINEL_2_L2A,
    )

    assert record.temporal_status == "missing"
    assert record.acquisition_datetime is None
    assert record.interval_start is None
    assert record.interval_end is None
    assert record.temporal_metadata == {"datetime": None}


@pytest.mark.parametrize(
    "feature",
    [
        {"properties": {}},
        {"id": "synthetic-item-2", "properties": []},
        {
            "id": "synthetic-item-3",
            "properties": {"datetime": 123},
        },
        _feature({"eo:cloud_cover": 101}),
    ],
)
def test_rejects_malformed_item_metadata(feature: object) -> None:
    with pytest.raises(MalformedCatalogueResponseError):
        normalize_feature(feature, SatelliteCollection.SENTINEL_2_L2A)


@pytest.mark.parametrize(
    "geometry",
    [
        {"type": "Unknown", "coordinates": [0, 0]},
        {"type": "Point", "coordinates": [181, 0]},
        {"type": "LineString", "coordinates": [[0, 0]]},
        {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1]]]},
    ],
)
def test_rejects_invalid_geojson_geometry(geometry: object) -> None:
    with pytest.raises(MalformedCatalogueResponseError):
        normalize_feature(
            {**_feature(), "geometry": geometry},
            SatelliteCollection.SENTINEL_2_L2A,
        )
