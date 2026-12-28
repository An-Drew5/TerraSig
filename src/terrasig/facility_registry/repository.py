"""In-memory repository for facilities and their source evidence."""

import json
import re
import warnings
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from terrasig.facility_registry.models import Facility, FacilitySource
from terrasig.facility_registry.validation import (
    RegistryValidationError,
    validate_facility,
    validate_facility_source,
)


class DuplicateFacilityIDError(ValueError):
    """Raised when adding an existing facility identifier."""


class DuplicateSourceIDError(ValueError):
    """Raised when adding an existing evidence identifier."""


class UnknownFacilityError(KeyError):
    """Raised when evidence references a facility absent from the repository."""


class PossibleDuplicateFacilityWarning(UserWarning):
    """Warns when facility details resemble an existing registry entry."""


def _normalized(value: str | None) -> str:
    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


def _to_json_value(value: Any) -> Any:
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, date | datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _to_json_value(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_to_json_value(item) for item in value]
    return value


class FacilityRepository:
    """Store validated facility and evidence records in memory.

    This repository does not fetch external sources or merge possible duplicate
    facilities. Evidence records are append-only and may express conflicting
    claims.
    """

    def __init__(self) -> None:
        self._facilities: dict[str, Facility] = {}
        self._sources: dict[str, FacilitySource] = {}

    def add_facility(self, facility: Facility) -> Facility:
        """Validate and add a facility, warning rather than merging duplicates."""
        validate_facility(facility)
        if facility.facility_id in self._facilities:
            raise DuplicateFacilityIDError(
                f"Facility ID {facility.facility_id!r} already exists."
            )
        dangling_source_ids = [
            source_id
            for source_id in facility.source_ids
            if source_id not in self._sources
        ]
        if dangling_source_ids:
            raise RegistryValidationError(
                f"Facility references unknown source IDs: {dangling_source_ids!r}."
            )
        mismatched_source_ids = [
            source_id
            for source_id in facility.source_ids
            if self._sources[source_id].facility_id != facility.facility_id
        ]
        if mismatched_source_ids:
            raise RegistryValidationError(
                f"Facility references evidence linked to another facility: "
                f"{mismatched_source_ids!r}."
            )
        possible_matches = self.find_possible_duplicates(facility)
        if possible_matches:
            warnings.warn(
                f"Facility {facility.facility_id!r} may duplicate existing "
                f"facility record(s): {', '.join(possible_matches)}. No records "
                "were merged.",
                PossibleDuplicateFacilityWarning,
                stacklevel=2,
            )
        stored_facility = deepcopy(facility)
        self._facilities[facility.facility_id] = stored_facility
        return deepcopy(stored_facility)

    def get_facility(self, facility_id: str) -> Facility:
        """Retrieve a facility by its stable identifier."""
        try:
            return deepcopy(self._facilities[facility_id])
        except KeyError as exc:
            raise KeyError(f"Unknown facility ID {facility_id!r}.") from exc

    def list_facilities(self) -> tuple[Facility, ...]:
        """Return facilities in deterministic ID order."""
        return tuple(
            deepcopy(self._facilities[key]) for key in sorted(self._facilities)
        )

    def add_source(self, source: FacilitySource) -> FacilitySource:
        """Append a source record and attach its ID to the facility record."""
        validate_facility_source(source)
        if source.source_id in self._sources:
            raise DuplicateSourceIDError(
                f"Source ID {source.source_id!r} already exists."
            )
        if source.facility_id not in self._facilities:
            raise UnknownFacilityError(
                f"Source {source.source_id!r} references unknown facility "
                f"{source.facility_id!r}."
            )
        stored_source = deepcopy(source)
        self._sources[source.source_id] = stored_source
        facility = self._facilities[source.facility_id]
        self._facilities[source.facility_id] = replace(
            facility,
            source_ids=(*facility.source_ids, source.source_id),
        )
        return deepcopy(stored_source)

    def get_source(self, source_id: str) -> FacilitySource:
        """Retrieve one evidence record by identifier."""
        try:
            return deepcopy(self._sources[source_id])
        except KeyError as exc:
            raise KeyError(f"Unknown source ID {source_id!r}.") from exc

    def sources_for_facility(self, facility_id: str) -> tuple[FacilitySource, ...]:
        """Return linked evidence records in deterministic ID order."""
        self.get_facility(facility_id)
        return tuple(
            deepcopy(self._sources[source_id])
            for source_id in sorted(self._facilities[facility_id].source_ids)
        )

    def list_sources(self) -> tuple[FacilitySource, ...]:
        """Return all evidence records in deterministic ID order."""
        return tuple(deepcopy(self._sources[key]) for key in sorted(self._sources))

    def find_possible_duplicates(self, facility: Facility) -> tuple[str, ...]:
        """Find likely duplicate names/addresses without merging any records."""
        candidate_names = {
            normalized
            for normalized in (
                _normalized(facility.facility_name),
                *(_normalized(name) for name in facility.alternative_names),
            )
            if normalized
        }
        candidate_address = _normalized(facility.official_address)
        candidate_operator = _normalized(facility.operator)
        matches: list[str] = []
        for existing in self._facilities.values():
            existing_names = {
                normalized
                for normalized in (
                    _normalized(existing.facility_name),
                    *(_normalized(name) for name in existing.alternative_names),
                )
                if normalized
            }
            same_name = bool(candidate_names & existing_names)
            same_address = bool(
                candidate_address
                and candidate_address == _normalized(existing.official_address)
            )
            shared_operator = bool(
                candidate_operator
                and candidate_operator == _normalized(existing.operator)
            )
            shared_port = _normalized(facility.port_name) == _normalized(
                existing.port_name
            ) and bool(_normalized(facility.port_name))
            similar_names = any(
                min(len(left), len(right)) >= 5 and (left in right or right in left)
                for left in candidate_names
                for right in existing_names
            )
            if (
                same_name
                or same_address
                or (shared_operator and shared_port and similar_names)
            ):
                matches.append(existing.facility_id)
        return tuple(sorted(matches))

    def to_dict(self) -> dict[str, Any]:
        """Return a machine-readable registry document."""
        facilities = []
        for facility in self.list_facilities():
            facilities.append(_to_json_value(asdict(facility)))
        sources = [_to_json_value(asdict(source)) for source in self.list_sources()]
        return {"facilities": facilities, "sources": sources}

    def export_json(self, *, indent: int = 2) -> str:
        """Export the registry deterministically as JSON."""
        return json.dumps(
            self.to_dict(),
            indent=indent,
            sort_keys=True,
            allow_nan=False,
        )
