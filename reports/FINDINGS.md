# Candidate Findings: UK Register Assurance Groundwork

All numbers computed 2026-08-17 from the snapshots listed in docs/SOURCES.md (CH bulk 2026-08-01, all other sources 2026-08-17). Every headline number was computed by two independent implementations; both values are stated. Thesis under test: assurance stops at the register boundary. Each register assures its own records, and nothing checks conformance when register A embeds register B's identifiers.

## Verification protocol

- Method pairs use different parsers and engines (python csv module vs awk/sort/join for Finding A; python csv streaming vs pandas C parser for Finding B; grep surface scan vs full JSON parse for Finding C; grep vs python regex census for the CH-internal check).
- Known-answer case: Kampakis and Co Ltd, company number 10459791, must resolve in the CH index to name KAMPAKIS AND CO. LTD with status Active. Asserted programmatically at the top of both join scripts, and used as a normaliser test (KAMPAKIS AND CO. LTD normalises to KAMPAKIS AND CO).
- The dual computation caught one real bug before any number was trusted: python csv default quoting silently merged records of the unquoted Charity Commission TSV (172 charity names contain literal double quotes) and dropped 234 charitable companies. Fixed with csv.QUOTE_NONE; the two methods then agreed exactly on every figure.

## Finding A. Charity Commission to Companies House (headline, fully keyless)

Population: charities with charity_registration_status = Registered in the 2026-08-17 extract whose charity_company_registration_number is non-empty.

| Metric | Method 1 (python join) | Method 2 (awk/sort/join) | Agreement |
|---|---|---|---|
| Charitable companies with a company number | 31,612 | 31,612 | EXACT |
| Format census: valid 8-digit | 31,367 | 31,367 | EXACT |
| Format census: valid 2-letter prefix + 6 digits | 228 | 228 | EXACT |
| Format census: invalid | 17 | 17 | EXACT |
| Dangling: number absent from CH live file | 1,268 (4.01%) | 1,268 | EXACT |
| Joined to a live company | 30,327 | 30,327 | EXACT |
| Name mismatch after conservative normalisation | 1,082 (3.57% of joined) | 1,082 | EXACT |
| Name agreement | 29,245 | 29,245 | EXACT |

Honesty caveat, stated plainly: the free Companies House product contains live companies only (its DissolutionDate column is empty on all 5,695,465 rows, and no Dissolved status appears). "Absent from the CH live file" therefore means the company number is either wrong OR the company has dissolved while the charity remains Registered. Both readings are register-boundary failures (a Registered charity citing a dissolved corporate shell is itself a finding), but the split between the two cannot be computed from open bulk data. What CAN be stated exactly: 1,268 of 31,612 Registered charitable companies (4.01%) cite a company number that resolves to nothing on the live register of 5,695,465 companies.

Sub-findings inside the dangling set:

- 18 charities give the placeholder 00000000, 9 give 01234567, and 5 give 12345678 as their registered company number. All pass the 8-digit format rule. Specimen: charity 217602 SOUTH CROXTON VILLAGE HALL, company number 00000000.
- Specimen dangling rows: charity 211570 SPORT HORSE BREEDING OF GREAT BRITAIN cites 00221470; charity 214020 THE W R V S TRUST cites 00522824; charity 212735 THE FOOD EDUCATION SOCIETY cites 00156201. None of these numbers exist on the live register.

The 17 format-invalid values are identifiers from OTHER schemes sitting in the company-number field: HMRC charity tax references (XN89306 at charity 238015, XR38029 at charity 1077449 THE DAKHLEH TRUST, XT17973, XT12514), a mutuals register number (IP24891R at charity 302420), CIO-scheme codes (CE00020, CE00571, CE00683, CEO10917, CEO11932, CEO13168), a Sea Cadet unit code (MSSC298), and a malformed royal charter number (RC00834, 7 characters where the register form is RC followed by 6 digits). Full list in reports/a_invalid_format.tsv.

Name mismatches are real divergences, not normaliser noise. Specimens: charity 200124 ABINGER CONSOLIDATED CHARITIES cites company 01648018, which Companies House names ABINGER HAMMER VILLAGE SCHOOL TRUST; charity 200359 MEATH EPILEPSY CHARITY cites 05822835, named THE MEATH TRUSTEE COMPANY LIMITED at CH; charity 200264 LINGFIELD UNITED CHARITIES cites 08296570, named LINGFIELD UNITED TRUST at CH. Full list in reports/a_name_mismatch.tsv.

