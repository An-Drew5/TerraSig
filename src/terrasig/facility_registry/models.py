"""Typed records for an evidence-backed petroleum facility registry."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any


class VerificationStatus(StrEnum):
    """Review state for a facility or evidence claim."""

    VERIFIED = "verified"
    CANDIDATE = "candidate"
    UNVERIFIED = "unverified"
    REJECTED = "rejected"


class ProductEvidenceStatus(StrEnum):
    """Strength of evidence specifically supporting handled products."""

    CONFIRMED = "confirmed"
    PARTIAL = "partial"
    UNVERIFIED = "unverified"


class FacilityType(StrEnum):
    """Broad facility class; product classes are not inferred from this alone."""

    REFINED_PRODUCTS = "refined_products"
    CRUDE_OIL = "crude_oil"
    MIXED_PETROLEUM = "mixed_petroleum"
    CHEMICALS = "chemicals"
    OTHER = "other"


class ClaimType(StrEnum):
    """Claim categories supported by a source record."""

    OPERATOR = "operator"
    LOCATION = "location"
    GEOMETRY = "geometry"
    PRODUCT = "product"
    CAPACITY = "capacity"
    TANK_COUNT = "tank_count"
    OPERATING_STATUS = "operating_status"
    OWNERSHIP = "ownership"
    PERMIT_APPLICANT = "permit_applicant"


class CapacityScope(StrEnum):
    """Scope to which a published capacity figure explicitly applies."""

    TERMINAL = "terminal"
    INDIVIDUAL_TANK = "individual_tank"
    TANK_FARM = "tank_farm"
    CONNECTED_TERMINAL_COMPLEX = "connected_terminal_complex"


@dataclass(frozen=True)
class Facility:
    """Facility record; optional unknown facts remain ``None``."""

    facility_id: str
    facility_name: str
    alternative_names: tuple[str, ...] = ()
    port_region: str | None = None
    port_name: str | None = None
    country: str | None = None
    operator: str | None = None
    parent_company: str | None = None
    official_address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    geometry: dict[str, Any] | None = None
    geometry_source: str | None = None
    geometry_verified_at: datetime | str | None = None
    facility_type: FacilityType | None = None
    products_handled: tuple[str, ...] = ()
    product_evidence_status: ProductEvidenceStatus = ProductEvidenceStatus.UNVERIFIED
    published_capacity: float | None = None
    capacity_unit: str | None = None
    capacity_scope: CapacityScope | None = None
    capacity_as_of: date | str | None = None
    tank_count: int | None = None
    operating_status: str | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    source_ids: tuple[str, ...] = ()
    notes: str | None = None


@dataclass(frozen=True)
class FacilitySource:
    """A dated source record supporting or contradicting one facility claim."""

    source_id: str
    facility_id: str
    claim_type: ClaimType
    claim_value: Any
    source_name: str
    source_url: str
    publication_date: date | str | None = None
    accessed_at: datetime | str | None = None
    confidence: float | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    notes: str | None = None
