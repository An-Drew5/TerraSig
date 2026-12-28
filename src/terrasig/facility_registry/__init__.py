"""Evidence-backed registry for petroleum storage facilities."""

from terrasig.facility_registry.ara_seed import build_initial_rotterdam_registry
from terrasig.facility_registry.models import (
    CapacityScope,
    ClaimType,
    Facility,
    FacilitySource,
    FacilityType,
    ProductEvidenceStatus,
    VerificationStatus,
)
from terrasig.facility_registry.reporting import (
    build_registry_quality_report,
    registry_json,
    registry_quality_report_json,
)
from terrasig.facility_registry.repository import (
    DuplicateFacilityIDError,
    DuplicateSourceIDError,
    FacilityRepository,
    PossibleDuplicateFacilityWarning,
    UnknownFacilityError,
)
from terrasig.facility_registry.validation import RegistryValidationError

__all__ = [
    "CapacityScope",
    "ClaimType",
    "DuplicateFacilityIDError",
    "DuplicateSourceIDError",
    "Facility",
    "FacilityRepository",
    "FacilitySource",
    "FacilityType",
    "PossibleDuplicateFacilityWarning",
    "ProductEvidenceStatus",
    "RegistryValidationError",
    "UnknownFacilityError",
    "VerificationStatus",
    "build_registry_quality_report",
    "build_initial_rotterdam_registry",
    "registry_json",
    "registry_quality_report_json",
]
