"""Typed models shared by satellite feasibility searches."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class SatelliteCollection(StrEnum):
    """Supported Copernicus Data Space STAC collections."""

    SENTINEL_1_GRD = "sentinel-1-grd"
    SENTINEL_2_L2A = "sentinel-2-l2a"


@dataclass(frozen=True)
class SearchRequest:
    """Validated request parameters used for a catalogue search."""

    facility_identifier: str
    bbox_wgs84: tuple[float, float, float, float]
    start_datetime: str
    end_datetime: str
    collections: tuple[SatelliteCollection, ...]


@dataclass(frozen=True)
class ObservationRecord:
    """Normalized STAC metadata for one item; imagery is never downloaded.

    ``acquisition_datetime`` remains the public instant field. Interval-based
    records use ``interval_start`` and/or ``interval_end`` and leave the instant
    field unset.
    """

    item_id: str
    collection: str
    acquisition_datetime: str | None
    geometry: dict[str, Any] | None
    bbox: list[float] | None
    cloud_cover: float | None
    platform: str | None
    processing_metadata: dict[str, Any]
    source_catalogue: str
    interval_start: str | None = None
    interval_end: str | None = None
    temporal_status: str = "missing"
    temporal_metadata: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible representation of this observation."""
        return {
            "item_id": self.item_id,
            "collection": self.collection,
            "acquisition_datetime": self.acquisition_datetime,
            "geometry": self.geometry,
            "bbox": self.bbox,
            "cloud_cover": self.cloud_cover,
            "platform": self.platform,
            "processing_metadata": self.processing_metadata,
            "source_catalogue": self.source_catalogue,
            "interval_start": self.interval_start,
            "interval_end": self.interval_end,
            "temporal_status": self.temporal_status,
            "temporal_metadata": self.temporal_metadata,
        }


@dataclass(frozen=True)
class RejectedItem:
    """An item present in a response but rejected during normalization."""

    item_id: str | None
    collection: str
    reason: str


@dataclass(frozen=True)
class DuplicateObservation:
    """A repeated valid item identity encountered during pagination."""

    item_id: str
    collection: str
    first_page: int
    duplicate_page: int


@dataclass(frozen=True)
class SearchIssue:
    """A collection-specific error.

    ``failed_entirely`` is true only when no valid response page was retrieved.
    """

    collection: str
    message: str
    failed_entirely: bool = True


@dataclass(frozen=True)
class SearchResult:
    """Search results with explicit complete, incomplete, and failed states.

    ``successful_collections`` completed every requested page.
    ``incomplete_collections`` retrieved at least one valid page but could not
    complete pagination. A failed collection did not return a valid page.
    """

    request: SearchRequest
    observations: tuple[ObservationRecord, ...]
    successful_collections: tuple[SatelliteCollection, ...]
    issues: tuple[SearchIssue, ...]
    query_timestamp: str
    source_endpoint: str
    rejected_items: tuple[RejectedItem, ...] = ()
    items_received: dict[str, int] | None = None
    incomplete_collections: tuple[SatelliteCollection, ...] = ()
    pages_retrieved: dict[str, int] | None = None
    duplicate_observations: tuple[DuplicateObservation, ...] = ()
    page_size: int | None = None
    max_pages: int | None = None

    @property
    def normalized_counts(self) -> dict[str, int]:
        """Return unique normalized observation counts by requested collection."""
        counts = {collection.value: 0 for collection in self.request.collections}
        for observation in self.observations:
            if observation.collection in counts:
                counts[observation.collection] += 1
        return counts

    @property
    def rejected_counts(self) -> dict[str, int]:
        """Return rejected-item counts by requested collection."""
        counts = {collection.value: 0 for collection in self.request.collections}
        for item in self.rejected_items:
            if item.collection in counts:
                counts[item.collection] += 1
        return counts

    @property
    def duplicate_counts(self) -> dict[str, int]:
        """Return duplicate occurrence counts by requested collection."""
        counts = {collection.value: 0 for collection in self.request.collections}
        for item in self.duplicate_observations:
            if item.collection in counts:
                counts[item.collection] += 1
        return counts

    @property
    def query_status(self) -> str:
        """Summarize whether all, some, or none of the collections succeeded."""
        if not self.issues:
            return "complete"
        if self.successful_collections or self.incomplete_collections:
            return "partial"
        if self.observations or self.rejected_items or self.duplicate_observations:
            return "partial"
        return "failed"
