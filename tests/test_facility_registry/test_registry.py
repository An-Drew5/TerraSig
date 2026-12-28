"""Tests for facility registry validation, evidence, and reporting."""

import json
from datetime import UTC, date, datetime

import pytest

from terrasig.facility_registry import (
    CapacityScope,
    ClaimType,
    DuplicateFacilityIDError,
    Facility,
    FacilityRepository,
    FacilitySource,
    FacilityType,
    PossibleDuplicateFacilityWarning,
    ProductEvidenceStatus,
    RegistryValidationError,
    VerificationStatus,
    build_registry_quality_report,
    registry_json,
    registry_quality_report_json,
)
from terrasig.facility_registry.validation import validate_facility_source


def _facility(**overrides: object) -> Facility:
    values: dict[str, object] = {
        "facility_id": "rotterdam-terminal-1",
        "facility_name": "Example Terminal",
        "port_region": "ARA",
        "port_name": "Rotterdam",
        "country": "Netherlands",
        "verification_status": VerificationStatus.CANDIDATE,
    }
    values.update(overrides)
    return Facility(**values)  # type: ignore[arg-type]


def _source(**overrides: object) -> FacilitySource:
    values: dict[str, object] = {
        "source_id": "source-1",
        "facility_id": "rotterdam-terminal-1",
        "claim_type": ClaimType.PRODUCT,
        "claim_value": "gasoil",
        "source_name": "Official terminal page",
        "source_url": "https://example.com/terminal",
        "publication_date": None,
        "accessed_at": datetime(2026, 12, 28, tzinfo=UTC),
        "verification_status": VerificationStatus.UNVERIFIED,
    }
    values.update(overrides)
    return FacilitySource(**values)  # type: ignore[arg-type]


def test_valid_facility_and_missing_optional_information_are_accepted() -> None:
    repository = FacilityRepository()
    facility = _facility()

    repository.add_facility(facility)

    assert repository.get_facility(facility.facility_id) == facility
    assert facility.latitude is None
    assert facility.longitude is None
    assert facility.geometry is None
    assert facility.published_capacity is None
    assert facility.tank_count is None


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("latitude", 91.0, "latitude"),
        ("longitude", -181.0, "longitude"),
        ("latitude", 51.0, "both be provided"),
    ],
)
def test_invalid_coordinates_are_rejected(
    field: str, value: float, message: str
) -> None:
    kwargs: dict[str, object] = {field: value}
    if field == "latitude" and value == 51.0:
        kwargs["longitude"] = None
    with pytest.raises(RegistryValidationError, match=message):
        FacilityRepository().add_facility(_facility(**kwargs))


def test_invalid_verification_status_is_rejected() -> None:
    with pytest.raises(RegistryValidationError, match="verification_status"):
        FacilityRepository().add_facility(_facility(verification_status="trusted"))


def test_invalid_facility_identifier_is_rejected() -> None:
    with pytest.raises(RegistryValidationError, match="facility_id"):
        FacilityRepository().add_facility(_facility(facility_id="bad id"))


def test_duplicate_facility_id_is_rejected() -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility())
    with pytest.raises(DuplicateFacilityIDError):
        repository.add_facility(_facility(facility_name="Another Name"))


def test_possible_duplicate_warns_without_automatic_merge() -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility(official_address="Harbor Road 1"))

    with pytest.warns(PossibleDuplicateFacilityWarning):
        repository.add_facility(
            _facility(
                facility_id="rotterdam-terminal-2",
                facility_name="Example Terminal Rotterdam",
                official_address=" harbor road 1 ",
            )
        )

    assert len(repository.list_facilities()) == 2


def test_evidence_must_link_to_an_existing_facility() -> None:
    with pytest.raises(KeyError, match="unknown facility"):
        FacilityRepository().add_source(_source())


@pytest.mark.parametrize(
    "url",
    [
        "",
        "ftp://example.com/source",
        "https:///missing-host",
        "https://user:pw@example.com",
        "https://example.com:99999/source",
    ],
)
def test_missing_or_invalid_source_urls_are_rejected(url: str) -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility())
    with pytest.raises(RegistryValidationError, match="source_url"):
        repository.add_source(_source(source_url=url))


