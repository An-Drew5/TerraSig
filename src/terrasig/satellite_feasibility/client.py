"""HTTP client for Copernicus Data Space STAC item searches."""

import json
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from terrasig.satellite_feasibility.constants import DEFAULT_STAC_ENDPOINT
from terrasig.satellite_feasibility.errors import (
    CatalogueError,
    CatalogueHTTPError,
    CatalogueRedirectError,
    CatalogueRequestError,
    MalformedCatalogueResponseError,
)
from terrasig.satellite_feasibility.models import (
    DuplicateObservation,
    ObservationRecord,
    RejectedItem,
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

DEFAULT_MAX_PAGES = 100


def _origin(url: str) -> tuple[str, str, int]:
    """Return a normalized HTTP origin, including the scheme's default port."""
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL must have an HTTP or HTTPS origin.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL contains an invalid port.") from exc
    return (
        parsed.scheme.lower(),
        parsed.hostname.lower(),
        port if port is not None else (443 if parsed.scheme.lower() == "https" else 80),
    )


class _SameOriginRedirectHandler(HTTPRedirectHandler):
    """Allow redirects only within the configured STAC endpoint origin."""

    def __init__(self, endpoint: str) -> None:
        super().__init__()
        self.endpoint_origin = _origin(endpoint)

    def redirect_request(
        self,
        req: Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> Request | None:
        try:
            target = urlsplit(newurl)
            if target.username is not None or target.password is not None:
                raise CatalogueRedirectError(
                    "STAC API redirect target must not contain URL credentials."
                )
            target_origin = _origin(newurl)
        except CatalogueRedirectError:
            raise
        except ValueError as exc:
            raise CatalogueRedirectError(
                "STAC API redirect target is not a valid HTTP origin."
            ) from exc
        if target_origin != self.endpoint_origin:
            raise CatalogueRedirectError(
                "STAC API attempted to redirect outside the configured catalogue."
            )
        if code in (307, 308):
            return Request(
                newurl,
                data=req.data,
                headers=dict(req.header_items()),
                origin_req_host=req.origin_req_host,
                unverifiable=True,
                method=req.get_method(),
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@dataclass
class _CollectionOutcome:
    """Internal complete or partial outcome for one requested collection."""

    observations: list[ObservationRecord] = field(default_factory=list)
    rejected_items: list[RejectedItem] = field(default_factory=list)
    duplicate_observations: list[DuplicateObservation] = field(default_factory=list)
    items_received: int = 0
    pages_retrieved: int = 0
    issue: SearchIssue | None = None
    complete: bool = True


class SatelliteFeasibilityClient:
    """Search public Sentinel STAC collections without downloading imagery."""

    def __init__(
        self,
        *,
        timeout: float = 30.0,
        endpoint: str = DEFAULT_STAC_ENDPOINT,
        page_size: int = 100,
        max_pages: int = DEFAULT_MAX_PAGES,
    ) -> None:
        """Create a client with configurable request timeout and page size."""
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, int | float)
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
        try:
            _origin(endpoint)
        except ValueError as exc:
            raise ValueError("STAC endpoint must have a valid HTTP origin.") from exc
        if (
            isinstance(page_size, bool)
            or not isinstance(page_size, int)
            or page_size < 1
        ):
            raise ValueError("Page size must be a positive integer.")
        if (
            isinstance(max_pages, bool)
            or not isinstance(max_pages, int)
            or max_pages < 1
        ):
            raise ValueError("Maximum page count must be a positive integer.")

        self.timeout = float(timeout)
        self.endpoint = endpoint.rstrip("/") + "/"
        self.page_size = page_size
        self.max_pages = max_pages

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
        rejected_items: list[RejectedItem] = []
        duplicate_observations: list[DuplicateObservation] = []
        items_received: dict[str, int] = {}
        pages_retrieved: dict[str, int] = {}
        incomplete: list[SatelliteCollection] = []

        for selected_collection in request.collections:
            outcome = self._search_collection(request, selected_collection)
            observations.extend(outcome.observations)
            rejected_items.extend(outcome.rejected_items)
            duplicate_observations.extend(outcome.duplicate_observations)
            items_received[selected_collection.value] = outcome.items_received
            pages_retrieved[selected_collection.value] = outcome.pages_retrieved
            if outcome.issue is not None:
                issues.append(outcome.issue)
            if outcome.complete:
                successful.append(selected_collection)
            elif not outcome.issue or not outcome.issue.failed_entirely:
                incomplete.append(selected_collection)

        return SearchResult(
            request=request,
            observations=tuple(observations),
            successful_collections=tuple(successful),
            issues=tuple(issues),
            query_timestamp=timestamp,
            source_endpoint=self.endpoint,
            rejected_items=tuple(rejected_items),
            items_received=items_received,
            incomplete_collections=tuple(incomplete),
            pages_retrieved=pages_retrieved,
            duplicate_observations=tuple(duplicate_observations),
            page_size=self.page_size,
            max_pages=self.max_pages,
        )

    def _search_collection(
        self, search_request: SearchRequest, collection: SatelliteCollection
    ) -> _CollectionOutcome:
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
        outcome = _CollectionOutcome()
        page_count = 0
        seen_observations: dict[tuple[str, str], int] = {}

        while True:
            page_key = (
                page_url,
                page_method,
                json.dumps(page_body, sort_keys=True) if page_body is not None else "",
            )
            if page_key in visited:
                outcome.issue = SearchIssue(
                    collection.value,
                    "STAC pagination returned a repeated page request.",
                    failed_entirely=outcome.pages_retrieved == 0,
                )
                outcome.complete = False
                return outcome
            visited.add(page_key)
            try:
                page = self._request_page(page_url, page_method, page_body)
                if page.get("type") != "FeatureCollection":
                    raise MalformedCatalogueResponseError(
                        "STAC search response type must be FeatureCollection."
                    )
                features = page.get("features")
                if not isinstance(features, list):
                    raise MalformedCatalogueResponseError(
                        "STAC search response must contain a features array."
                    )
                page_count += 1
                outcome.pages_retrieved = page_count
                for feature in features:
                    outcome.items_received += 1
                    candidate_id = (
                        feature.get("id") if isinstance(feature, dict) else None
                    )
                    candidate_collection = (
                        feature.get("collection") if isinstance(feature, dict) else None
                    )
                    collection_identity_valid = candidate_collection is None or (
                        isinstance(candidate_collection, str)
                        and candidate_collection == collection.value
                    )
                    if candidate_collection is None:
                        candidate_collection = collection.value
                    candidate_key = (
                        candidate_collection,
                        candidate_id,
                    )
                    if (
                        isinstance(candidate_id, str)
                        and candidate_id.strip()
                        and collection_identity_valid
                        and candidate_key in seen_observations
                    ):
                        outcome.duplicate_observations.append(
                            DuplicateObservation(
                                item_id=candidate_id,
                                collection=collection.value,
                                first_page=seen_observations[candidate_key],
                                duplicate_page=page_count,
                            )
                        )
                        continue
                    try:
                        observation = normalize_feature(
                            feature, collection, self.endpoint
                        )
                    except MalformedCatalogueResponseError as exc:
                        raw_item_id = (
                            feature.get("id") if isinstance(feature, dict) else None
                        )
                        rejected_item_id = (
                            raw_item_id
                            if isinstance(raw_item_id, str) and raw_item_id.strip()
                            else None
                        )
                        outcome.rejected_items.append(
                            RejectedItem(
                                item_id=rejected_item_id,
                                collection=collection.value,
                                reason=str(exc),
                            )
                        )
                    else:
                        key = (observation.collection, observation.item_id)
                        first_page = seen_observations.get(key)
                        if first_page is None:
                            seen_observations[key] = page_count
                            outcome.observations.append(observation)
                        else:
                            outcome.duplicate_observations.append(
                                DuplicateObservation(
                                    item_id=observation.item_id,
                                    collection=observation.collection,
                                    first_page=first_page,
                                    duplicate_page=page_count,
                                )
                            )
                next_link = self._next_link(page)
            except CatalogueError as exc:
                outcome.issue = SearchIssue(
                    collection=collection.value,
                    message=str(exc),
                    failed_entirely=outcome.pages_retrieved == 0,
                )
                outcome.complete = False
                return outcome
            if next_link is None:
                return outcome

            if page_count >= self.max_pages:
                outcome.issue = SearchIssue(
                    collection=collection.value,
                    message=(
                        f"Pagination stopped at the configured maximum of "
                        f"{self.max_pages} pages; additional results may exist."
                    ),
                    failed_entirely=False,
                )
                outcome.complete = False
                return outcome

            href = next_link.get("href")
            if not isinstance(href, str) or not href:
                outcome.issue = SearchIssue(
                    collection.value,
                    "STAC pagination link is missing a valid href.",
                    failed_entirely=outcome.pages_retrieved == 0,
                )
                outcome.complete = False
                return outcome
            try:
                next_url = urljoin(page_url, href)
                self._validate_page_url(next_url)
                method = next_link.get("method", "GET")
                if not isinstance(method, str) or method.upper() not in (
                    "GET",
                    "POST",
                ):
                    raise MalformedCatalogueResponseError(
                        f"Unsupported STAC pagination method: {method!r}."
                    )
            except (MalformedCatalogueResponseError, ValueError) as exc:
                outcome.issue = SearchIssue(
                    collection.value,
                    str(exc),
                    failed_entirely=outcome.pages_retrieved == 0,
                )
                outcome.complete = False
                return outcome
            page_method = method.upper()
            if page_method == "POST":
                next_body = next_link.get("body", page_body)
                if not isinstance(next_body, dict):
                    outcome.issue = SearchIssue(
                        collection.value,
                        "STAC POST pagination link body must be an object.",
                        failed_entirely=outcome.pages_retrieved == 0,
                    )
                    outcome.complete = False
                    return outcome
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
            with self._open_request(request) as response:
                raw_response = response.read()
        except HTTPError as exc:
            reason = str(exc.reason or "request failed")
            raise CatalogueHTTPError(exc.code, reason) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise CatalogueRequestError(f"Unable to contact STAC API: {exc}") from exc
        except CatalogueError:
            raise

        try:
            parsed = json.loads(raw_response, parse_constant=self._reject_json_constant)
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
    def _reject_json_constant(value: str) -> None:
        """Reject JavaScript non-finite constants, which are not valid JSON."""
        raise MalformedCatalogueResponseError(
            f"STAC API response contains invalid JSON constant {value!r}."
        )

    def _open_request(self, request: Request) -> Any:
        """Open a request with cross-origin redirects disabled."""
        opener = build_opener(_SameOriginRedirectHandler(self.endpoint))
        return opener.open(request, timeout=self.timeout)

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
        try:
            page = urlsplit(url)
            if page.username is not None or page.password is not None:
                raise MalformedCatalogueResponseError(
                    "STAC pagination link points outside the configured catalogue."
                )
            if _origin(url) != _origin(self.endpoint):
                raise MalformedCatalogueResponseError(
                    "STAC pagination link points outside the configured catalogue."
                )
        except MalformedCatalogueResponseError:
            raise
        except ValueError as exc:
            raise MalformedCatalogueResponseError(
                "STAC pagination link has an invalid catalogue origin."
            ) from exc
