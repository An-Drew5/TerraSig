"""Tests for deterministic, evidence-linked Rotterdam seed records."""

import json

from terrasig.facility_registry import (
    CapacityScope,
    ClaimType,
    FacilityType,
    ProductEvidenceStatus,
    VerificationStatus,
    build_initial_rotterdam_registry,
    build_registry_quality_report,
    registry_json,
)


def test_initial_registry_contains_the_two_candidate_facilities() -> None:
    repository = build_initial_rotterdam_registry()
    facilities = {
        facility.facility_id: facility for facility in repository.list_facilities()
    }

    assert set(facilities) == {"rotterdam_str", "rotterdam_vopak_laurenshaven"}
    assert len({facility.facility_id for facility in facilities.values()}) == 2

    str_facility = facilities["rotterdam_str"]
    assert str_facility.facility_name == "Service Terminal Rotterdam"
    assert str_facility.alternative_names == ("STR",)
    assert str_facility.operator == "Service Terminal Rotterdam B.V."
    assert str_facility.official_address == (
        "Torontostraat 20, Port 4540, 3197 KN Botlek-Rotterdam, Netherlands"
    )
    assert str_facility.facility_type is FacilityType.MIXED_PETROLEUM

    laurenshaven = facilities["rotterdam_vopak_laurenshaven"]
    assert laurenshaven.facility_name == "Vopak Terminal Laurenshaven"
    assert laurenshaven.operator == "Vopak Terminal Europoort"
    assert laurenshaven.parent_company is None
    assert laurenshaven.official_address == (
        "Montrealweg 25, Port 4316, 3197 KH Botlek Rotterdam, Netherlands"
    )
    assert laurenshaven.facility_type is FacilityType.REFINED_PRODUCTS


def test_products_are_source_backed_and_facilities_remain_candidates() -> None:
    repository = build_initial_rotterdam_registry()

    for facility in repository.list_facilities():
        assert facility.verification_status is VerificationStatus.CANDIDATE
        assert facility.product_evidence_status is ProductEvidenceStatus.CONFIRMED
        product_sources = [
            source
            for source in repository.sources_for_facility(facility.facility_id)
            if source.claim_type is ClaimType.PRODUCT
        ]
        assert product_sources
        assert all(
            source.verification_status is VerificationStatus.VERIFIED
            for source in product_sources
        )

    str_products = repository.get_facility("rotterdam_str").products_handled
    assert str_products == ("Gas Oil", "Fuel Oil", "Biofuels")
    vopak_products = repository.get_facility(
        "rotterdam_vopak_laurenshaven"
    ).products_handled
    assert vopak_products == ("Gasoil", "Diesel", "Middle distillates")


def test_str_capacity_is_terminal_wide_multi_product_capacity() -> None:
    repository = build_initial_rotterdam_registry()
    facility = repository.get_facility("rotterdam_str")

    assert facility.published_capacity == 240000
    assert facility.capacity_unit == "m3"
    assert facility.capacity_scope is CapacityScope.TERMINAL
    assert facility.tank_count is None
    assert facility.latitude is None
    assert facility.geometry is None
    assert "not diesel-only" in facility.notes

    capacity_sources = [
        source
        for source in repository.sources_for_facility(facility.facility_id)
        if source.claim_type is ClaimType.CAPACITY
    ]
    assert len(capacity_sources) == 1
    assert capacity_sources[0].claim_value == {
        "value": 240000,
        "unit": "m3",
        "scope": "terminal",
        "product_scope": "multi-product operations",
    }


def test_laurenshaven_permit_capacity_is_not_reconciled() -> None:
    repository = build_initial_rotterdam_registry()
    facility = repository.get_facility("rotterdam_vopak_laurenshaven")
    capacity_sources = [
        source
        for source in repository.sources_for_facility(facility.facility_id)
        if source.claim_type is ClaimType.CAPACITY
    ]

    assert len(capacity_sources) == 1
    capacity_source = capacity_sources[0]
    assert capacity_source.claim_value == {
        "value": 925000,
        "unit": "m3",
        "scope": "permitted installation",
    }
    assert capacity_source.publication_date == "2025-07-28"
    assert "not reconciled current operational" in capacity_source.notes
    assert facility.published_capacity is None
    assert facility.capacity_unit is None
    assert facility.capacity_scope is None
    assert facility.tank_count is None
    assert facility.latitude is None
    assert facility.geometry is None


def test_laurenshaven_permit_applicant_is_not_an_operator_claim() -> None:
    repository = build_initial_rotterdam_registry()
    facility = repository.get_facility("rotterdam_vopak_laurenshaven")
    sources = repository.sources_for_facility(facility.facility_id)
    applicant_source = repository.get_source(
        "src_rotterdam_vopak_laurenshaven_permit_applicant"
    )
    operator_sources = [
        source for source in sources if source.claim_type is ClaimType.OPERATOR
    ]

    assert applicant_source.claim_type is ClaimType.PERMIT_APPLICANT
    assert (
        applicant_source.claim_value
        == "Vopak Terminal Laurenshaven B.V. (permit applicant)"
    )
    assert operator_sources
    assert all(
        source.source_id != applicant_source.source_id for source in operator_sources
    )
    assert any(
        source.claim_value == "Vopak Terminal Europoort" for source in operator_sources
    )
    assert facility.operator == "Vopak Terminal Europoort"


def test_source_ids_are_unique_and_sources_link_to_the_correct_facility() -> None:
    repository = build_initial_rotterdam_registry()
    sources = repository.list_sources()
    source_ids = [source.source_id for source in sources]

    assert len(source_ids) == len(set(source_ids))
    for facility in repository.list_facilities():
        linked_sources = repository.sources_for_facility(facility.facility_id)
        assert linked_sources
        assert all(
            source.facility_id == facility.facility_id for source in linked_sources
        )
        assert set(facility.source_ids) == {
            source.source_id for source in linked_sources
        }


def test_source_dates_are_not_invented_and_permit_date_is_preserved() -> None:
    repository = build_initial_rotterdam_registry()
    sources = repository.list_sources()

    permit_sources = [
        source for source in sources if source.publication_date is not None
    ]
    assert {source.publication_date for source in permit_sources} == {"2025-07-28"}
    assert all(source.accessed_at is None for source in sources)


def test_registry_export_is_deterministic_and_quality_statuses_are_consistent() -> None:
    first = build_initial_rotterdam_registry()
    second = build_initial_rotterdam_registry()

    first_json = registry_json(first)
    assert first_json == registry_json(second)
    exported = json.loads(first_json)
    assert len(exported["facilities"]) == 2
    assert len(exported["sources"]) == len(first.list_sources())

    quality = build_registry_quality_report(first)
    assert quality["facility_count"] == 2
    assert quality["verification_status_counts"]["candidate"] == 2
    assert quality["verified_without_verified_evidence"] == []
    assert quality["confirmed_without_verified_product_evidence"] == []