def test_invalid_source_dates_are_rejected() -> None:
    with pytest.raises(RegistryValidationError, match="publication_date"):
        validate_facility_source(_source(publication_date="28-12-2026"))


def test_invalid_confidence_is_rejected() -> None:
    with pytest.raises(RegistryValidationError, match="confidence"):
        validate_facility_source(_source(confidence=1.1))


def test_conflicting_evidence_is_retained_and_linked() -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility())
    first = _source(source_id="source-gasoil", claim_value="gasoil")
    second = _source(
        source_id="source-no-diesel",
        claim_value="diesel not listed",
        verification_status=VerificationStatus.REJECTED,
    )

    repository.add_source(first)
    repository.add_source(second)

    assert repository.sources_for_facility("rotterdam-terminal-1") == (
        first,
        second,
    )
    assert repository.get_facility("rotterdam-terminal-1").source_ids == (
        "source-gasoil",
        "source-no-diesel",
    )


def test_unknown_capacity_remains_null_in_registry_export() -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility())

    exported = json.loads(registry_json(repository))

    assert exported["facilities"][0]["published_capacity"] is None
    assert exported["facilities"][0]["capacity_scope"] is None


def test_nested_geometry_is_isolated_from_callers_and_json_export() -> None:
    repository = FacilityRepository()
    geometry = {
        "type": "Polygon",
        "coordinates": [[[4.0, 51.0], [4.1, 51.0], [4.0, 51.0]]],
    }
    facility = _facility(geometry=geometry, geometry_source="official source")
    added = repository.add_facility(facility)

    geometry["coordinates"][0][0][0] = 100
    facility.geometry["coordinates"][0][0][1] = 100
    added.geometry["coordinates"][0][1][0] = 200
    retrieved = repository.get_facility(facility.facility_id)
    retrieved.geometry["coordinates"][0][2][0] = 300

    expected = {
        "type": "Polygon",
        "coordinates": [[[4.0, 51.0], [4.1, 51.0], [4.0, 51.0]]],
    }
    assert repository.get_facility(facility.facility_id).geometry == expected
    exported = json.loads(registry_json(repository))
    assert exported["facilities"][0]["geometry"] == expected


def test_nested_claim_value_is_isolated_from_callers_and_json_export() -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility())
    claim_value = {"capacity": {"value": 20, "unit": "m3"}, "source_note": ["a"]}
    source = _source(claim_type=ClaimType.CAPACITY, claim_value=claim_value)
    added = repository.add_source(source)

    claim_value["capacity"]["value"] = 999
    source.claim_value["source_note"].append("mutated")
    added.claim_value["capacity"]["unit"] = "invented"
    retrieved = repository.get_source(source.source_id)
    retrieved.claim_value["source_note"].clear()

    expected = {"capacity": {"value": 20, "unit": "m3"}, "source_note": ["a"]}
    assert repository.get_source(source.source_id).claim_value == expected
    exported = json.loads(registry_json(repository))
    assert exported["sources"][0]["claim_value"] == expected


def test_general_petroleum_does_not_infer_diesel_handling() -> None:
    facility = _facility(
        facility_type=FacilityType.MIXED_PETROLEUM,
        products_handled=("petroleum",),
        product_evidence_status=ProductEvidenceStatus.UNVERIFIED,
    )

    FacilityRepository().add_facility(facility)

    assert facility.products_handled == ("petroleum",)
    assert "diesel" not in facility.products_handled
    assert facility.product_evidence_status is ProductEvidenceStatus.UNVERIFIED


def test_crude_only_facility_is_not_classified_as_refined_products() -> None:
    facility = _facility(
        facility_type=FacilityType.CRUDE_OIL,
        products_handled=("crude oil",),
    )

    FacilityRepository().add_facility(facility)

    assert facility.facility_type is FacilityType.CRUDE_OIL
    assert facility.facility_type is not FacilityType.REFINED_PRODUCTS


def test_capacity_requires_unit_and_explicit_scope() -> None:
    with pytest.raises(RegistryValidationError, match="capacity_unit"):
        FacilityRepository().add_facility(_facility(published_capacity=1000))

    facility = _facility(
        published_capacity=1000,
        capacity_unit="m3",
        capacity_scope=CapacityScope.TERMINAL,
        capacity_as_of=date(2026, 1, 1),
    )
    FacilityRepository().add_facility(facility)


