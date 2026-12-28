# ARA petroleum facility registry

## Purpose and scope

This is an in-memory, evidence-management registry for candidate petroleum
storage facilities. Its initial research focus is Rotterdam and physical
diesel/gasoil supply research relevant to the ICE Low Sulphur Gasoil benchmark.
It does not access the network, fetch imagery, infer facility boundaries,
calculate inventories, or generate trading signals. The registry currently
ships without pre-populated facility records; candidate information below is
the status of supplied leads, not verified registry data.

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
`other`. Claim types are `operator`, `location`, `geometry`, `product`,
`capacity`, `tank_count`, `operating_status`, and `ownership`.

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

## Supplied initial candidate leads

No live requests were made while creating this module. The leads below are not
seeded as verified facility records. Given URLs are references to inspect in a
future sourced research session; supplied descriptions remain unverified until
the source content is reviewed and recorded with its publication/access dates.

| Candidate | Current status | Supplied lead | Important unknowns |
|---|---|---|---|
| Service Terminal Rotterdam | Candidate; claims unverified | Brief identifies Botlek, two tank parks, 240,000 cbm and Gas Oil/Fuel Oil/Biofuels; [official tank-storage page](https://serviceterminal.com/tank-storage) supplied | Exact applicable capacity scope/date, facility coordinates/boundary, tank count, source publication date, and independently confirmed products |
| Vopak Terminal Laurenshaven | Candidate; claims unverified | Brief identifies gasoil/diesel and middle-distillate specialization and connection to Vopak Europoort; [official terminal page](https://www.vopak.com/terminals/vopak-terminal-laurenshaven-rotterdam?language_content_entity=en) supplied | Coordinates/boundary, capacity/tank count, source publication date, and connection/overlap/ownership implications |
| Gulf Oil Benelux | Candidate only; exact Rotterdam site unverified | [Gulf Oil Benelux site](https://gulfoilterminal.com/) supplied | Exact site identity, whether capacity/tank counts apply to that site or a wider operation, products, coordinates, source publication date |
| Vopak Terminal Europoort | Candidate; broad petroleum lead unverified | [Official terminal page](https://www.vopak.com/terminals/vopak-terminal-europoort-rotterdam) supplied | Product-by-terminal/tank evidence (diesel must not be assumed), coordinates/boundary, capacity/tank count, date |
| VTTI Amsterdam | Future ARA candidate; unverified | No source URL was supplied | Suitable official source, diesel/gasoil product evidence, exact facility identity, coordinates/boundary, capacity/tank count |

No coordinates, boundaries, tank counts, or unverified capacity values are
loaded into registry records. Connected terminals and common operators require
overlap and ownership review before they are treated as independent facilities.