Additional slice: of the 30,327 joined companies, 662 are in some distress state at CH while the charity remains Registered (410 Active - Proposal to Strike off, 223 Liquidation, 25 In Administration, 4 other insolvency states).

## Finding B. GLEIF golden copy to Companies House

Population: golden-copy records (3,403,856 total) whose Entity.RegistrationAuthority.RegistrationAuthorityID is a UK Companies House code (RA000585, RA000586, RA000587; verified against the GLEIF registration-authorities API; Gibraltar's RA000375 excluded).

| Metric | Method 1 (python csv streaming) | Method 2 (pandas C parser) | Agreement |
|---|---|---|---|
| GLEIF records with a UK CH RA code | 117,324 | 117,324 | EXACT |
| registeredAs invalid format (junk) | 34 | 34 | EXACT |
| registeredAs needing zero-padding | 35 | 35 (inside canon logic) | EXACT |
| Dangling against CH live file | 16,627 | 16,627 | EXACT |
| Dangling with entity ACTIVE and registration ISSUED | 127 | 127 | EXACT |
| Matched, name agrees | 97,997 | 97,997 | EXACT |
| Matched, NAME MISMATCH | 2,666 (2.65% of joined) | 2,666 | EXACT |

GB LEI registration status distribution (both methods, exact agreement): ISSUED 61,832 (52.70%), LAPSED 38,544 (32.85%), RETIRED 16,742 (14.27%), DUPLICATE 167, PENDING_TRANSFER 19, ANNULLED 13, PENDING_ARCHIVAL 7. One in three UK LEIs has lapsed certification.

Format census of registeredAs: 103,276 valid 8-digit, 13,979 valid prefix form, 35 valid only after restoring stripped leading zeros, 34 junk. Junk specimens: ORBIT HOUSING ASSOCIATION LIMITED (LEI 21380032X55Y917K9J52, status ISSUED) records mutuals number IP27802R as its Companies House number; W. & C. SCOTT, LIMITED records R0000760; ALEX.DICKSON & SONS,LIMITED records R0000019. These are Northern Ireland legacy and mutuals identifiers in a slot declared to be a Companies House company number.

The 16,627 dangling records are decomposed honestly. Most are RETIRED or LAPSED LEIs of dissolved companies, which is the system working as designed. The candidate defect set is the 127 records that are entity ACTIVE with registration ISSUED yet cite a number absent from the live register. Decomposition of the 127:

- 82 are BR-prefixed UK establishment (branch) numbers, a Companies House series that the free bulk product does not include by design (specimens: CHUBB EUROPEAN GROUP SE - UK BRANCH cites BR023093; HABIB BANK A.G. ZURICH cites BR011218). Not provably wrong from open data, but unverifiable at the open register boundary, which is itself the thesis.
- 9 are numeric numbers above 17375000, the highest number in the 2026-08-01 bulk file, and are therefore almost certainly companies incorporated in the 16-day window between snapshots (specimen: ATLAS FUNDING 2026-2 PLC, 17384641). Timing skew, not error.
- 36 are format-valid, in-range numbers that simply do not resolve: 31 plain numeric plus 2 OC, 2 IC, 1 SC. Specimens: MENHADEN RESOURCE EFFICIENCY PLC (LEI 2138004NTCUZTHFWXS17, ISSUED) cites 09242421; WEBB TRADERS UK LTD cites 10777356; CAMBERLEY STATIONERS AND ART GALLERIES LIMITED cites 00686178. These are live, currently certified LEIs pointing at companies that are not on the live register.

Name mismatches (2,666) include stale post-rename records on ISSUED LEIs: ALBION CAPITAL GROUP LLP (OC341254) is now ALBIONVC LLP at CH; ESSENSYS PLC (11780413) is now ESSENSYS GROUP LIMITED; RIVER GLOBAL SERVICES LIMITED (10062241) is now LIONTRUST SERVICES LIMITED; DRIVE DEVILBISS HEALTHCARE LIMITED (04301005) is now DRIVE MEDICAL LIMITED. The LEI annual renewal did not catch the divergence. Full list in reports/b_name_mismatch.tsv.

## Finding C. Companies House internal

C1. Format anomalies inside the register's own bulk file. Of 5,695,465 company numbers, 5,912 (0.104%) violate the canonical format (8 digits, or 2 letters + 6 digits). Method 1 (grep -vE): 5,912. Method 2 (python regex shape census): 5,912. EXACT agreement. Shape census: 5,243 of shape AA99999A (e.g. IP10067R, industrial and provident legacy), 528 of shape AA9999AA (e.g. RS0001FI), 93 of shape A9999999 (e.g. R0000019), 40 of shape AA999AAA (e.g. SP015CUS), and 8 stranger shapes including SP3COLLS, IPIP2960 and IPIP316C. The register's own identifier scheme is not internally uniform, so any downstream format validator that implements only the documented shapes will reject 5,912 genuine live companies. Additionally, 1 row of the bulk CSV is malformed (fewer fields than the header) and was skipped.

C2. PSC statements baseline. The snapshot self-reports (kind totals#persons-of-significant-control-snapshot, generated_at 2026-08-17T06:03:26Z): 14,923,476 PSC records, 917,528 statements, 108 exemptions.

| Metric | Method 1 (grep scan) | Method 2 (full JSON parse) | Agreement |
|---|---|---|---|
| Statement records | 917,528 (also equals the snapshot's own totals record, a third independent value) | 917,528 | EXACT |
| Statements of type no-individual-or-entity-with-signficant-control | 621,705 | 621,705 | EXACT |
| Same, partnership variant | 2,525 | 2,525 | EXACT |
| Distinct companies carrying a no-individual statement | 617,557 (grep company_number extraction, sort -u) | 617,557 | EXACT |
| Distinct company numbers in whole snapshot | not computed by grep | 10,848,462 | single-method |
| Snapshot lines parsed (method 2 only) | not computed by grep | 15,841,113 lines, 0 unparseable | single-method |

The kind counts sum to 14,923,476, exactly the snapshot's self-reported persons_of_significant_control_count, and the JSON parse reproduces every grep kind count exactly.

The Companies House enum value really is misspelled: no-individual-or-entity-with-signficant-control (missing the second i in significant) is the literal production value, in 621,705 records. Any consumer who validates against the correctly spelled string silently matches nothing.

Re-measurable baseline: 617,557 distinct companies in the 2026-08-17 snapshot assert that no individual or entity with significant control exists. The snapshot retains records for companies that are no longer on the live register (10,848,462 distinct company numbers vs 5,695,465 live companies), so two rates are stated honestly: 5.69% of all companies ever present in the snapshot (617,557 of 10,848,462), and 6.07% of currently live companies (345,627 of the 617,557 resolve on the 2026-08-01 live register; 345,627 of 5,695,465 = 6.07%). The remaining 271,930 no-PSC declarants are not on the live register. Comparison with Open Ownership's published figure of roughly 20%: that figure counts companies without a named beneficial owner on a broader basis (including unidentified-PSC and unfiled cases) and was computed on an earlier snapshot, so it is NOT the same metric; our 6.07% is the narrow, explicit no-PSC-exists declaration rate among live companies, re-measurable monthly from the same keyless products.

Dual-computation lesson preserved: the grep scan also surfaced about 130 hits of the form "statement":"/company/..." which are NOT statement enum values; they are links.statement URL keys inside super-secure and exemption records. The full JSON parse disambiguates them. Surface scans over 12.9 GB of JSON lie in small ways.

## Finding D. Known-answer case

KAMPAKIS AND CO. LTD, company number 10459791, appears in the 2026-08-01 bulk file with status Active, incorporated 02/11/2016 (CH's own date format is DD/MM/YYYY, i.e. 2016-11-02). Both join pipelines assert this row before computing anything, and the name normaliser is unit-tested on it (KAMPAKIS AND CO. LTD and KAMPAKIS AND CO LIMITED normalise identically to KAMPAKIS AND CO).

## What was not measured, and why

- FCA register joins: BLOCKED, no API key on this machine; the API refuses anonymous requests with HTTP 403. Not scraped.
- HMLR OCOD/CCOD land-title proprietor numbers: licence-gated (bespoke non-OGL licence, registration required); not downloaded. A licensed run would compute the same dangling and name-mismatch metrics for land-title proprietor company numbers.
- The missing-vs-dissolved split inside every dangling count: not computable from the free CH product, which excludes dissolved companies. The CH Streaming/REST API or the paid products would resolve it.
