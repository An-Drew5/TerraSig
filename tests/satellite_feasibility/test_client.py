"""Mocked HTTP tests for Copernicus STAC searches."""

import io
import json
from typing import Any
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from terrasig.satellite_feasibility import (
    CatalogueRedirectError,
    SatelliteCollection,
    SatelliteFeasibilityClient,
    availability_report_json,
    observation_catalogue_json,
)
from terrasig.satellite_feasibility.client import _SameOriginRedirectHandler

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


def _feature(item_id: str, collection: str = "sentinel-2-l2a") -> dict[str, Any]:
    return {
        "type": "Feature",
        "id": item_id,
        "collection": collection,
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

    with patch.object(client, "_open_request", side_effect=pages) as mocked_open:
        result = _search(client)

    assert [item.item_id for item in result.observations] == [
        "synthetic-page-1",
        "synthetic-page-2",
    ]
    assert result.query_status == "complete"
    assert result.successful_collections == (SatelliteCollection.SENTINEL_2_L2A,)
    assert result.incomplete_collections == ()
    assert mocked_open.call_count == 2
    first_request = mocked_open.call_args_list[0].args[0]
    second_request = mocked_open.call_args_list[1].args[0]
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
    assert client.timeout == 7.5


def test_empty_search_results_are_a_successful_empty_report() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.SatelliteFeasibilityClient._open_request",
        return_value=FakeResponse({"type": "FeatureCollection", "features": []}),
    ):
        result = _search(client)

    report = json.loads(availability_report_json(result))
    assert report["query_status"] == "complete"
    assert result.successful_collections == (SatelliteCollection.SENTINEL_2_L2A,)
    assert result.incomplete_collections == ()
    assert report["failed_collections"] == []
    assert report["incomplete_collections"] == []
    assert report["pages_retrieved"] == {"sentinel-2-l2a": 1}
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
        "terrasig.satellite_feasibility.client.SatelliteFeasibilityClient._open_request",
        side_effect=error,
    ):
        result = _search(client)

    assert result.query_status == "failed"
    assert result.successful_collections == ()
    assert result.incomplete_collections == ()
    assert result.issues[0].collection == "sentinel-2-l2a"
    assert "HTTP 503" in result.issues[0].message
    report = json.loads(availability_report_json(result))
    assert report["failed_collections"] == ["sentinel-2-l2a"]
    assert report["incomplete_collections"] == []
    assert report["successful_collections"] == []


def test_malformed_search_response_is_reported() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.SatelliteFeasibilityClient._open_request",
        return_value=FakeResponse({"type": "FeatureCollection"}),
    ):
        result = _search(client)

    assert result.query_status == "failed"
    assert "features array" in result.issues[0].message
    report = json.loads(availability_report_json(result))
    assert report["failed_collections"] == ["sentinel-2-l2a"]
    assert report["incomplete_collections"] == []
    assert report["items_received"] == {"sentinel-2-l2a": 0}
    assert report["pages_retrieved"] == {"sentinel-2-l2a": 0}


def test_malformed_feature_is_recorded_as_rejected_item() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.SatelliteFeasibilityClient._open_request",
        return_value=FakeResponse(
            {"type": "FeatureCollection", "features": [{"properties": {}}]}
        ),
    ):
        result = _search(client)

    assert result.query_status == "complete"
    assert result.rejected_items[0].item_id is None
    assert "valid id" in result.rejected_items[0].reason
    report = json.loads(availability_report_json(result))
    assert report["items_received"] == {"sentinel-2-l2a": 1}
    assert report["observation_counts"] == {"sentinel-2-l2a": 0}
    assert report["rejected_counts"] == {"sentinel-2-l2a": 1}


