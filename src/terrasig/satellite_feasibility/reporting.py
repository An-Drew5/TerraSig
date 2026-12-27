"""Build separate JSON availability summaries and observation catalogues."""

import json
from typing import Any

from terrasig import __version__ as TERRASIG_VERSION
from terrasig.satellite_feasibility.models import SearchResult


def build_availability_report(result: SearchResult) -> dict[str, Any]:
    """Build a compact search summary, including rejections and failures."""
    collection_names = [collection.value for collection in result.request.collections]
    counts = dict.fromkeys(collection_names, 0)
    dates: dict[str, list[str]] = dict.fromkeys(collection_names, [])
    received = dict.fromkeys(collection_names, 0)
    rejected = dict.fromkeys(collection_names, 0)
    duplicates = dict.fromkeys(collection_names, 0)
    pages = dict.fromkeys(collection_names, 0)
    for collection in collection_names:
        dates[collection] = []
    if result.items_received is not None:
        received.update(result.items_received)
    if result.pages_retrieved is not None:
        pages.update(result.pages_retrieved)
    for observation in result.observations:
        if observation.collection in counts:
            counts[observation.collection] += 1
            if observation.acquisition_datetime is not None:
                dates[observation.collection].append(observation.acquisition_datetime)
    for item in result.rejected_items:
        if item.collection in rejected:
            rejected[item.collection] += 1
    for duplicate in result.duplicate_observations:
        if duplicate.collection in duplicates:
            duplicates[duplicate.collection] += 1
    for collection_dates in dates.values():
        collection_dates.sort()

    failed_collections = [
        issue.collection for issue in result.issues if issue.failed_entirely
    ]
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
        "collections_searched": collection_names,
        "observation_counts": counts,
        "normalized_counts": counts.copy(),
        "observation_dates": dates,
        "items_received": received,
        "pages_retrieved": pages,
        "successful_collections": [
            collection.value for collection in result.successful_collections
        ],
        "rejected_counts": rejected,
        "duplicate_counts": duplicates,
        "duplicate_observations": [
            {
                "item_id": item.item_id,
                "collection": item.collection,
                "first_page": item.first_page,
                "duplicate_page": item.duplicate_page,
            }
            for item in result.duplicate_observations
        ],
        "package_version": TERRASIG_VERSION,
        "page_size": result.page_size,
        "max_pages": result.max_pages,
        "rejected_items": [
            {
                "item_id": item.item_id,
                "collection": item.collection,
                "reason": item.reason,
            }
            for item in result.rejected_items
        ],
        "failed_collections": failed_collections,
        "incomplete_collections": [
            collection.value for collection in result.incomplete_collections
        ],
        "search_timestamp": result.query_timestamp,
        "query_status": result.query_status,
        "errors": [
            {
                "collection": issue.collection,
                "message": issue.message,
                "failed_entirely": issue.failed_entirely,
            }
            for issue in result.issues
        ],
        "source_endpoint": result.source_endpoint,
    }


def availability_report_json(result: SearchResult, *, indent: int = 2) -> str:
    """Serialize a deterministic, human-readable availability summary."""
    return json.dumps(
        build_availability_report(result),
        indent=indent,
        sort_keys=True,
        allow_nan=False,
    )


def build_observation_catalogue(result: SearchResult) -> dict[str, Any]:
    """Build a provenance-rich catalogue distinct from the availability summary."""
    summary = build_availability_report(result)
    observations = []
    for observation in sorted(
        result.observations, key=lambda item: (item.collection, item.item_id)
    ):
        observations.append(
            {
                "observation_id": observation.item_id,
                "collection": observation.collection,
                "acquisition_instant": observation.acquisition_datetime,
                "interval_start": observation.interval_start,
                "interval_end": observation.interval_end,
                "temporal_status": observation.temporal_status,
                "temporal_metadata": observation.temporal_metadata,
                "geometry": observation.geometry,
                "bounding_box": observation.bbox,
                "platform": observation.platform,
                "cloud_cover": observation.cloud_cover,
                "processing_metadata": observation.processing_metadata,
                "source_catalogue": observation.source_catalogue,
            }
        )
    return {
        "catalogue_type": "terrasig_observation_catalogue",
        "facility_identifier": result.request.facility_identifier,
        "source_catalogue": result.source_endpoint,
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
        "query_timestamp": result.query_timestamp,
        "package_version": TERRASIG_VERSION,
        "page_size": result.page_size,
        "max_pages": result.max_pages,
        "query_status": result.query_status,
        "pages_retrieved": summary["pages_retrieved"],
        "items_received": summary["items_received"],
        "normalized_counts": summary["normalized_counts"],
        "rejected_counts": summary["rejected_counts"],
        "duplicate_counts": summary["duplicate_counts"],
        "normalized_observation_count": len(result.observations),
        "rejected_item_count": len(result.rejected_items),
        "duplicate_count": len(result.duplicate_observations),
        "failed_collections": summary["failed_collections"],
        "successful_collections": summary["successful_collections"],
        "incomplete_collections": summary["incomplete_collections"],
        "errors": summary["errors"],
        "observations": observations,
    }


def observation_catalogue_json(result: SearchResult, *, indent: int = 2) -> str:
    """Serialize normalized observations separately from the compact summary."""
    return json.dumps(
        build_observation_catalogue(result),
        indent=indent,
        sort_keys=True,
        allow_nan=False,
    )
