"""Tests for catalogue search input validation."""

from datetime import date

import pytest

from terrasig.satellite_feasibility import (
    InputValidationError,
    SatelliteCollection,
)
from terrasig.satellite_feasibility.validation import validate_search_request


def _validate(**overrides: object):
    values: dict[str, object] = {
        "facility_identifier": "facility-1",
        "bbox_wgs84": (-97.0, 35.0, -96.0, 36.0),
        "start_date": "2025-01-01",
        "end_date": "2025-01-31",
        "collections": SatelliteCollection.SENTINEL_1_GRD,
    }
    values.update(overrides)
    return validate_search_request(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bbox",
    [
        (-181, 35, -96, 36),
        (-97, -91, -96, 36),
        (-96, 35, -97, 36),
        (-97, 36, -96, 35),
        (-97, 35, float("nan"), 36),
        (-97, 35, -96),
    ],
)
def test_rejects_invalid_wgs84_bounding_boxes(bbox: object) -> None:
    with pytest.raises(InputValidationError):
        _validate(bbox_wgs84=bbox)


def test_rejects_empty_facility_identifier() -> None:
    with pytest.raises(InputValidationError, match="Facility identifier"):
        _validate(facility_identifier="  ")


def test_rejects_invalid_or_reversed_dates() -> None:
    with pytest.raises(InputValidationError, match="Start date"):
        _validate(start_date="2025-02-01", end_date="2025-01-31")
    with pytest.raises(InputValidationError, match="Invalid ISO date"):
        _validate(start_date="not-a-date")


def test_includes_whole_end_date_and_deduplicates_collections() -> None:
    request = _validate(
        start_date=date(2025, 1, 1),
        end_date=date(2025, 1, 31),
        collections=[
            SatelliteCollection.SENTINEL_2_L2A,
            SatelliteCollection.SENTINEL_2_L2A,
        ],
    )

    assert request.start_datetime == "2025-01-01T00:00:00Z"
    assert request.end_datetime == "2025-01-31T23:59:59.999999Z"
    assert request.collections == (SatelliteCollection.SENTINEL_2_L2A,)