def test_mixed_items_preserve_valid_observations_and_record_rejections() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch.object(
        client,
        "_open_request",
        return_value=FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [
                    _feature("synthetic-valid"),
                    {"id": "synthetic-invalid", "properties": None},
                ],
            }
        ),
    ):
        result = _search(client)

    assert [item.item_id for item in result.observations] == ["synthetic-valid"]
    assert result.rejected_items[0].item_id == "synthetic-invalid"
    assert "properties object" in result.rejected_items[0].reason
    report = json.loads(availability_report_json(result))
    assert report["items_received"] == {"sentinel-2-l2a": 2}
    assert report["observation_counts"] == {"sentinel-2-l2a": 1}
    assert report["rejected_counts"] == {"sentinel-2-l2a": 1}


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
        "terrasig.satellite_feasibility.client.SatelliteFeasibilityClient._open_request",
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
    assert result.successful_collections == (SatelliteCollection.SENTINEL_2_L2A,)
    assert result.incomplete_collections == ()
    assert len(result.observations) == 1
    assert result.issues[0].collection == "sentinel-1-grd"
    report = json.loads(availability_report_json(result))
    assert report["observation_counts"] == {
        "sentinel-1-grd": 0,
        "sentinel-2-l2a": 1,
    }
    assert report["failed_collections"] == ["sentinel-1-grd"]
    assert report["successful_collections"] == ["sentinel-2-l2a"]
    assert report["incomplete_collections"] == []
    assert mocked_urlopen.call_count == 2
    first_body = json.loads(mocked_urlopen.call_args_list[0].args[0].data)
    second_body = json.loads(mocked_urlopen.call_args_list[1].args[0].data)
    assert first_body["collections"] == ["sentinel-1-grd"]
    assert second_body["collections"] == ["sentinel-2-l2a"]


def test_pagination_cannot_leave_catalogue_origin() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch(
        "terrasig.satellite_feasibility.client.SatelliteFeasibilityClient._open_request",
        return_value=FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [],
                "links": [{"rel": "next", "href": "https://other.example.test/page"}],
            }
        ),
    ):
        result = _search(client)

    assert result.query_status == "partial"
    assert result.successful_collections == ()
    assert result.incomplete_collections == (SatelliteCollection.SENTINEL_2_L2A,)
    assert "outside the configured catalogue" in result.issues[0].message
    report = json.loads(availability_report_json(result))
    assert report["failed_collections"] == []
    assert report["incomplete_collections"] == ["sentinel-2-l2a"]
    assert report["successful_collections"] == []


def test_page_limit_preserves_results_and_marks_collection_incomplete() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT, max_pages=1)
    with patch.object(
        client,
        "_open_request",
        return_value=FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-before-limit")],
                "links": [{"rel": "next", "href": "?page=2"}],
            }
        ),
    ) as mocked_open:
        result = _search(client)

    assert mocked_open.call_count == 1
    assert len(result.observations) == 1
    assert result.query_status == "partial"
    assert result.incomplete_collections == (SatelliteCollection.SENTINEL_2_L2A,)
    assert "maximum of 1 pages" in result.issues[0].message
    report = json.loads(availability_report_json(result))
    assert report["incomplete_collections"] == ["sentinel-2-l2a"]


def test_positive_integer_page_limit_is_required() -> None:
    for invalid in (0, -1, True, 1.5):
        try:
            SatelliteFeasibilityClient(endpoint=ENDPOINT, max_pages=invalid)
        except ValueError as exc:
            assert "maximum page count" in str(exc).lower()
        else:
            raise AssertionError(f"Expected page limit {invalid!r} to be rejected")


def test_same_origin_redirect_is_allowed_with_effective_port_matching() -> None:
    handler = _SameOriginRedirectHandler("https://stac.example.test/v1/")
    request = Request(f"{ENDPOINT}search", data=b'{"query":"safe"}')

    redirected = handler.redirect_request(
        request,
        None,
        307,
        "Temporary Redirect",
        {},
        "https://STAC.example.test:443/v1/search-mirror",
    )

    assert redirected is not None
    assert redirected.full_url == "https://STAC.example.test:443/v1/search-mirror"
    assert redirected.get_method() == "POST"
    assert redirected.data == request.data


