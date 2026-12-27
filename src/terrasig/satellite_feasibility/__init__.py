"""Search Copernicus STAC for Sentinel-1 GRD and Sentinel-2 L2A items."""

from terrasig.satellite_feasibility.client import (
    SatelliteFeasibilityClient,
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
from terrasig.satellite_feasibility.reporting import (
    availability_report_json,
    build_availability_report,
    build_observation_catalogue,
    observation_catalogue_json,
)
from terrasig.satellite_feasibility.validation import InputValidationError

__all__ = [
    "DEFAULT_STAC_ENDPOINT",
    "CatalogueError",
    "CatalogueHTTPError",
    "CatalogueRedirectError",
    "CatalogueRequestError",
    "InputValidationError",
    "MalformedCatalogueResponseError",
    "ObservationRecord",
    "DuplicateObservation",
    "RejectedItem",
    "SatelliteCollection",
    "SatelliteFeasibilityClient",
    "SearchIssue",
    "SearchRequest",
    "SearchResult",
    "availability_report_json",
    "build_availability_report",
    "build_observation_catalogue",
    "observation_catalogue_json",
]
