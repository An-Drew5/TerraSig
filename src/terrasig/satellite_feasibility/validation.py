"""Validation and canonicalization for satellite catalogue search inputs."""

import math
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime, time
from typing import TypeAlias

from terrasig.satellite_feasibility.models import SatelliteCollection, SearchRequest

DateInput: TypeAlias = date | datetime | str
BBoxInput: TypeAlias = Sequence[int | float]
CollectionInput: TypeAlias = (
    SatelliteCollection | str | Iterable[SatelliteCollection | str]
)


class InputValidationError(ValueError):
    """Raised when a search request contains invalid user-provided values."""


def _parse_datetime(value: DateInput, *, is_end: bool) -> datetime:
    """Parse a date or ISO-8601 datetime and return an aware UTC datetime."""
    parsed: date | datetime
    date_only = False

    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = value
        date_only = True
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            raise InputValidationError("Search dates must not be empty.")
        if "T" in text or " " in text:
            try:
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError as exc:
                raise InputValidationError(
                    f"Invalid ISO-8601 datetime: {value!r}."
                ) from exc
        else:
            try:
                parsed = date.fromisoformat(text)
            except ValueError as exc:
                raise InputValidationError(f"Invalid ISO date: {value!r}.") from exc
            date_only = True
    else:
        raise InputValidationError(
            "Search dates must be date, datetime, or ISO-8601 strings."
        )

    if date_only:
        parsed_date = parsed
        assert isinstance(parsed_date, date)
        parsed_datetime = datetime.combine(
            parsed_date,
            time.max if is_end else time.min,
            tzinfo=UTC,
        )
    else:
        assert isinstance(parsed, datetime)
        parsed_datetime = parsed
        if parsed_datetime.tzinfo is None:
            parsed_datetime = parsed_datetime.replace(tzinfo=UTC)
        else:
            parsed_datetime = parsed_datetime.astimezone(UTC)

    return parsed_datetime


def _format_datetime(value: datetime) -> str:
    """Format an aware UTC datetime as RFC 3339 with a Z suffix."""
    return value.isoformat().replace("+00:00", "Z")


def _validate_bbox(bbox: BBoxInput) -> tuple[float, float, float, float]:
    """Validate west, south, east, north WGS84 bounds.

    Antimeridian-crossing bounds are intentionally unsupported.
    """
    if (
        not isinstance(bbox, Sequence)
        or isinstance(bbox, str | bytes)
        or len(bbox) != 4
    ):
        raise InputValidationError(
            "Bounding box must contain west, south, east, and north coordinates."
        )

    values: list[float] = []
    for coordinate in bbox:
        if isinstance(coordinate, bool) or not isinstance(coordinate, int | float):
            raise InputValidationError("Bounding box coordinates must be numbers.")
        value = float(coordinate)
        if not math.isfinite(value):
            raise InputValidationError("Bounding box coordinates must be finite.")
        values.append(value)

    west, south, east, north = values
    if not -180 <= west <= 180 or not -180 <= east <= 180:
        raise InputValidationError("Bounding box longitude must be within [-180, 180].")
    if not -90 <= south <= 90 or not -90 <= north <= 90:
        raise InputValidationError("Bounding box latitude must be within [-90, 90].")
    if west > east:
        raise InputValidationError("Bounding box west longitude must not exceed east.")
    if south > north:
        raise InputValidationError("Bounding box south latitude must not exceed north.")

    return west, south, east, north


def _validate_collections(
    collections: CollectionInput,
) -> tuple[SatelliteCollection, ...]:
    """Normalize one collection or an iterable of supported collection IDs."""
    if isinstance(collections, str | SatelliteCollection):
        values: Iterable[SatelliteCollection | str] = (collections,)
    elif isinstance(collections, Iterable):
        values = collections
    else:
        raise InputValidationError("At least one satellite collection is required.")

    normalized: list[SatelliteCollection] = []
    for value in values:
        if isinstance(value, SatelliteCollection):
            collection = value
        elif isinstance(value, str):
            try:
                collection = SatelliteCollection(value)
            except ValueError as exc:
                available = ", ".join(item.value for item in SatelliteCollection)
                raise InputValidationError(
                    f"Unsupported satellite collection {value!r}; choose from "
                    f"{available}."
                ) from exc
        else:
            raise InputValidationError(
                "Satellite collections must be supported collection IDs."
            )
        if collection not in normalized:
            normalized.append(collection)

    if not normalized:
        raise InputValidationError("At least one satellite collection is required.")
    return tuple(normalized)


def validate_search_request(
    facility_identifier: str,
    bbox_wgs84: BBoxInput,
    start_date: DateInput,
    end_date: DateInput,
    collections: CollectionInput,
) -> SearchRequest:
    """Validate user inputs and produce normalized STAC search parameters.

    Date-only end values include the entire end date. Naive datetimes are
    interpreted as UTC; timezone-aware datetimes are converted to UTC.
    """
    if not isinstance(facility_identifier, str) or not facility_identifier.strip():
        raise InputValidationError("Facility identifier must be a non-empty string.")

    bbox = _validate_bbox(bbox_wgs84)
    start = _parse_datetime(start_date, is_end=False)
    end = _parse_datetime(end_date, is_end=True)
    if start > end:
        raise InputValidationError("Start date must not be after end date.")

    return SearchRequest(
        facility_identifier=facility_identifier.strip(),
        bbox_wgs84=bbox,
        start_datetime=_format_datetime(start),
        end_datetime=_format_datetime(end),
        collections=_validate_collections(collections),
    )
