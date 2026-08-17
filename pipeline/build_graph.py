"""Build the UK register-integrity graph as Turtle, emitted directly as text
(never via rdflib construction) and parse-verified afterwards.

Inputs: the specimen report TSVs produced by the finding scripts
        (reports/a_*.tsv, reports/b_*.tsv) and reports/findings_summary.json.
Output: data/graph.ttl (regenerable; not committed).

Every fact is a dated identifier assertion, a reconciliation observation, or
a register census. Entity URIs: ent:charity-<regno> for Charity Commission
records, ent:lei-<LEI> for GLEIF records.
"""
import csv, json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from uk_util import (classify_number, classify_invalid, PLACEHOLDERS,
                     CH_BULK_MAX_NUMERIC)

BASE = os.path.join(os.path.dirname(__file__), "..")
R = lambda name: os.path.join(BASE, "reports", name)

UK_NS = "https://gov.tesseract.academy/def/uk#"
SCH = "https://gov.tesseract.academy/def/uk/scheme#"
ENT = "https://gov.tesseract.academy/def/uk/entity#"

CC_DATE = "2026-08-17"
GLEIF_DATE = "2026-08-17"
CH_DATE = "2026-08-01"

FOREIGN_SCHEME = {
    "hmrc_charity_reference": "HMRCCharityReference",
    "mutuals_register": "MutualsRegisterNumber",
    "cio_register": "CIONumber",
    "ni_legacy_register": "NILegacyRegistrationNumber",
    "limited_partnership_register": "LimitedPartnershipNumber",
    "icvc_register": "ICVCNumber",
    "sea_cadet_unit": "SeaCadetUnitCode",
}


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def read_tsv(name):
    with open(R(name), newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def flatten(d, prefix=""):
    """Flatten nested dicts to dotted metric paths; integers only."""
    out = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten(v, key))
        elif isinstance(v, int) and not isinstance(v, bool):
            out[key] = v
    return out


