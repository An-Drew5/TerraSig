"""Search Copernicus STAC for Sentinel-1 GRD and Sentinel-2 L2A items."""

from terrasig.satellite_feasibility.client import (
    SatelliteFeasibilityClient,
)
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
from terrasig.satellite_feasibility.reporting import (
    availability_report_json,
    build_availability_report,
)
from terrasig.satellite_feasibility.validation import InputValidationError

__all__ = [
    "DEFAULT_STAC_ENDPOINT",
    "CatalogueError",
    "CatalogueHTTPError",
    "CatalogueRequestError",
    "InputValidationError",
    "MalformedCatalogueResponseError",
    "ObservationRecord",
    "SatelliteCollection",
    "SatelliteFeasibilityClient",
    "SearchIssue",
    "SearchRequest",
    "SearchResult",
    "availability_report_json",
    "build_availability_report",
]
