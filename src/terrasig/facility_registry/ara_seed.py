"""Deterministic, source-linked seed records for initial Rotterdam research."""

from terrasig.facility_registry.models import (
    CapacityScope,
    ClaimType,
    Facility,
    FacilitySource,
    FacilityType,
    ProductEvidenceStatus,
    VerificationStatus,
)
from terrasig.facility_registry.repository import FacilityRepository

_STR_TANK_STORAGE_URL = "https://serviceterminal.com/tank-storage"
_STR_CONTACT_URL = "https://serviceterminal.com/contact"
_STR_ABOUT_URL = "https://serviceterminal.com/about-us"
_VOPAK_LAURENSHAVEN_URL = (
    "https://www.vopak.com/terminals/vopak-terminal-laurenshaven-rotterdam"
)
_VOPAK_LAURENSHAVEN_FACTS_URL = (
    "https://www.vopak.com/terminals/"
    "vopak-terminal-laurenshaven-rotterdam?language_content_entity=en"
)
_PROVINCIAL_NOTICE_URL = "https://zoek.officielebekendmakingen.nl/prb-2025-12258.html"


def _source(
    *,
    source_id: str,
    facility_id: str,
    claim_type: ClaimType,
    claim_value: object,
    source_name: str,
    source_url: str,
    notes: str,
    publication_date: str | None = None,
) -> FacilitySource:
    """Create reviewed source evidence without inventing access timestamps."""
    return FacilitySource(
        source_id=source_id,
        facility_id=facility_id,
        claim_type=claim_type,
        claim_value=claim_value,
        source_name=source_name,
        source_url=source_url,
        publication_date=publication_date,
        accessed_at=None,
        verification_status=VerificationStatus.VERIFIED,
        notes=notes,
    )


