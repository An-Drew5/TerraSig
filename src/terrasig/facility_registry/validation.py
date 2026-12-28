"""Validation helpers for facility and evidence records."""

import json
import math
import re
from datetime import date, datetime
from urllib.parse import urlsplit

from terrasig.facility_registry.models import (
    CapacityScope,
    ClaimType,
    Facility,
    FacilitySource,
    FacilityType,
    ProductEvidenceStatus,
    VerificationStatus,
)

_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")


class RegistryValidationError(ValueError):
    """Raised when a registry record has invalid or inconsistent fields."""


def _validate_id(value: object, field_name: str) -> None:
    if not isinstance(value, str) or not _ID_PATTERN.fullmatch(value):
        raise RegistryValidationError(
            f"{field_name} must be a non-empty ID using letters, digits, "
            "periods, underscores, colons, or hyphens."
        )


def _validate_optional_text(value: object, field_name: str) -> None:
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise RegistryValidationError(
            f"{field_name} must be a non-empty string or null."
        )


def _validate_enum(value: object, enum_type: type, field_name: str) -> None:
    if not isinstance(value, enum_type):
        allowed = ", ".join(member.value for member in enum_type)
        raise RegistryValidationError(f"{field_name} must be one of: {allowed}.")


def _validate_date(value: object, field_name: str) -> None:
    if value is None:
        return
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise RegistryValidationError(
                f"{field_name} datetime must include a timezone."
            )
        return
    if isinstance(value, date):
        return
    if isinstance(value, str):
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise RegistryValidationError(
                f"{field_name} must be an ISO-8601 date."
            ) from exc
        return
    raise RegistryValidationError(f"{field_name} must be an ISO-8601 date or null.")


def _validate_datetime(value: object, field_name: str) -> None:
    if value is None:
        return
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise RegistryValidationError(
                f"{field_name} must be an ISO-8601 datetime."
            ) from exc
    else:
        raise RegistryValidationError(
            f"{field_name} must be an ISO-8601 datetime or null."
        )
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise RegistryValidationError(f"{field_name} datetime must include a timezone.")


