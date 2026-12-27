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
        _feature(),
        SatelliteCollection.SENTINEL_1_GRD,
    )

    assert record.cloud_cover is None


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
