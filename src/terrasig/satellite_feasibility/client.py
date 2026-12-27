"""HTTP client for Copernicus Data Space STAC item searches."""

import json
import math
from datetime import UTC, datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

from terrasig.satellite_feasibility.constants import DEFAULT_STAC_ENDPOINT
from terrasig.satellite_feasibility.errors import (
    CatalogueError,
    CatalogueHTTPError,
    CatalogueRequestError,
    MalformedCatalogueResponseError,
)
from terrasig.satellite_feasibility.models import (
    ObservationRecord,
    SatelliteCollection,
    SearchIssue,
    SearchRequest,
    SearchResult,
)
from terrasig.satellite_feasibility.normalization import normalize_feature
from terrasig.satellite_feasibility.validation import (
    BBoxInput,
    CollectionInput,
    DateInput,
    validate_search_request,
)


class SatelliteFeasibilityClient:
    """Search public Sentinel STAC collections without downloading imagery."""

    def __init__(
        self,
        *,
        timeout: float = 30.0,
        endpoint: str = DEFAULT_STAC_ENDPOINT,
        page_size: int = 100,
    ) -> None:
        """Create a client with configurable request timeout and page size."""
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(float(timeout))
            or timeout <= 0
        ):
            raise ValueError("HTTP timeout must be a positive finite number.")
        endpoint_parts = urlsplit(endpoint) if isinstance(endpoint, str) else None
        if (
            endpoint_parts is None
            or endpoint_parts.scheme not in ("https", "http")
            or not endpoint_parts.netloc
            or endpoint_parts.username is not None
            or endpoint_parts.password is not None
        ):
            raise ValueError("STAC endpoint must be an HTTP or HTTPS URL.")
        if (
            isinstance(page_size, bool)
            or not isinstance(page_size, int)
            or page_size < 1
        ):
            raise ValueError("Page size must be a positive integer.")

        self.timeout = float(timeout)
        self.endpoint = endpoint.rstrip("/") + "/"
        self.page_size = page_size

    def search(
        self,
        *,
        facility_identifier: str,
        bbox_wgs84: BBoxInput,
        start_date: DateInput,
        end_date: DateInput,
        collection: CollectionInput,
    ) -> SearchResult:
        """Search one or more supported collections and retain per-collection errors.

        The facility identifier is metadata for the report. It is not used to
        infer a facility boundary; the caller must supply the actual WGS84 bbox.
        """
        request = validate_search_request(
            facility_identifier,
            bbox_wgs84,
            start_date,
            end_date,
            collection,
        )
        timestamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        observations: list[ObservationRecord] = []
        successful: list[SatelliteCollection] = []
        issues: list[SearchIssue] = []

        for selected_collection in request.collections:
            try:
                collection_observations = self._search_collection(
                    request, selected_collection
                )
            except CatalogueError as exc:
                issues.append(
                    SearchIssue(
                        collection=selected_collection.value,
                        message=str(exc),
                    )
                )
            else:
                successful.append(selected_collection)
                observations.extend(collection_observations)

        return SearchResult(
            request=request,
            observations=tuple(observations),
            successful_collections=tuple(successful),
            issues=tuple(issues),
            query_timestamp=timestamp,
            source_endpoint=self.endpoint,
        )

    def _search_collection(
        self, search_request: SearchRequest, collection: SatelliteCollection
    ) -> list[ObservationRecord]:
        """Fetch all pages and normalize items for one collection."""
        search_url = urljoin(self.endpoint, "search")
        payload: dict[str, Any] = {
            "collections": [collection.value],
            "bbox": list(search_request.bbox_wgs84),
            "datetime": (
                f"{search_request.start_datetime}/{search_request.end_datetime}"
            ),
            "limit": self.page_size,
        }
        page_url = search_url
        page_method = "POST"
        page_body: dict[str, Any] | None = payload
        visited: set[tuple[str, str, str]] = set()
        observations: list[ObservationRecord] = []

        while True:
            page_key = (
                page_url,
                page_method,
                json.dumps(page_body, sort_keys=True) if page_body is not None else "",
            )
            if page_key in visited:
                raise MalformedCatalogueResponseError(
                    "STAC pagination returned a repeated page URL."
                )
            visited.add(page_key)
            page = self._request_page(page_url, page_method, page_body)
            features = page.get("features")
            if not isinstance(features, list):
                raise MalformedCatalogueResponseError(
                    "STAC search response must contain a features array."
                )
            observations.extend(
                normalize_feature(feature, collection, self.endpoint)
                for feature in features
            )

            next_link = self._next_link(page)
            if next_link is None:
                return observations

            href = next_link.get("href")
            if not isinstance(href, str) or not href:
                raise MalformedCatalogueResponseError(
                    "STAC pagination link is missing a valid href."
                )
            next_url = urljoin(page_url, href)
            self._validate_page_url(next_url)
            method = next_link.get("method", "GET")
            if not isinstance(method, str) or method.upper() not in ("GET", "POST"):
                raise MalformedCatalogueResponseError(
                    f"Unsupported STAC pagination method: {method!r}."
                )
            page_method = method.upper()
            if page_method == "POST":
                next_body = next_link.get("body", page_body)
                if not isinstance(next_body, dict):
                    raise MalformedCatalogueResponseError(
                        "STAC POST pagination link body must be an object."
                    )
                page_body = next_body
            else:
                page_body = None
            page_url = next_url

    def _request_page(
        self, url: str, method: str, body: dict[str, Any] | None
    ) -> dict[str, Any]:
        """Issue one STAC request and parse its JSON response."""
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(
            url,
            data=data,
            headers={
                "Accept": "application/geo+json, application/json",
                "Content-Type": "application/json",
            },
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw_response = response.read()
        except HTTPError as exc:
            reason = str(exc.reason or "request failed")
            raise CatalogueHTTPError(exc.code, reason) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise CatalogueRequestError(f"Unable to contact STAC API: {exc}") from exc

        try:
            parsed = json.loads(raw_response)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MalformedCatalogueResponseError(
                "STAC API response was not valid JSON."
            ) from exc
        if not isinstance(parsed, dict):
            raise MalformedCatalogueResponseError(
                "STAC API response must be a JSON object."
            )
        return parsed

    @staticmethod
    def _next_link(page: dict[str, Any]) -> dict[str, Any] | None:
        """Return the response's STAC next link, if present."""
        links = page.get("links", [])
        if not isinstance(links, list):
            raise MalformedCatalogueResponseError(
                "STAC response links must be an array."
            )
        for link in links:
            if not isinstance(link, dict):
                raise MalformedCatalogueResponseError(
                    "STAC response links must contain objects."
                )
            if link.get("rel") == "next":
                return link
        return None

    def _validate_page_url(self, url: str) -> None:
        """Restrict pagination to the configured catalogue origin."""
        endpoint = urlsplit(self.endpoint)
        page = urlsplit(url)
        if (
            page.scheme != endpoint.scheme
            or page.netloc != endpoint.netloc
            or page.username is not None
            or page.password is not None
        ):
            raise MalformedCatalogueResponseError(
                "STAC pagination link points outside the configured catalogue."
            )