def build_initial_rotterdam_registry() -> FacilityRepository:
    """Build the same two candidate facility records and evidence on each call.

    The seed contains source claims supplied for this research task. Sources
    with no stated publication date or access timestamp retain null dates.
    """
    repository = FacilityRepository()

    str_facility = Facility(
        facility_id="rotterdam_str",
        facility_name="Service Terminal Rotterdam",
        alternative_names=("STR",),
        port_region="ARA",
        port_name="Port of Rotterdam",
        country="Netherlands",
        operator="Service Terminal Rotterdam B.V.",
        official_address=(
            "Torontostraat 20, Port 4540, 3197 KN Botlek-Rotterdam, Netherlands"
        ),
        facility_type=FacilityType.MIXED_PETROLEUM,
        products_handled=("Gas Oil", "Fuel Oil", "Biofuels"),
        product_evidence_status=ProductEvidenceStatus.CONFIRMED,
        published_capacity=240000,
        capacity_unit="m3",
        capacity_scope=CapacityScope.TERMINAL,
        verification_status=VerificationStatus.CANDIDATE,
        notes=(
            "Published total terminal storage capacity across product operations; "
            "not diesel-only capacity. Two tank parks are not a tank count."
        ),
    )
    repository.add_facility(str_facility)

    str_sources = (
        _source(
            source_id="src_rotterdam_str_products",
            facility_id=str_facility.facility_id,
            claim_type=ClaimType.PRODUCT,
            claim_value=["Fuel Oil", "Gas Oil", "Biofuels"],
            source_name="Service Terminal Rotterdam tank-storage page",
            source_url=_STR_TANK_STORAGE_URL,
            notes=(
                "The source describes storage and handling of these products. "
                "No publication or access timestamp was supplied."
            ),
        ),
        _source(
            source_id="src_rotterdam_str_terminal_layout",
            facility_id=str_facility.facility_id,
            claim_type=ClaimType.LOCATION,
            claim_value={
                "tank_parks": 2,
                "dedicated_jetty_for": "DMA/Gas Oil",
            },
            source_name="Service Terminal Rotterdam tank-storage page",
            source_url=_STR_TANK_STORAGE_URL,
            notes=(
                "Two tank parks do not establish the number of individual tanks. "
                "No publication or access timestamp was supplied."
            ),
        ),
        _source(
            source_id="src_rotterdam_str_capacity",
            facility_id=str_facility.facility_id,
            claim_type=ClaimType.CAPACITY,
            claim_value={
                "value": 240000,
                "unit": "m3",
                "scope": "terminal",
                "product_scope": "multi-product operations",
            },
            source_name="Service Terminal Rotterdam tank-storage page",
            source_url=_STR_TANK_STORAGE_URL,
            notes=(
                "Published total terminal storage capacity across product "
                "operations; this is not diesel-only capacity. No publication "
                "or access timestamp was supplied."
            ),
        ),
        _source(
            source_id="src_rotterdam_str_address",
            facility_id=str_facility.facility_id,
            claim_type=ClaimType.LOCATION,
            claim_value=(
                "Torontostraat 20, Port 4540, 3197 KN Botlek-Rotterdam, Netherlands"
            ),
            source_name="Service Terminal Rotterdam contact page",
            source_url=_STR_CONTACT_URL,
            notes="Address as supplied from the official contact page.",
        ),
        _source(
            source_id="src_rotterdam_str_legal_entity",
            facility_id=str_facility.facility_id,
            claim_type=ClaimType.OPERATOR,
            claim_value="Service Terminal Rotterdam B.V.",
            source_name="Service Terminal Rotterdam contact page",
            source_url=_STR_CONTACT_URL,
            notes="Legal entity named on the supplied official contact page.",
        ),
        _source(
            source_id="src_rotterdam_str_about_identity",
            facility_id=str_facility.facility_id,
            claim_type=ClaimType.OPERATOR,
            claim_value="Independent liquid bulk terminal",
            source_name="Service Terminal Rotterdam about page",
            source_url=_STR_ABOUT_URL,
            notes=(
                "Identity/operator characterization from the supplied about "
                "page; no parent company claim is made."
            ),
        ),
        _source(
            source_id="src_rotterdam_str_about_products",
            facility_id=str_facility.facility_id,
            claim_type=ClaimType.PRODUCT,
            claim_value=["Gas Oil", "Fuel Oil", "Biofuels"],
            source_name="Service Terminal Rotterdam about page",
            source_url=_STR_ABOUT_URL,
            notes="Corroborates marine-fuel handling as supplied in the brief.",
        ),
    )
    for source in str_sources:
        repository.add_source(source)

    laurenshaven = Facility(
        facility_id="rotterdam_vopak_laurenshaven",
        facility_name="Vopak Terminal Laurenshaven",
        port_region="ARA",
        port_name="Port of Rotterdam",
        country="Netherlands",
        operator="Vopak Terminal Europoort",
        official_address=(
            "Montrealweg 25, Port 4316, 3197 KH Botlek Rotterdam, Netherlands"
        ),
        facility_type=FacilityType.REFINED_PRODUCTS,
        products_handled=("Gasoil", "Diesel", "Middle distillates"),
        product_evidence_status=ProductEvidenceStatus.CONFIRMED,
        verification_status=VerificationStatus.CANDIDATE,
        notes=(
            "The facility operator is recorded as Vopak Terminal Europoort per "
            "the supplied Vopak description. The permit applicant is a separate "
            "legal entity. Regulatory installation capacity is evidence only "
            "and is not reconciled into the facility capacity fields."
        ),
    )
    repository.add_facility(laurenshaven)

    laurenshaven_sources = (
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_products",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.PRODUCT,
            claim_value=["Gasoil", "Diesel", "Middle distillates"],
            source_name="Vopak Terminal Laurenshaven page",
            source_url=_VOPAK_LAURENSHAVEN_URL,
            notes=(
                "Vopak describes the terminal as specialized in gasoil/diesel "
                "storage and transshipment and as a marketplace for middle "
                "distillates. No publication or access timestamp was supplied."
            ),
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_operator",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.OPERATOR,
            claim_value="Vopak Terminal Europoort",
            source_name="Vopak Terminal Laurenshaven page",
            source_url=_VOPAK_LAURENSHAVEN_URL,
            notes=(
                "Vopak describes Vopak Terminal Europoort as the terminal's "
                "owner and operator. This is not a parent-company assertion."
            ),
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_connection",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.LOCATION,
            claim_value={
                "connected_to": "Vopak Terminal Europoort",
                "relationship": "directly connected",
            },
            source_name="Vopak Terminal Laurenshaven page",
            source_url=_VOPAK_LAURENSHAVEN_URL,
            notes=(
                "Physical connection is retained for overlap/independence "
                "review; it does not establish a separate independent terminal "
                "complex or its capacity."
            ),
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_ownership",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.OWNERSHIP,
            claim_value="Owned by Vopak Terminal Europoort",
            source_name="Vopak Terminal Laurenshaven page",
            source_url=_VOPAK_LAURENSHAVEN_URL,
            notes=(
                "Vopak describes the terminal as owned and operated by Vopak "
                "Terminal Europoort; no parent company is inferred."
            ),
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_address",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.LOCATION,
            claim_value={
                "address": (
                    "Montrealweg 25, Port 4316, 3197 KH Botlek Rotterdam, Netherlands"
                ),
                "access_modes": ["barge", "pipeline", "vessel"],
            },
            source_name="Vopak Terminal Laurenshaven terminal facts page",
            source_url=_VOPAK_LAURENSHAVEN_FACTS_URL,
            notes="Address and access modes as supplied from the terminal facts page.",
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_facts_product",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.PRODUCT,
            claim_value="Gasoil",
            source_name="Vopak Terminal Laurenshaven terminal facts page",
            source_url=_VOPAK_LAURENSHAVEN_FACTS_URL,
            notes="Terminal facts page lists Gasoil as a product.",
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_permit_capacity",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.CAPACITY,
            claim_value={
                "value": 925000,
                "unit": "m3",
                "scope": "permitted installation",
            },
            source_name="Provincial permit notice",
            source_url=_PROVINCIAL_NOTICE_URL,
            publication_date="2025-07-28",
            notes=(
                "Capacity stated in the provincial notice for the permitted "
                "installation at Montrealweg 25. Applicant: Vopak Terminal "
                "Laurenshaven B.V.; applicant is not substituted for the "
                "facility operator. This figure is not reconciled current "
                "operational facility capacity. No access timestamp supplied."
            ),
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_permit_applicant",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.PERMIT_APPLICANT,
            claim_value="Vopak Terminal Laurenshaven B.V. (permit applicant)",
            source_name="Provincial permit notice",
            source_url=_PROVINCIAL_NOTICE_URL,
            publication_date="2025-07-28",
            notes=(
                "Permit applicant is recorded as a distinct legal-entity claim, "
                "not as the facility operator."
            ),
        ),
        _source(
            source_id="src_rotterdam_vopak_laurenshaven_permit_products",
            facility_id=laurenshaven.facility_id,
            claim_type=ClaimType.PRODUCT,
            claim_value=["gas oil", "biodiesel (HVO/FAME)", "GTL"],
            source_name="Provincial permit notice",
            source_url=_PROVINCIAL_NOTICE_URL,
            publication_date="2025-07-28",
            notes=(
                "Products described for the permitted installation; this is "
                "permit-scope evidence and not proof of present tank contents."
            ),
        ),
    )
    for source in laurenshaven_sources:
        repository.add_source(source)

    return repository