def _validate_source_url(value: object) -> None:
    if not isinstance(value, str):
        raise RegistryValidationError("source_url must be a valid HTTP(S) URL.")
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise RegistryValidationError(
            "source_url must be a valid HTTP(S) URL."
        ) from exc
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise RegistryValidationError("source_url must be a valid HTTP(S) URL.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise RegistryValidationError("source_url contains an invalid port.") from exc
    if port is not None and not 0 < port < 65536:
        raise RegistryValidationError("source_url contains an invalid port.")


def _validate_geojson_geometry(geometry: object) -> None:
    if not isinstance(geometry, dict):
        raise RegistryValidationError("geometry must be a GeoJSON object or null.")
    if geometry.get("type") not in {
        "Point",
        "MultiPoint",
        "LineString",
        "MultiLineString",
        "Polygon",
        "MultiPolygon",
        "GeometryCollection",
    }:
        raise RegistryValidationError("geometry must have a valid GeoJSON type.")
    if geometry["type"] == "GeometryCollection":
        if not isinstance(geometry.get("geometries"), list):
            raise RegistryValidationError(
                "GeometryCollection must include a geometries array."
            )
    elif "coordinates" not in geometry:
        raise RegistryValidationError("GeoJSON geometry must include coordinates.")


def validate_facility(facility: Facility) -> None:
    """Validate a facility without requiring optional facts to be populated."""
    if not isinstance(facility, Facility):
        raise RegistryValidationError("facility must be a Facility record.")
    _validate_id(facility.facility_id, "facility_id")
    _validate_optional_text(facility.facility_name, "facility_name")
    if facility.facility_name is None:
        raise RegistryValidationError("facility_name is required.")

    for field_name in (
        "port_region",
        "port_name",
        "country",
        "operator",
        "parent_company",
        "official_address",
        "geometry_source",
        "operating_status",
        "notes",
    ):
        _validate_optional_text(getattr(facility, field_name), field_name)

    if not isinstance(facility.alternative_names, tuple) or any(
        not isinstance(name, str) or not name.strip()
        for name in facility.alternative_names
    ):
        raise RegistryValidationError(
            "alternative_names must be a tuple of non-empty strings."
        )
    if not isinstance(facility.products_handled, tuple) or any(
        not isinstance(product, str) or not product.strip()
        for product in facility.products_handled
    ):
        raise RegistryValidationError(
            "products_handled must be a tuple of non-empty strings."
        )

    for field_name, coordinate in (
        ("latitude", facility.latitude),
        ("longitude", facility.longitude),
    ):
        if coordinate is not None and (
            isinstance(coordinate, bool)
            or not isinstance(coordinate, int | float)
            or not math.isfinite(float(coordinate))
        ):
            raise RegistryValidationError(f"{field_name} must be a finite number.")
    if (facility.latitude is None) != (facility.longitude is None):
        raise RegistryValidationError(
            "latitude and longitude must both be provided or both be null."
        )
    if facility.latitude is not None and not -90 <= facility.latitude <= 90:
        raise RegistryValidationError("latitude must be within [-90, 90].")
    if facility.longitude is not None and not -180 <= facility.longitude <= 180:
        raise RegistryValidationError("longitude must be within [-180, 180].")

    if facility.geometry is not None:
        _validate_geojson_geometry(facility.geometry)
        if facility.geometry_source is None:
            raise RegistryValidationError(
                "geometry_source is required when geometry is provided."
            )
    _validate_datetime(facility.geometry_verified_at, "geometry_verified_at")
    if facility.geometry_verified_at is not None and facility.geometry is None:
        raise RegistryValidationError("geometry_verified_at requires a geometry value.")

    if facility.facility_type is not None:
        _validate_enum(facility.facility_type, FacilityType, "facility_type")
    _validate_enum(
        facility.product_evidence_status,
        ProductEvidenceStatus,
        "product_evidence_status",
    )
    _validate_enum(
        facility.verification_status, VerificationStatus, "verification_status"
    )
    if facility.published_capacity is not None:
        if (
            isinstance(facility.published_capacity, bool)
            or not isinstance(facility.published_capacity, int | float)
            or not math.isfinite(float(facility.published_capacity))
            or facility.published_capacity < 0
        ):
            raise RegistryValidationError(
                "published_capacity must be a finite non-negative number or null."
            )
        if facility.capacity_unit is None or facility.capacity_scope is None:
            raise RegistryValidationError(
                "published_capacity requires capacity_unit and capacity_scope."
            )
    _validate_optional_text(facility.capacity_unit, "capacity_unit")
    if facility.capacity_scope is not None:
        _validate_enum(facility.capacity_scope, CapacityScope, "capacity_scope")
    _validate_date(facility.capacity_as_of, "capacity_as_of")
    if facility.tank_count is not None and (
        isinstance(facility.tank_count, bool)
        or not isinstance(facility.tank_count, int)
        or facility.tank_count < 0
    ):
        raise RegistryValidationError("tank_count must be a non-negative integer.")

    if not isinstance(facility.source_ids, tuple):
        raise RegistryValidationError("source_ids must be a tuple.")
    for source_id in facility.source_ids:
        _validate_id(source_id, "source_id")
    if len(set(facility.source_ids)) != len(facility.source_ids):
        raise RegistryValidationError("source_ids must not contain duplicates.")


def validate_facility_source(source: FacilitySource) -> None:
    """Validate source metadata, allowing unknown dates and confidence."""
    if not isinstance(source, FacilitySource):
        raise RegistryValidationError("source must be a FacilitySource record.")
    _validate_id(source.source_id, "source_id")
    _validate_id(source.facility_id, "facility_id")
    _validate_enum(source.claim_type, ClaimType, "claim_type")
    _validate_optional_text(source.source_name, "source_name")
    if source.source_name is None:
        raise RegistryValidationError("source_name is required.")
    _validate_source_url(source.source_url)
    _validate_date(source.publication_date, "publication_date")
    _validate_datetime(source.accessed_at, "accessed_at")
    _validate_enum(
        source.verification_status, VerificationStatus, "verification_status"
    )
    _validate_optional_text(source.notes, "notes")
    if source.confidence is not None and (
        isinstance(source.confidence, bool)
        or not isinstance(source.confidence, int | float)
        or not math.isfinite(float(source.confidence))
        or not 0 <= source.confidence <= 1
    ):
        raise RegistryValidationError("confidence must be between 0 and 1 or null.")
    try:
        json.dumps(source.claim_value, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise RegistryValidationError(
            "claim_value must be JSON-serializable and finite."
        ) from exc