def test_pagination_completes_below_configured_page_limit() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT, max_pages=2)
    pages = [
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-first-page")],
                "links": [{"rel": "next", "href": "?page=2"}],
            }
        ),
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-second-page")],
                "links": [],
            }
        ),
    ]
    with patch.object(client, "_open_request", side_effect=pages):
        result = _search(client)

    assert result.query_status == "complete"
    assert len(result.observations) == 2
    assert result.issues == ()


def test_later_page_error_preserves_items_from_prior_pages() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT, max_pages=3)
    page_error = HTTPError(
        f"{ENDPOINT}search?page=2",
        502,
        "bad gateway",
        hdrs=None,
        fp=io.BytesIO(b""),
    )
    pages = [
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-retained-page")],
                "links": [{"rel": "next", "href": "?page=2"}],
            }
        ),
        page_error,
    ]
    with patch.object(client, "_open_request", side_effect=pages):
        result = _search(client)

    assert [item.item_id for item in result.observations] == ["synthetic-retained-page"]
    assert result.query_status == "partial"
    assert not result.issues[0].failed_entirely
    assert result.successful_collections == ()
    assert result.incomplete_collections == (SatelliteCollection.SENTINEL_2_L2A,)
    report = json.loads(availability_report_json(result))
    assert report["failed_collections"] == []
    assert report["incomplete_collections"] == ["sentinel-2-l2a"]
    assert report["items_received"] == {"sentinel-2-l2a": 1}
    assert report["pages_retrieved"] == {"sentinel-2-l2a": 1}


def test_malformed_later_page_preserves_results_and_marks_incomplete() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT, max_pages=3)
    pages = [
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-before-malformed-page")],
                "links": [{"rel": "next", "href": "?page=2"}],
            }
        ),
        FakeResponse({"type": "FeatureCollection"}),
    ]
    with patch.object(client, "_open_request", side_effect=pages):
        result = _search(client)

    assert [item.item_id for item in result.observations] == [
        "synthetic-before-malformed-page"
    ]
    assert result.query_status == "partial"
    assert result.issues[0].failed_entirely is False
    assert result.successful_collections == ()
    assert result.incomplete_collections == (SatelliteCollection.SENTINEL_2_L2A,)
    assert result.pages_retrieved == {"sentinel-2-l2a": 1}
    assert result.items_received == {"sentinel-2-l2a": 1}

    report = json.loads(availability_report_json(result))
    assert report["failed_collections"] == []
    assert report["incomplete_collections"] == ["sentinel-2-l2a"]
    assert report["pages_retrieved"] == {"sentinel-2-l2a": 1}
    assert report["items_received"] == {"sentinel-2-l2a": 1}


def test_duplicate_items_across_pages_are_recorded_and_not_counted_twice() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT, max_pages=2)
    pages = [
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [
                    _feature("synthetic-repeat"),
                    _feature("synthetic-unique"),
                ],
                "links": [{"rel": "next", "href": "?page=2"}],
            }
        ),
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-repeat")],
                "links": [],
            }
        ),
    ]
    with patch.object(client, "_open_request", side_effect=pages):
        result = _search(client)

    assert [item.item_id for item in result.observations] == [
        "synthetic-repeat",
        "synthetic-unique",
    ]
    assert len(result.duplicate_observations) == 1
    duplicate = result.duplicate_observations[0]
    assert (duplicate.collection, duplicate.item_id) == (
        "sentinel-2-l2a",
        "synthetic-repeat",
    )
    assert (duplicate.first_page, duplicate.duplicate_page) == (1, 2)
    assert result.normalized_counts == {"sentinel-2-l2a": 2}
    assert result.duplicate_counts == {"sentinel-2-l2a": 1}
    assert result.rejected_counts == {"sentinel-2-l2a": 0}
    report = json.loads(availability_report_json(result))
    assert report["items_received"] == {"sentinel-2-l2a": 3}
    assert report["normalized_counts"] == {"sentinel-2-l2a": 2}
    assert report["duplicate_counts"] == {"sentinel-2-l2a": 1}
    assert report["rejected_counts"] == {"sentinel-2-l2a": 0}
    assert report["duplicate_observations"][0]["item_id"] == "synthetic-repeat"


