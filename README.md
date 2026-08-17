# An open ontology for UK public registers, tested against Companies House, the Charity Commission and the Global LEI System

An open OWL 2 + SKOS + SHACL model for register integrity in UK entity
identification, tested against the entire public record: the Companies House
bulk file (5,695,465 live companies, 2026-08-01), the Charity Commission
register (2026-08-17), the GLEIF LEI golden copy (3,403,856 records,
2026-08-17), and the Companies House PSC snapshot (14,923,476 records,
2026-08-17).

## The finding in one sentence

From 18 November 2026 the Economic Crime and Corporate Transparency Act
forces verification of who runs a company, but the identifiers that link the
charity register, the LEI system, and Companies House are checked by no one:
1,268 Registered charitable companies point at company numbers absent from
the live register, 1,082 disagree with Companies House about their own
company's name, and 36 live issued LEIs reference companies that are not on
the live register.

Headline numbers (all reproducible from `pipeline/`, all dual-computed by two
independent implementations that agree exactly):

- 1,268 of 31,612 Registered charitable companies (4.01%) cite a company
  number that resolves to nothing on the live register of 5,695,465
  companies. The free Companies House product contains live companies only,
  so absent means the number is wrong OR the company has dissolved while the
  charity remains Registered. Both readings are register-boundary failures,
  but the split between them cannot be computed from open bulk data.
- 18 charities give the placeholder 00000000, 9 give 01234567, and 5 give
  12345678 as their registered company number. All pass the 8-digit format
  rule; only referential checking catches them.
- 17 charitable companies publish identifiers from other schemes entirely in
  the company-number field: HMRC charity tax references, a mutuals register
  number, CIO register codes, a Sea Cadet unit code.
- 1,082 of 30,327 joined charitable companies (3.57%) carry a name that
  disagrees with Companies House after conservative normalisation, and 662
  are in a distress state at Companies House (410 proposal to strike off,
  223 in liquidation, 25 in administration, 4 other) while the charity
  remains Registered.
- Of 117,324 GLEIF records naming UK Companies House as registration
  authority, 16,627 cite numbers absent from the live file. Most are RETIRED
  or LAPSED LEIs of dissolved companies, which is the system working as
  designed. The candidate defect set is the 127 that are entity ACTIVE with
  registration ISSUED: 82 cite BR branch numbers the free bulk product
  excludes by design, 9 are post-snapshot incorporations, and 36 are
  format-valid, in-range numbers that simply do not resolve.
- 2,666 GLEIF records disagree with Companies House about the company's
  name, including stale post-rename records on ISSUED LEIs that annual
  renewal did not catch. One in three UK LEIs has lapsed certification
  (38,544 of 117,324).
- Companies House's own bulk file contains 5,912 live companies whose
  numbers violate the register's documented format, and its PSC snapshot
  spells its own enum value wrong in production:
  `no-individual-or-entity-with-signficant-control`, in 621,705 records. Any
  consumer who validates against the correctly spelled string silently
  matches nothing.

Full numbers, method, specimens, and the honest not-obtained list:
[reports/FINDINGS.md](reports/FINDINGS.md).

## Why an ontology

Because every one of these defects is invisible to schema validation on any
single register and only becomes computable when identity is modelled as
what it actually is in the public record: a dated claim by a named register.
The ontology reifies each published value as an `IdentifierAssertion` with
`schemeConformant`, `nonConformanceReason`, `resolvesInTargetRegister`, and
`placeholderValue` facets, and types each observed failure mode:
`DanglingIdentifier`, `FormatInvalidIdentifier`, `PlaceholderIdentifier`,
`CrossSchemeIdentifier`, `SeriesOutOfScope`, and `NameDisagreement` as a
first-class reconciliation result.

The SKOS scheme registry (`ontology/schemes.ttl`) declares each identifier
scheme's shapes and canonicalisation as data, including the schemes whose
values were found sitting in the company-number slot, and the GLEIF
registration-authority codes with their Gibraltar false friend RA000375. The
SHACL layers turn each defect class into one shape, so the validation report
is the findings table.

## Layout

```
ontology/   OWL core + SKOS scheme registry
shacl/      layer1 structural, layer2 syntactic, layer3 cross-register
pipeline/   harvest + finding scripts (both methods) + graph build + governance gate
queries/    verified SPARQL queries (q1-q6)
reports/    FINDINGS.md, committed aggregate summaries, small specimen lists
docs/       SOURCES.md access and licence log
tests/      offline unit tests (known-answer identifiers, parsing traps)
```

Bulk register data is never committed; `pipeline/harvest.sh` regenerates
everything (roughly 25 GB, all keyless downloads). The graph is emitted
directly as Turtle text from the specimen reports and parse-verified, then
gated by `pipeline/governance_report.py`, which recomputes every headline
set-based from the reports and via SPARQL/SHACL over the graph, compares
both against the pinned aggregates, and exits non-zero on any disagreement.
SHACL SPARQL shapes are executed as single-pass queries over the data graph,
never per focus node.

## Verification protocol

Every headline number was computed by two independent implementations with
different parsers and engines (python csv vs awk/sort/join for Finding A,
python csv streaming vs pandas for Finding B, grep surface scan vs full JSON
parse for Finding C), and the numbers agreed exactly after one genuine bug
was found and fixed: python csv default quoting silently dropped 234
charitable companies because the Charity Commission TSV is unquoted and 172
charity names contain literal double quotes. The known-answer case asserted
before any number is computed is company 10459791, KAMPAKIS AND CO. LTD,
status Active in the 2026-08-01 bulk file.

## What was not measured, and why

The FCA register requires a free API key that was not available, and nothing
was scraped. The HMLR OCOD and CCOD land-title datasets sit behind a bespoke
non-OGL licence and were not downloaded. The missing-versus-dissolved split
inside every dangling count is not computable from the free Companies House
product, which excludes dissolved companies. Details in
[docs/SOURCES.md](docs/SOURCES.md).

## Licence

Code MIT; ontology and documentation CC BY 4.0. Companies House bulk data is
published under the Companies House bulk data terms, the Charity Commission
register under OGL v3, and GLEIF data under CC0.

## Contact

Built by [Fabio Rovai](https://gov.tesseract.academy) (Kampakis and Co Ltd,
t/a The Tesseract Academy). If your register, charity, or reporting pipeline
embeds identifiers you do not control and you want the same audit run
against it, write to fabio@thetesseractacademy.com with the register name; a
scoped diagnostic of one register boundary is a one-week engagement.
