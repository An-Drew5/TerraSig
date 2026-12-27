"""Mocked HTTP tests for Copernicus STAC searches."""

import io
import json
from typing import Any
from unittest.mock import call, patch
from urllib.error import HTTPError
from urllib.request import Request

from terrasig.satellite_feasibility import (
    SatelliteCollection,
    SatelliteFeasibilityClient,
    availability_report_json,
)

ENDPOINT = "https://stac.example.test/v1/"


class FakeResponse:
    """Small context-managed response double for urllib."""

    def __init__(self, payload: Any) -> None:
        self.payload = (
            payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        )

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.payload


def _feature(item_id: str) -> dict[str, Any]:
    return {
        "type": "Feature",
        "id": item_id,
        "collection": "sentinel-2-l2a",
        "geometry": None,
        "properties": {
            "datetime": "2025-01-02T10:00:00Z",
            "platform": "sentinel-2a",
            "eo:cloud_cover": 12.5,
        },
    }


def _search(client: SatelliteFeasibilityClient):
    return client.search(
        facility_identifier="facility-test",
        bbox_wgs84=(-97.0, 35.0, -96.0, 36.0),
        start_date="2025-01-01",
        end_date="2025-01-31",
        collection=SatelliteCollection.SENTINEL_2_L2A,
    )


def test_search_follows_next_links_and_uses_configured_timeout() -> None:
    pages = [
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-page-1")],
                "links": [{"rel": "next", "href": "?page=2"}],
            }
        ),
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-page-2")],
                "links": [],
            }
        ),
    ]
    client = SatelliteFeasibilityClient(
        endpoint=ENDPOINT,
        timeout=7.5,
        page_size=1,
    )

    with patch(
        "terrasig.satellite_feasibility.client.urlopen", side_effect=pages
    ) as mocked_urlopen:
        result = _search(client)

    assert [item.item_id for item in result.observations] == [
        "synthetic-page-1",
        "synthetic-page-2",
    ]
    assert result.query_status == "complete"
    assert mocked_urlopen.call_count == 2
    first_request = mocked_urlopen.call_args_list[0].args[0]
    second_request = mocked_urlopen.call_args_list[1].args[0]
    assert isinstance(first_request, Request)
    assert first_request.full_url == f"{ENDPOINT}search"
    assert first_request.get_method() == "POST"
    assert json.loads(first_request.data) == {
        "collections": ["sentinel-2-l2a"],
        "bbox": [-97.0, 35.0, -96.0, 36.0],
        "datetime": "2025-01-01T00:00:00Z/2025-01-31T23:59:59.999999Z",
        "limit": 1,
    }
    assert second_request.full_url == f"{ENDPOINT}search?page=2"
    assert second_request.get_method() == "GET"
    assert mocked_urlopen.call_args_list == [
        call(first_request, timeout=7.5),
        call(second_request, timeout=7.5),
    ]


def test_empty_search_results_are_a_successful_empty_report() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.urlopen",
        return_value=FakeResponse({"type": "FeatureCollection", "features": []}),
    ):
        result = _search(client)

    report = json.loads(availability_report_json(result))
    assert report["query_status"] == "complete"
    assert report["observation_counts"] == {"sentinel-2-l2a": 0}
    assert report["observation_dates"] == {"sentinel-2-l2a": []}
    assert report["errors"] == []


def test_http_error_is_reported_with_collection_context() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    error = HTTPError(
        f"{ENDPOINT}search",
        503,
        "service unavailable",
        hdrs=None,
        fp=io.BytesIO(b""),
    )
    with patch(
        "terrasig.satellite_feasibility.client.urlopen",
        side_effect=error,
    ):
        result = _search(client)

    assert result.query_status == "failed"
    assert result.issues[0].collection == "sentinel-2-l2a"
    assert "HTTP 503" in result.issues[0].message


def test_malformed_search_response_is_reported() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.urlopen",
        return_value=FakeResponse({"type": "FeatureCollection"}),
    ):
        result = _search(client)

    assert result.query_status == "failed"
    assert "features array" in result.issues[0].message


def test_a_malformed_feature_fails_its_collection() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.urlopen",
        return_value=FakeResponse(
            {"type": "FeatureCollection", "features": [{"properties": {}}]}
        ),
    ):
        result = _search(client)

    assert result.query_status == "failed"
    assert "valid id" in result.issues[0].message


def test_search_reports_partial_success_across_both_collections() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    http_error = HTTPError(
        f"{ENDPOINT}search",
        503,
        "service unavailable",
        hdrs=None,
        fp=io.BytesIO(b""),
    )
    successful_page = {
        "type": "FeatureCollection",
        "features": [_feature("synthetic-s2-item")],
        "links": [],
    }

    with patch(
        "terrasig.satellite_feasibility.client.urlopen",
        side_effect=[http_error, FakeResponse(successful_page)],
    ) as mocked_urlopen:
        result = client.search(
            facility_identifier="facility-test",
            bbox_wgs84=(-97.0, 35.0, -96.0, 36.0),
            start_date="2025-01-01",
            end_date="2025-01-31",
            collection=[
                SatelliteCollection.SENTINEL_1_GRD,
                SatelliteCollection.SENTINEL_2_L2A,
            ],
        )

    assert result.query_status == "partial"
    assert len(result.observations) == 1
    assert result.issues[0].collection == "sentinel-1-grd"
    report = json.loads(availability_report_json(result))
    assert report["observation_counts"] == {
        "sentinel-1-grd": 0,
        "sentinel-2-l2a": 1,
    }
    assert mocked_urlopen.call_count == 2
    first_body = json.loads(mocked_urlopen.call_args_list[0].args[0].data)
    second_body = json.loads(mocked_urlopen.call_args_list[1].args[0].data)
    assert first_body["collections"] == ["sentinel-1-grd"]
    assert second_body["collections"] == ["sentinel-2-l2a"]


def test_pagination_cannot_leave_catalogue_origin() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.urlopen",
        return_value=FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [],
                "links": [{"rel": "next", "href": "https://other.example.test/page"}],
            }
        ),
    ):
        result = _search(client)

    assert result.query_status == "failed"
    assert "outside the configured catalogue" in result.issues[0].message