@pytest.mark.parametrize(
    "scope",
    [
        CapacityScope.TERMINAL,
        CapacityScope.INDIVIDUAL_TANK,
        CapacityScope.TANK_FARM,
        CapacityScope.CONNECTED_TERMINAL_COMPLEX,
    ],
)
def test_capacity_scope_is_preserved_without_inference(scope: CapacityScope) -> None:
    facility = _facility(
        published_capacity=1000,
        capacity_unit="m3",
        capacity_scope=scope,
    )
    repository = FacilityRepository()

    repository.add_facility(facility)

    assert repository.get_facility(facility.facility_id).capacity_scope is scope
    assert repository.get_facility(facility.facility_id).capacity_scope is not None


def test_quality_report_and_json_export_include_evidence_gaps() -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility())
    report = build_registry_quality_report(repository)

    assert report["facility_count"] == 1
    assert report["verification_status_counts"]["candidate"] == 1
    assert report["missing_coordinates"] == ["rotterdam-terminal-1"]
    assert report["missing_boundaries"] == ["rotterdam-terminal-1"]
    assert report["missing_product_evidence"] == ["rotterdam-terminal-1"]
    assert report["missing_capacity_sources"] == ["rotterdam-terminal-1"]
    assert report["verified_without_verified_evidence"] == []
    assert report["confirmed_without_verified_product_evidence"] == []
    assert json.loads(registry_quality_report_json(repository)) == report


def test_quality_report_flags_unsupported_verified_statuses_without_downgrading() -> (
    None
):
    repository = FacilityRepository()
    verified = _facility(
        facility_id="verified-without-evidence",
        facility_name="Verified Facility",
        verification_status=VerificationStatus.VERIFIED,
    )
    confirmed = _facility(
        facility_id="confirmed-without-product-source",
        facility_name="Confirmed Facility",
        product_evidence_status=ProductEvidenceStatus.CONFIRMED,
    )
    supported = _facility(
        facility_id="verified-with-product-source",
        facility_name="Supported Facility",
        verification_status=VerificationStatus.VERIFIED,
        product_evidence_status=ProductEvidenceStatus.CONFIRMED,
    )
    repository.add_facility(verified)
    repository.add_facility(confirmed)
    repository.add_facility(supported)
    repository.add_source(
        _source(
            source_id="confirmed-but-only-location",
            facility_id=confirmed.facility_id,
            claim_type=ClaimType.LOCATION,
            claim_value="Rotterdam",
            verification_status=VerificationStatus.VERIFIED,
        )
    )
    repository.add_source(
        _source(
            source_id="verified-product-source",
            facility_id=supported.facility_id,
            claim_type=ClaimType.PRODUCT,
            claim_value="gasoil",
            verification_status=VerificationStatus.VERIFIED,
        )
    )

    report = build_registry_quality_report(repository)

    assert report["verified_without_verified_evidence"] == ["verified-without-evidence"]
    assert report["confirmed_without_verified_product_evidence"] == [
        "confirmed-without-product-source"
    ]
    assert repository.get_facility(verified.facility_id).verification_status is (
        VerificationStatus.VERIFIED
    )
    assert repository.get_facility(confirmed.facility_id).product_evidence_status is (
        ProductEvidenceStatus.CONFIRMED
    )
    supported_report = build_registry_quality_report(repository)
    assert (
        "verified-with-product-source"
        not in supported_report["verified_without_verified_evidence"]
    )
    assert (
        "verified-with-product-source"
        not in supported_report["confirmed_without_verified_product_evidence"]
    )


def test_verified_product_and_capacity_sources_resolve_quality_gaps() -> None:
    repository = FacilityRepository()
    repository.add_facility(_facility())
    repository.add_source(
        _source(
            source_id="product-verified",
            verification_status=VerificationStatus.VERIFIED,
        )
    )
    repository.add_source(
        _source(
            source_id="capacity-verified",
            claim_type=ClaimType.CAPACITY,
            claim_value={"value": 10, "unit": "m3", "scope": "terminal"},
            verification_status=VerificationStatus.VERIFIED,
            source_url="https://example.com/capacity",
        )
    )
    report = build_registry_quality_report(repository)

    assert report["missing_product_evidence"] == []
    assert report["missing_capacity_sources"] == []
