"""Build JSON availability reports from catalogue search results."""

import json
from typing import Any

from terrasig.satellite_feasibility.models import SearchResult


def build_availability_report(result: SearchResult) -> dict[str, Any]:
    """Build the requested availability summary without copying image assets."""
    counts = {collection.value: 0 for collection in result.request.collections}
    dates = {collection.value: [] for collection in result.request.collections}
    for observation in result.observations:
        if observation.collection in counts:
            counts[observation.collection] += 1
            if observation.acquisition_datetime is not None:
                dates[observation.collection].append(observation.acquisition_datetime)

    for collection_dates in dates.values():
        collection_dates.sort()

    return {
        "facility_identifier": result.request.facility_identifier,
        "search_area": {
            "bbox_wgs84": list(result.request.bbox_wgs84),
            "crs": "OGC:CRS84",
        },
        "date_range": {
            "start": result.request.start_datetime,
            "end": result.request.end_datetime,
        },
        "collections_searched": [
            collection.value for collection in result.request.collections
        ],
        "observation_counts": counts,
        "observation_dates": dates,
        "search_timestamp": result.query_timestamp,
        "query_status": result.query_status,
        "errors": [
            {"collection": issue.collection, "message": issue.message}
            for issue in result.issues
        ],
        "source_endpoint": result.source_endpoint,
    }


def availability_report_json(result: SearchResult, *, indent: int = 2) -> str:
    """Serialize a search result as a stable, human-readable JSON report."""
    return json.dumps(build_availability_report(result), indent=indent)
