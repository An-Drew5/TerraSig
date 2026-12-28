"""Machine-readable registry exports and concise data-quality summaries."""

import json
from typing import Any

from terrasig.facility_registry.models import (
    ClaimType,
    ProductEvidenceStatus,
    VerificationStatus,
)
from terrasig.facility_registry.repository import FacilityRepository


def build_registry_quality_report(repository: FacilityRepository) -> dict[str, Any]:
    """Summarize verification status and important evidence gaps."""
    facilities = repository.list_facilities()
    status_counts = {
        status.value: sum(
            facility.verification_status is status for facility in facilities
        )
        for status in VerificationStatus
    }

    missing_coordinates = [
        facility.facility_id
        for facility in facilities
        if facility.latitude is None or facility.longitude is None
    ]
    missing_boundaries = [
        facility.facility_id for facility in facilities if facility.geometry is None
    ]
    missing_product_evidence = []
    missing_capacity_sources = []
    verified_without_verified_evidence = []
    confirmed_without_verified_product_evidence = []
    for facility in facilities:
        sources = repository.sources_for_facility(facility.facility_id)
        verified_products = any(
            source.claim_type is ClaimType.PRODUCT
            and source.verification_status is VerificationStatus.VERIFIED
            for source in sources
        )
        verified_capacity_source = any(
            source.claim_type is ClaimType.CAPACITY
            and source.verification_status is VerificationStatus.VERIFIED
            for source in sources
        )
        if not verified_products:
            missing_product_evidence.append(facility.facility_id)
        if not verified_capacity_source:
            missing_capacity_sources.append(facility.facility_id)
        if facility.verification_status is VerificationStatus.VERIFIED and not any(
            source.verification_status is VerificationStatus.VERIFIED
            for source in sources
        ):
            verified_without_verified_evidence.append(facility.facility_id)
        if (
            facility.product_evidence_status is ProductEvidenceStatus.CONFIRMED
            and not verified_products
        ):
            confirmed_without_verified_product_evidence.append(facility.facility_id)

    return {
        "facility_count": len(facilities),
        "verification_status_counts": status_counts,
        "missing_coordinates": missing_coordinates,
        "missing_boundaries": missing_boundaries,
        "missing_product_evidence": missing_product_evidence,
        "missing_capacity_sources": missing_capacity_sources,
        "verified_without_verified_evidence": verified_without_verified_evidence,
        "confirmed_without_verified_product_evidence": (
            confirmed_without_verified_product_evidence
        ),
    }


def registry_json(repository: FacilityRepository, *, indent: int = 2) -> str:
    """Export facilities and all linked evidence as deterministic JSON."""
    return repository.export_json(indent=indent)


def registry_quality_report_json(
    repository: FacilityRepository, *, indent: int = 2
) -> str:
    """Serialize the concise registry quality report."""
    return json.dumps(
        build_registry_quality_report(repository),
        indent=indent,
        sort_keys=True,
        allow_nan=False,
    )
