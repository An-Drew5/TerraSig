"""Validate and normalize STAC Feature items into observation records.

Geometry checks validate GeoJSON structure, coordinate values/ranges, and basic
ring closure/length. They do not establish full geometric or topological validity.
"""

import math
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from terrasig.satellite_feasibility.constants import DEFAULT_STAC_ENDPOINT
from terrasig.satellite_feasibility.errors import MalformedCatalogueResponseError
from terrasig.satellite_feasibility.models import (
    ObservationRecord,
    SatelliteCollection,
)

_RFC3339_DATETIME = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}"
    r"(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})$"
)


def _normalize_timestamp(value: Any, item_id: str, field: str) -> str | None:
    """Validate an RFC-3339 date-time and normalize it to UTC."""
    if value is None:
        return None
    if not isinstance(value, str) or not _RFC3339_DATETIME.fullmatch(value):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has invalid {field}; expected an "
            "RFC-3339 date-time with a timezone."
        )
    try:
        parsed = datetime.fromisoformat(
            value[:-1] + "+00:00" if value[-1] in "Zz" else value
        )
    except ValueError as exc:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has invalid {field} date-time."
        ) from exc
    return parsed.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _position(value: Any, item_id: str) -> None:
    """Validate one GeoJSON WGS84 position."""
    if not isinstance(value, list) or len(value) < 2:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has an invalid GeoJSON position."
        )
    coordinates: list[float] = []
    for coordinate in value:
        if (
            isinstance(coordinate, bool)
            or not isinstance(coordinate, int | float)
            or not math.isfinite(float(coordinate))
        ):
            raise MalformedCatalogueResponseError(
                f"STAC item {item_id!r} has non-numeric GeoJSON coordinates."
            )
        coordinates.append(float(coordinate))
    if not -180 <= coordinates[0] <= 180 or not -90 <= coordinates[1] <= 90:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has GeoJSON coordinates outside WGS84 bounds."
        )


def _line(value: Any, item_id: str, *, minimum: int) -> None:
    if not isinstance(value, list) or len(value) < minimum:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has an invalid GeoJSON coordinate sequence."
        )
    for position in value:
        _position(position, item_id)


def _validate_geometry(geometry: Any, item_id: str) -> dict[str, Any] | None:
    """Validate GeoJSON geometry structure and WGS84 positions."""
    if geometry is None:
        return None
    if not isinstance(geometry, Mapping):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has malformed geometry."
        )

    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if geometry_type == "GeometryCollection":
        geometries = geometry.get("geometries")
        if not isinstance(geometries, list):
            raise MalformedCatalogueResponseError(
                f"STAC item {item_id!r} has malformed GeometryCollection."
            )
        for child in geometries:
            if child is None:
                raise MalformedCatalogueResponseError(
                    f"STAC item {item_id!r} has a null GeometryCollection member."
                )
            _validate_geometry(child, item_id)
    elif geometry_type == "Point":
        _position(coordinates, item_id)
    elif geometry_type == "MultiPoint":
        _line(coordinates, item_id, minimum=1)
    elif geometry_type == "LineString":
        _line(coordinates, item_id, minimum=2)
    elif geometry_type == "MultiLineString":
        if not isinstance(coordinates, list) or not coordinates:
            raise MalformedCatalogueResponseError(
                f"STAC item {item_id!r} has malformed MultiLineString coordinates."
            )
        for line in coordinates:
            _line(line, item_id, minimum=2)
    elif geometry_type == "Polygon":
        _validate_polygon(coordinates, item_id)
    elif geometry_type == "MultiPolygon":
        if not isinstance(coordinates, list) or not coordinates:
            raise MalformedCatalogueResponseError(
                f"STAC item {item_id!r} has malformed MultiPolygon coordinates."
            )
        for polygon in coordinates:
            _validate_polygon(polygon, item_id)
    else:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has unsupported GeoJSON geometry type."
        )
    return dict(geometry)


def _validate_polygon(coordinates: Any, item_id: str) -> None:
    if not isinstance(coordinates, list) or not coordinates:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has malformed Polygon coordinates."
        )
    for ring in coordinates:
        _line(ring, item_id, minimum=4)
        if ring[0] != ring[-1]:
            raise MalformedCatalogueResponseError(
                f"STAC item {item_id!r} has an unclosed GeoJSON polygon ring."
            )


