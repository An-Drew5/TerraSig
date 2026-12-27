"""Normalize STAC Feature items into stable observation records."""

import math
from collections.abc import Mapping
from typing import Any

from terrasig.satellite_feasibility.constants import DEFAULT_STAC_ENDPOINT
from terrasig.satellite_feasibility.errors import MalformedCatalogueResponseError
from terrasig.satellite_feasibility.models import (
    ObservationRecord,
    SatelliteCollection,
)


def normalize_feature(
    feature: Any,
    requested_collection: SatelliteCollection,
    source_catalogue: str = DEFAULT_STAC_ENDPOINT,
) -> ObservationRecord:
    """Convert one STAC Feature into a normalized observation record."""
    if not isinstance(feature, Mapping):
        raise MalformedCatalogueResponseError("STAC item must be a JSON object.")

    item_id = feature.get("id")
    if not isinstance(item_id, str) or not item_id:
        raise MalformedCatalogueResponseError("STAC item is missing a valid id.")

    properties = feature.get("properties")
    if not isinstance(properties, Mapping):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} must contain a properties object."
        )

    geometry = feature.get("geometry")
    if geometry is not None and not isinstance(geometry, Mapping):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has malformed geometry."
        )

    raw_bbox = feature.get("bbox")
    bbox: list[float] | None = None
    if raw_bbox is not None:
        if (
            not isinstance(raw_bbox, list)
            or len(raw_bbox) not in (4, 6)
            or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                for value in raw_bbox
            )
        ):
            raise MalformedCatalogueResponseError(
                f"STAC item {item_id!r} has malformed bbox."
            )
        bbox = [float(value) for value in raw_bbox]

    acquisition_datetime = properties.get("datetime")
    if acquisition_datetime is not None and not isinstance(acquisition_datetime, str):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has a non-string datetime."
        )

    platform = properties.get("platform")
    if platform is not None and not isinstance(platform, str):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has a non-string platform."
        )

    cloud_cover: float | None = None
    if requested_collection is SatelliteCollection.SENTINEL_2_L2A:
        raw_cloud_cover = properties.get(
            "eo:cloud_cover", properties.get("cloud_cover")
        )
        if raw_cloud_cover is not None:
            if (
                isinstance(raw_cloud_cover, bool)
                or not isinstance(raw_cloud_cover, (int, float))
                or not math.isfinite(float(raw_cloud_cover))
                or not 0 <= raw_cloud_cover <= 100
            ):
                raise MalformedCatalogueResponseError(
                    f"STAC item {item_id!r} has invalid cloud cover."
                )
            cloud_cover = float(raw_cloud_cover)

    processing_metadata = {
        key: value
        for key, value in properties.items()
        if isinstance(key, str)
        and (
            "processing" in key.lower()
            or key.lower().startswith("product")
            or key.lower().endswith(":product_type")
        )
    }

    item_collection = feature.get("collection")
    if not isinstance(item_collection, str) or not item_collection:
        item_collection = requested_collection.value

    return ObservationRecord(
        item_id=item_id,
        collection=item_collection,
        acquisition_datetime=acquisition_datetime,
        geometry=dict(geometry) if geometry is not None else None,
        bbox=bbox,
        cloud_cover=cloud_cover,
        platform=platform,
        processing_metadata=processing_metadata,
        source_catalogue=source_catalogue,
    )
