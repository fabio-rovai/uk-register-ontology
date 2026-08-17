# Source Verification Log

All sources were verified hands-on on 2026-08-17 (dates ISO 8601, YYYY-MM-DD). Every claim below reflects an actual request made from this machine on that date.

| # | Source | URL | Auth | Licence | Status |
|---|--------|-----|------|---------|--------|
| 1a | Companies House Free Company Data Product (monthly snapshot of live companies) | http://download.companieshouse.gov.uk/en_output.html | None (keyless) | Companies House bulk data terms; free to use, no OGL statement on page, treated as open CH data | WORKING. Downloaded BasicCompanyDataAsOneFile-2026-08-01.zip (493,049,031 bytes zip, 2,803,365,091 bytes CSV, 5,695,468 lines including header, 5,695,465 usable company rows plus 1 malformed short row plus footer). HTTP range resume works (curl -C -). |
| 1b | Companies House PSC snapshot (daily) | http://download.companieshouse.gov.uk/en_pscdata.html | None (keyless) | Same as above | WORKING. Downloaded persons-with-significant-control-snapshot-2026-08-17.zip (2,195,172,001 bytes zip, 12,942,602,722 bytes JSON-lines file). Also available as 32 part files. |
| 2 | Charity Commission full register download | https://register-of-charities.charitycommission.gov.uk/en/register/full-register-download | None (keyless) | OGL v3 (stated on the register site) | WORKING. Files are Azure blob URLs of the form https://ccewuksprdoneregsadata1.blob.core.windows.net/data/txt/publicextract.<table>.zip (also /json/). Downloaded publicextract.charity.zip (42 MB, extract dated 2026-08-17 00:00:00) and publicextract.charity_other_regulators.zip. The registered company number of charitable companies lives in the MAIN charity table, column 24 charity_company_registration_number (31,612 Registered charities carry one). charity_other_regulators does NOT carry company numbers; it lists regulator names only (Ofsted, CQC, FCA, Homes England, etc.). |
| 3 | HMLR Overseas Companies (OCOD) and UK Companies (CCOD) datasets | https://use-land-property-data.service.gov.uk/datasets/ocod | Account registration REQUIRED; anonymous request 302-redirects to sign-in with no body served | Bespoke NON-OGL licence (HMLR data licence; restricts commercial re-use and redistribution) | LICENCE-GATED, NOT DOWNLOADED, per instruction. What a licensed run would measure: every OCOD/CCOD title carries a proprietor company registration number field as free text; a licensed run would join those against the CH bulk file and GLEIF, producing dangling-number and name-mismatch rates for land-title proprietors, the same shape as Findings A and B. |
| 4 | FCA Financial Services Register API | https://register.fca.org.uk/Developer/s/ | Free API key + email header required. Anonymous test GET https://register.fca.org.uk/services/V0.1/Firm/122702 returned HTTP 403 {"Success":"false", "Sorry, this page is not available. Missing Headers."} | FCA register terms | BLOCKED. No key available on this machine (no env vars, no stored credentials). Not scraped, per instruction. A keyed run would measure: firms' Companies House numbers held by the FCA register vs the CH bulk file, and the FCA firm reference numbers cited by the Charity Commission other_regulators table (1,652 charities list the FCA as a regulator). |
| 5a | GLEIF golden copy publishes API | https://goldencopy.gleif.org/api/v2/golden-copies/publishes | None (keyless) | CC0 | WORKING. Latest lei2 publish 2026-08-17 08:00:00, 3,403,856 records. CSV zip 499,198,036 bytes at https://goldencopy.gleif.org/storage/golden-copy-files/2026/08/17/1264880/20260817-0800-gleif-goldencopy-lei2-golden-copy.csv.zip (4,938,485,793 bytes unzipped, cdf_version LEI_3.1). No HTTP range resume; harvester loops full re-download until unzip -tq passes (succeeded first attempt). |
| 5b | GLEIF registration authorities API | https://api.gleif.org/api/v1/registration-authorities | None (keyless) | CC0 | WORKING. UK Companies House RA codes verified: RA000585, RA000586, RA000587 (all resolve to www.companieshouse.gov.uk; the API record's jurisdiction fields are null, so identification is by website attribute). RA000375 is Companies House GIBRALTAR (www.companieshouse.gi), excluded. Other UK RAs seen: RA000588 Mutuals Public Register, RA000589 Charity Commission, RA000590 Scottish Charity Register (OSCR), RA000592 Financial Services Register, RA000591 The Pensions Regulator. |

## Snapshot dates used in all findings

- Companies House bulk: 2026-08-01 (monthly product).
- Companies House PSC snapshot: 2026-08-17 (daily product).
- Charity Commission extract: 2026-08-17.
- GLEIF golden copy: 2026-08-17 08:00 UTC.

The 16-day skew between the CH bulk (2026-08-01) and the two 2026-08-17 sources is quantified where it matters (Finding B decomposition: companies incorporated after 2026-08-01 appear dangling).

## Parsing traps found hands-on

- The Charity Commission txt extract is UNQUOTED tab-delimited. 172 charity names contain literal double quote characters. Python csv with default quoting silently merges records and loses 234 charitable companies; csv.QUOTE_NONE is mandatory. This was caught because the two independent computations of Finding A disagreed before the fix.
- The CH bulk CSV header has leading spaces on some column names (" CompanyNumber"); strip before indexing.
- The CH bulk CSV contains 1 malformed short row (fewer fields than the header), skipped and logged.
- csv.field_size_limit(10_000_000) is required for the large files.
- The CH bulk DissolutionDate column is empty on every row; the free product contains live companies only, no dissolved records. Absence from it therefore means missing OR dissolved, never provably nonexistent.