def test_same_item_id_in_different_collections_is_not_a_duplicate() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    pages = [
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("same-id", "sentinel-1-grd")],
                "links": [],
            }
        ),
        FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("same-id", "sentinel-2-l2a")],
                "links": [],
            }
        ),
    ]
    with patch.object(client, "_open_request", side_effect=pages):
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

    assert {(item.collection, item.item_id) for item in result.observations} == {
        ("sentinel-1-grd", "same-id"),
        ("sentinel-2-l2a", "same-id"),
    }
    assert result.duplicate_observations == ()


def test_reports_provenance_fields_and_package_version() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch.object(
        client,
        "_open_request",
        return_value=FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-provenance")],
                "links": [],
            }
        ),
    ):
        result = _search(client)

    report = json.loads(availability_report_json(result))
    catalogue = json.loads(observation_catalogue_json(result))
    assert report["pages_retrieved"] == {"sentinel-2-l2a": 1}
    assert report["items_received"] == {"sentinel-2-l2a": 1}
    assert report["normalized_counts"] == {"sentinel-2-l2a": 1}
    assert report["rejected_counts"] == {"sentinel-2-l2a": 0}
    assert report["duplicate_counts"] == {"sentinel-2-l2a": 0}
    assert report["package_version"] == "0.1.0"
    assert catalogue["pages_retrieved"] == report["pages_retrieved"]
    assert catalogue["items_received"] == report["items_received"]
    assert catalogue["normalized_counts"] == report["normalized_counts"]
    assert catalogue["rejected_counts"] == report["rejected_counts"]
    assert catalogue["duplicate_counts"] == report["duplicate_counts"]
    assert catalogue["query_timestamp"] == result.query_timestamp
    assert catalogue["source_catalogue"] == ENDPOINT
    assert catalogue["search_area"]["bbox_wgs84"] == [-97.0, 35.0, -96.0, 36.0]
    assert catalogue["date_range"]["start"] == "2025-01-01T00:00:00Z"
    assert catalogue["collections_searched"] == ["sentinel-2-l2a"]
    assert catalogue["page_size"] == 100
    assert catalogue["max_pages"] == 100
    assert catalogue["package_version"] == report["package_version"]


def test_cross_origin_redirect_is_rejected_before_forwarding_request_body() -> None:
    handler = _SameOriginRedirectHandler("https://stac.example.test/v1/")
    request = Request(f"{ENDPOINT}search", data=b'{"query":"private"}')

    try:
        handler.redirect_request(
            request,
            None,
            307,
            "Temporary Redirect",
            {},
            "https://other.example.test/collect",
        )
    except CatalogueRedirectError as exc:
        assert "outside the configured catalogue" in str(exc)
    else:
        raise AssertionError("Expected cross-origin redirect rejection")


def test_observation_catalogue_is_separate_and_has_search_provenance() -> None:
    client = SatelliteFeasibilityClient(endpoint=ENDPOINT)
    with patch.object(
        client,
        "_open_request",
        return_value=FakeResponse(
            {
                "type": "FeatureCollection",
                "features": [_feature("synthetic-observation")],
                "links": [],
            }
        ),
    ):
        result = _search(client)

    catalogue = json.loads(observation_catalogue_json(result))
    assert catalogue["catalogue_type"] == "terrasig_observation_catalogue"
    assert catalogue["facility_identifier"] == "facility-test"
    assert catalogue["source_catalogue"] == ENDPOINT
    assert catalogue["search_area"]["crs"] == "OGC:CRS84"
    item = catalogue["observations"][0]
    assert item["observation_id"] == "synthetic-observation"
    assert item["acquisition_instant"] == "2025-01-02T10:00:00Z"
    assert item["interval_start"] is None
    assert item["cloud_cover"] == 12.5
    assert json.dumps(
        catalogue, indent=2, sort_keys=True
    ) == observation_catalogue_json(result)
