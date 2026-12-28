# ARA petroleum facility registry

## Purpose and scope

This is an in-memory, evidence-management registry for candidate petroleum
storage facilities. Its initial research focus is Rotterdam and physical
diesel/gasoil supply research relevant to the ICE Low Sulphur Gasoil benchmark.
It does not access the network, fetch imagery, infer facility boundaries,
calculate inventories, or generate trading signals. The explicit
`build_initial_rotterdam_registry()` seed builder returns two candidate records
with source-specific evidence claims. Other leads below remain unseeded.

## Data model

`Facility` holds identity, names, region/port, operator and ownership, address,
optional coordinates and GeoJSON geometry, facility/product classifications,
published capacity, tank count, operating and verification status, evidence
IDs, and notes. Unknown facts remain null or empty. `CapacityScope` distinguishes
terminal, individual-tank, tank-farm, and connected-terminal-complex figures; a
capacity value requires both a unit and an explicit scope. Scope is never
inferred. Tank count is a separate field.

`FacilitySource` records one claim and its source: source and facility IDs, claim
type/value, source name/URL, publication date, access timestamp, confidence,
verification status, and notes. Evidence is append-only: conflicting claims
remain separate records and are never silently overwritten.
Nested geometry and claim data are deep-copied when records enter or leave the
repository, so caller mutations do not alter stored evidence or later exports.

The standard-library `FacilityRepository` is in-memory. Callers must explicitly
export JSON to persist registry state. It warns about likely duplicate names,
addresses, or similar names under a shared operator and port. It never merges
records automatically.

## Evidence and verification rules

Status values are `verified`, `candidate`, `unverified`, and `rejected`.
Product evidence is `confirmed`, `partial`, or `unverified`. Facility classes
are `refined_products`, `crude_oil`, `mixed_petroleum`, `chemicals`, and
`other`. Claim types are `operator`, `permit_applicant`, `location`, `geometry`, `product`,
`capacity`, `tank_count`, `operating_status`, and `ownership`. Permit
applicants are recorded separately from facility operators and owners; naming
an entity as a permit applicant does not establish it as either.

Every evidence record requires a syntactically valid HTTP(S) source URL. The
registry does not fetch or verify that URL. Unknown publication dates and access
timestamps remain null. Source provenance does not by itself establish the
claim as true: verification status must reflect actual review.

General petroleum handling is not proof of diesel/gasoil handling. Crude-only
facilities are not classified as refined-products terminals automatically.
Map or business-listing addresses are not verified satellite polygons.
Coordinates, geometry, capacity, and tank counts must come from appropriate
sources and must not be estimated into the registry.

GeoJSON geometry type and presence of its main coordinate member are checked
when a geometry is supplied. This is not coordinate-level, geometric, or
topological validation. `geometry_source` is required with supplied geometry;
geometry is not treated as verified unless its provenance/review supports that
status.

## Registry quality report

The quality report counts facilities by verification status and lists IDs with
missing coordinates, boundaries, verified product evidence, or verified
capacity sources. It also reports facilities marked `verified` without linked
verified evidence and facilities marked `confirmed` for product evidence without
a verified `product` claim. These are reported as inconsistencies; the registry
does not silently alter user-supplied statuses. A missing value is a research
gap, not an invitation to estimate it.

## Initial Rotterdam seed

`build_initial_rotterdam_registry()` creates a fresh repository containing the
two records below. The source claims and URLs in the seed request are recorded
as `verified` evidence at the claim level; both facilities remain `candidate`.
The builder makes no network requests and does not independently re-fetch the
pages. It does not invent access timestamps; those remain null where none were
provided. The only supplied publication date is the provincial notice date.

| Facility | Facility status | Source-backed facts recorded | Limits and unknowns |
|---|---|---|---|
| Service Terminal Rotterdam (`rotterdam_str`; alternative name `STR`) | Candidate | Official pages supplied for tank storage, contact, and company information support Gas Oil, Fuel Oil, Biofuels, the legal entity/address, and an overall 240,000 m3 storage figure. The capacity is recorded at `terminal` scope. | The 240,000 m3 figure covers terminal product operations and is not diesel-only capacity. Two tank parks are not a tank count. Coordinates, boundary, tank count, capacity as-of date, source publication dates, and access timestamps are unknown. |
| Vopak Terminal Laurenshaven (`rotterdam_vopak_laurenshaven`) | Candidate | Supplied Vopak pages support gasoil/diesel and middle-distillate handling, the terminal address, and Vopak Terminal Europoort as owner/operator; the terminal is described as directly connected to Europoort. | No coordinates, boundary, tank count, or reconciled current operating capacity is recorded. The provincial notice's 925,000 m3 is retained as a separate capacity claim for a permitted installation, not as the facility's reconciled capacity. The notice identifies Vopak Terminal Laurenshaven B.V. as applicant, distinct from the recorded operator. Connection/overlap and independent-facility treatment require further review. |

STR's 240,000 m3 source claim is explicitly multi-product and not diesel-only.
Laurenshaven's 925,000 m3 permit figure is not reconciled with current
operational capacity; no competing capacity claim is silently overwritten.
Neither figure should be used as an estimate of diesel inventory or tank-level
contents.

Other leads remain unseeded and unverified: Gulf Oil Benelux (exact Rotterdam
site and site-specific capacity/tank counts unresolved), Vopak Terminal
Europoort (diesel handling must not be assumed for every tank), and VTTI
Amsterdam (future ARA expansion candidate). Connected facilities and shared
operators require overlap and ownership review before being counted as
independent facilities. No coordinates, boundaries, or tank counts are seeded.