def _normalize_bbox(value: Any, item_id: str) -> list[float] | None:
    """Validate a STAC four- or six-dimensional WGS84 bbox."""
    if value is None:
        return None
    if not isinstance(value, list) or len(value) not in (4, 6):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has malformed bbox."
        )
    if any(
        isinstance(coordinate, bool)
        or not isinstance(coordinate, int | float)
        or not math.isfinite(float(coordinate))
        for coordinate in value
    ):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has non-numeric bbox coordinates."
        )
    numbers = [float(coordinate) for coordinate in value]
    east_index = 2 if len(value) == 4 else 3
    north_index = 3 if len(value) == 4 else 4
    if not -180 <= numbers[0] <= 180 or not -180 <= numbers[east_index] <= 180:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has bbox longitude outside WGS84 bounds."
        )
    if not -90 <= numbers[1] <= 90 or not -90 <= numbers[north_index] <= 90:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has bbox latitude outside WGS84 bounds."
        )
    west, south = numbers[0], numbers[1]
    east, north = (
        (numbers[2], numbers[3]) if len(value) == 4 else (numbers[3], numbers[4])
    )
    if west > east or south > north:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has reversed bbox bounds."
        )
    if len(value) == 6 and numbers[2] > numbers[5]:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has reversed vertical bbox bounds."
        )
    return numbers


def normalize_feature(
    feature: Any,
    requested_collection: SatelliteCollection,
    source_catalogue: str = DEFAULT_STAC_ENDPOINT,
) -> ObservationRecord:
    """Convert one STAC Feature into a validated normalized observation."""
    if not isinstance(feature, Mapping):
        raise MalformedCatalogueResponseError("STAC item must be a JSON object.")

    item_id = feature.get("id")
    if not isinstance(item_id, str) or not item_id.strip():
        raise MalformedCatalogueResponseError("STAC item is missing a valid id.")

    properties = feature.get("properties")
    if not isinstance(properties, Mapping):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} must contain a properties object."
        )

    geometry = _validate_geometry(feature.get("geometry"), item_id)
    bbox = _normalize_bbox(feature.get("bbox"), item_id)

    temporal_fields = ("datetime", "start_datetime", "end_datetime")
    temporal_metadata = {
        key: properties[key] for key in temporal_fields if key in properties
    }
    instant = _normalize_timestamp(properties.get("datetime"), item_id, "datetime")
    interval_start = _normalize_timestamp(
        properties.get("start_datetime"), item_id, "start_datetime"
    )
    interval_end = _normalize_timestamp(
        properties.get("end_datetime"), item_id, "end_datetime"
    )
    if interval_start and interval_end:
        start_value = datetime.fromisoformat(interval_start.replace("Z", "+00:00"))
        end_value = datetime.fromisoformat(interval_end.replace("Z", "+00:00"))
        if start_value > end_value:
            raise MalformedCatalogueResponseError(
                f"STAC item {item_id!r} has start_datetime after end_datetime."
            )
    temporal_status = (
        "instant"
        if instant is not None
        else "interval"
        if interval_start is not None or interval_end is not None
        else "missing"
    )

    platform = properties.get("platform")
    if platform is not None and (not isinstance(platform, str) or not platform.strip()):
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has invalid platform metadata."
        )

    cloud_cover: float | None = None
    if requested_collection is SatelliteCollection.SENTINEL_2_L2A:
        raw_cloud_cover = properties.get(
            "eo:cloud_cover", properties.get("cloud_cover")
        )
        if raw_cloud_cover is not None:
            if (
                isinstance(raw_cloud_cover, bool)
                or not isinstance(raw_cloud_cover, int | float)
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

    item_collection = feature.get("collection", requested_collection.value)
    if item_collection is None:
        item_collection = requested_collection.value
    elif not isinstance(item_collection, str) or not item_collection.strip():
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} has an invalid collection identifier."
        )
    elif item_collection != requested_collection.value:
        raise MalformedCatalogueResponseError(
            f"STAC item {item_id!r} collection does not match the requested collection."
        )

    return ObservationRecord(
        item_id=item_id,
        collection=item_collection,
        acquisition_datetime=instant,
        geometry=geometry,
        bbox=bbox,
        cloud_cover=cloud_cover,
        platform=platform,
        processing_metadata=processing_metadata,
        source_catalogue=source_catalogue,
        interval_start=interval_start,
        interval_end=interval_end,
        temporal_status=temporal_status,
        temporal_metadata=temporal_metadata or None,
    )