def main():
    os.makedirs(os.path.join(BASE, "data"), exist_ok=True)
    out = open(os.path.join(BASE, "data", "graph.ttl"), "w")
    w = out.write
    w(f"@prefix uk: <{UK_NS}> .\n@prefix scheme: <{SCH}> .\n@prefix ent: <{ENT}> .\n")
    w("@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
      "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n\n")

    # Registers
    for rid, label, op, date in [
        ("companiesHouseBulk", "Companies House Free Company Data Product (live companies only)", "CompaniesHouse", CH_DATE),
        ("charityRegister", "Charity Commission register of charities (England and Wales)", "CharityCommission", CC_DATE),
        ("gleifGoldenCopy", "GLEIF LEI golden copy 2026-08-17 08:00", "GLEIF", GLEIF_DATE),
        ("pscSnapshot", "Companies House PSC snapshot (daily)", "CompaniesHouse", "2026-08-17"),
    ]:
        w(f'uk:{rid} a uk:Register ; rdfs:label "{esc(label)}" ; '
          f'uk:operatedBy uk:{op} ; uk:snapshotDate "{date}"^^xsd:date .\n')
    w('uk:CompaniesHouse a uk:RegisterOperator ; rdfs:label "Companies House" .\n')
    w('uk:CharityCommission a uk:RegisterOperator ; rdfs:label "Charity Commission for England and Wales" .\n')
    w('uk:GLEIF a uk:RegisterOperator ; rdfs:label "Global Legal Entity Identifier Foundation" .\n\n')

    counts = {"assertions": 0, "recons": 0, "census": 0}
    seen_entities = set()

    def entity(eid, label):
        if eid not in seen_entities:
            seen_entities.add(eid)
            w(f'ent:{eid} a uk:RegisteredEntity ; rdfs:label "{esc(label)}" .\n')

    def assertion(aid, types, register, eid, value, date, conformant,
                  reason=None, foreign=None, canonical=None, resolves=None,
                  placeholder=False, beyond=False, ent_status=None, reg_status=None):
        tl = ", ".join("uk:" + t for t in ["IdentifierAssertion"] + types)
        w(f"ent:{aid} a {tl} ;\n")
        w(f"    uk:assertedBy uk:{register} ;\n")
        w(f"    uk:aboutEntity ent:{eid} ;\n")
        w(f"    uk:inScheme scheme:CompanyNumber ;\n")
        w(f'    uk:identifierValue "{esc(value)}" ;\n')
        w(f'    uk:assertedOn "{date}"^^xsd:date ;\n')
        w(f"    uk:schemeConformant {'true' if conformant else 'false'}")
        if reason:
            w(f' ;\n    uk:nonConformanceReason "{reason}"')
        if foreign:
            w(f" ;\n    uk:foreignScheme scheme:{foreign}")
        if canonical:
            w(f' ;\n    uk:canonicalValue "{esc(canonical)}"')
        if resolves is not None:
            w(f" ;\n    uk:targetRegister uk:companiesHouseBulk")
            w(f" ;\n    uk:resolvesInTargetRegister {'true' if resolves else 'false'}")
        if placeholder:
            w(" ;\n    uk:placeholderValue true")
        if beyond:
            w(" ;\n    uk:beyondSnapshotRange true")
        if ent_status:
            w(f' ;\n    uk:gleifEntityStatus "{esc(ent_status)}"')
        if reg_status:
            w(f' ;\n    uk:gleifRegistrationStatus "{esc(reg_status)}"')
        w(" .\n")
        counts["assertions"] += 1

    def dangling_types(canonical):
        """Failure-mode typing for an unresolved conformant number."""
        types, placeholder, beyond = ["DanglingIdentifier"], False, False
        if canonical.startswith("BR"):
            types = ["SeriesOutOfScope"]
        elif canonical.isdigit() and int(canonical) > CH_BULK_MAX_NUMERIC:
            types, beyond = [], True
        if canonical in PLACEHOLDERS:
            types.append("PlaceholderIdentifier")
            placeholder = True
        return types, placeholder, beyond

    # ---- Finding A: Charity Commission -> Companies House ----
    for row in read_tsv("a_invalid_format.tsv"):
        reason, fscheme = classify_invalid(row["raw_company_number"])
        eid = f"charity-{row['charity_number']}"
        entity(eid, row["charity_name"])
        types = ["CrossSchemeIdentifier"] if reason == "cross_scheme" else ["FormatInvalidIdentifier"]
        assertion(f"a-cc-{row['charity_number']}", types, "charityRegister", eid,
                  row["raw_company_number"], CC_DATE, False, reason=reason,
                  foreign=FOREIGN_SCHEME.get(fscheme))

    for row in read_tsv("a_dangling.tsv"):
        eid = f"charity-{row['charity_number']}"
        entity(eid, row["charity_name"])
        types, placeholder, beyond = dangling_types(row["canonical"])
        assertion(f"a-cc-{row['charity_number']}", types, "charityRegister", eid,
                  row["raw_company_number"], CC_DATE, True,
                  canonical=row["canonical"], resolves=False,
                  placeholder=placeholder, beyond=beyond)

    for row in read_tsv("a_name_mismatch.tsv"):
        eid = f"charity-{row['charity_number']}"
        entity(eid, row["charity_name"])
        aid = f"a-cc-{row['charity_number']}"
        assertion(aid, [], "charityRegister", eid, row["company_number"],
                  CC_DATE, True, canonical=row["company_number"], resolves=True)
        w(f"ent:rec-cc-{row['charity_number']} a uk:NameDisagreement, uk:ReconciliationObservation ;\n")
        w(f"    uk:overAssertion ent:{aid} ;\n")
        w(f'    uk:sourceName "{esc(row["charity_name"])}" ;\n')
        w(f'    uk:targetName "{esc(row["ch_name"])}" ;\n')
        w(f'    uk:targetStatus "{esc(row["ch_status"])}" ;\n')
        w(f"    uk:agrees false ;\n")
        w(f'    uk:observedOn "{CC_DATE}"^^xsd:date .\n')
        counts["recons"] += 1

    # ---- Finding B: GLEIF golden copy -> Companies House ----
    for row in read_tsv("b_bad_registeredas.tsv"):
        reason, fscheme = classify_invalid(row["raw_registered_as"])
        eid = f"lei-{row['lei']}"
        entity(eid, row["legal_name"])
        types = ["CrossSchemeIdentifier"] if reason == "cross_scheme" else ["FormatInvalidIdentifier"]
        assertion(f"a-gleif-{row['lei']}", types, "gleifGoldenCopy", eid,
                  row["raw_registered_as"], GLEIF_DATE, False, reason=reason,
                  foreign=FOREIGN_SCHEME.get(fscheme),
                  reg_status=row["reg_status"])

    for row in read_tsv("b_dangling.tsv"):
        eid = f"lei-{row['lei']}"
        entity(eid, row["legal_name"])
        types, placeholder, beyond = dangling_types(row["canonical"])
        assertion(f"a-gleif-{row['lei']}", types, "gleifGoldenCopy", eid,
                  row["raw_registered_as"], GLEIF_DATE, True,
                  canonical=row["canonical"], resolves=False,
                  placeholder=placeholder, beyond=beyond,
                  ent_status=row["entity_status"], reg_status=row["reg_status"])

    for row in read_tsv("b_name_mismatch.tsv"):
        eid = f"lei-{row['lei']}"
        entity(eid, row["legal_name"])
        aid = f"a-gleif-{row['lei']}"
        assertion(aid, [], "gleifGoldenCopy", eid, row["company_number"],
                  GLEIF_DATE, True, canonical=row["company_number"],
                  resolves=True, reg_status=row["reg_status"])
        w(f"ent:rec-gleif-{row['lei']} a uk:NameDisagreement, uk:ReconciliationObservation ;\n")
        w(f"    uk:overAssertion ent:{aid} ;\n")
        w(f'    uk:sourceName "{esc(row["legal_name"])}" ;\n')
        w(f'    uk:targetName "{esc(row["ch_name"])}" ;\n')
        w(f"    uk:agrees false ;\n")
        w(f'    uk:observedOn "{GLEIF_DATE}"^^xsd:date .\n')
        counts["recons"] += 1

    # ---- Known-answer case ----
    summary = json.load(open(R("findings_summary.json")))
    ka = summary["known_answer"]
    entity("company-10459791", ka["ch_name"])
    w(f'ent:a-known-10459791 a uk:IdentifierAssertion, uk:KnownAnswerCase ;\n')
    w(f"    uk:assertedBy uk:companiesHouseBulk ;\n")
    w(f"    uk:aboutEntity ent:company-10459791 ;\n")
    w(f"    uk:inScheme scheme:CompanyNumber ;\n")
    w(f'    uk:identifierValue "{ka["company_number"]}" ;\n')
    w(f'    uk:assertedOn "{CH_DATE}"^^xsd:date ;\n')
    w(f"    uk:schemeConformant true ;\n")
    w(f'    uk:canonicalValue "{ka["company_number"]}" ;\n')
    w(f"    uk:targetRegister uk:companiesHouseBulk ;\n")
    w(f"    uk:resolvesInTargetRegister true ;\n")
    w(f'    uk:expectedName "{esc(ka["ch_name"])}" ;\n')
    w(f'    uk:expectedStatus "{esc(ka["ch_status"])}" .\n')
    counts["assertions"] += 1

    # ---- Register censuses: every pinned aggregate, queryable ----
    for metric, value in sorted(flatten(summary).items()):
        cid = "census-" + metric.replace(".", "-").replace(" ", "-")
        # metric path segments can contain characters illegal in local names
        cid = "".join(c if c.isalnum() or c == "-" else "x" for c in cid)
        w(f'ent:{cid} a uk:RegisterCensus ; uk:censusMetric "{esc(metric)}" ; '
          f"uk:censusValue {value} .\n")
        counts["census"] += 1

    out.close()
    print("assertions:", counts["assertions"], "recons:", counts["recons"],
          "census:", counts["census"], "entities:", len(seen_entities))


if __name__ == "__main__":
    main()
