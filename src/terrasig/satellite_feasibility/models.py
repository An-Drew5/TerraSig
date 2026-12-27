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
    """Normalized metadata for one STAC item; image assets are not downloaded."""

    item_id: str
    collection: str
    acquisition_datetime: str | None
    geometry: dict[str, Any] | None
    bbox: list[float] | None
    cloud_cover: float | None
    platform: str | None
    processing_metadata: dict[str, Any]
    source_catalogue: str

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
        }


@dataclass(frozen=True)
class SearchIssue:
    """A collection-specific error encountered during a search."""

    collection: str
    message: str


@dataclass(frozen=True)
class SearchResult:
    """Search results and any per-collection catalogue failures."""

    request: SearchRequest
    observations: tuple[ObservationRecord, ...]
    successful_collections: tuple[SatelliteCollection, ...]
    issues: tuple[SearchIssue, ...]
    query_timestamp: str
    source_endpoint: str

    @property
    def query_status(self) -> str:
        """Summarize whether all, some, or none of the collections succeeded."""
        if not self.issues:
            return "complete"
        if self.successful_collections:
            return "partial"
        return "failed"
