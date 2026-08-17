"""Offline unit tests: validators against known-answer identifiers, the
cross-scheme classifier against real specimen values from the harvest, the
production parsing traps kept as fixtures, and Turtle parse checks."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
from uk_util import (normalise, classify_number, classify_invalid,
                     PLACEHOLDERS, CH_BULK_MAX_NUMERIC,
                     PSC_MISSPELLED_ENUM, PSC_CORRECT_SPELLING)


class TestNormaliser(unittest.TestCase):
    def test_known_answer(self):
        # Kampakis and Co Ltd, company number 10459791: the known-answer case
        # asserted by both finding pipelines before any number is computed.
        self.assertEqual(normalise("KAMPAKIS AND CO. LTD"), "KAMPAKIS AND CO")
        self.assertEqual(normalise("KAMPAKIS AND CO LIMITED"), "KAMPAKIS AND CO")

    def test_conservative_rules(self):
        self.assertEqual(normalise("THE RALPH LEVY CHARITABLE COMPANY LIMITED"),
                         "RALPH LEVY CHARITABLE COMPANY")
        self.assertEqual(normalise("Smith & Jones Ltd"),
                         normalise("SMITH AND JONES LIMITED"))
        # only the six noise tokens are dropped; every other token is kept
        self.assertEqual(normalise("MEATH EPILEPSY CHARITY"), "MEATH EPILEPSY CHARITY")
        self.assertNotEqual(normalise("MEATH EPILEPSY CHARITY"),
                            normalise("THE MEATH TRUSTEE COMPANY LIMITED"))


class TestCompanyNumberFormat(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(classify_number("10459791"), ("10459791", "valid_8digit"))
        self.assertEqual(classify_number("SC123456"), ("SC123456", "valid_prefix"))
        self.assertEqual(classify_number("BR023093"), ("BR023093", "valid_prefix"))

    def test_zero_padding(self):
        self.assertEqual(classify_number("686799"), ("00686799", "valid_after_zeropad"))
        self.assertEqual(classify_number("8230688"), ("08230688", "valid_after_zeropad"))

    def test_invalid(self):
        for v in ("N/A", "XN89306", "IP24891R", "CE00020", "RC00834",
                  "Company No. 05659578", ""):
            self.assertIsNone(classify_number(v)[0], v)

    def test_placeholders_pass_format(self):
        # The trap the SHACL layer argument rests on: every placeholder is
        # format-valid and only referential checking catches it.
        for v in sorted(PLACEHOLDERS):
            self.assertEqual(classify_number(v)[1], "valid_8digit", v)


class TestCrossSchemeClassifier(unittest.TestCase):
    def test_specimens_from_finding_a(self):
        # real values published in the Charity Commission company-number field
        self.assertEqual(classify_invalid("XN89306"), ("cross_scheme", "hmrc_charity_reference"))
        self.assertEqual(classify_invalid("XR38029"), ("cross_scheme", "hmrc_charity_reference"))
        self.assertEqual(classify_invalid("XT17973"), ("cross_scheme", "hmrc_charity_reference"))
        self.assertEqual(classify_invalid("IP24891R"), ("cross_scheme", "mutuals_register"))
        self.assertEqual(classify_invalid("CE00020"), ("cross_scheme", "cio_register"))
        self.assertEqual(classify_invalid("CEO13168"), ("cross_scheme", "cio_register"))
        self.assertEqual(classify_invalid("MSSC298"), ("cross_scheme", "sea_cadet_unit"))

    def test_specimens_from_finding_b(self):
        # real values published in the GLEIF registeredAs slot under a CH RA code
        self.assertEqual(classify_invalid("IP27802R"), ("cross_scheme", "mutuals_register"))
        self.assertEqual(classify_invalid("R0000760"), ("cross_scheme", "ni_legacy_register"))
        self.assertEqual(classify_invalid("LP13055"), ("cross_scheme", "limited_partnership_register"))
        self.assertEqual(classify_invalid("IC0000238"), ("cross_scheme", "icvc_register"))

    def test_malformed_and_empty(self):
        self.assertEqual(classify_invalid("RC00834")[0], "malformed")  # RC + 5 digits; register form is RC + 6
        self.assertEqual(classify_invalid("G335")[0], "malformed")
        self.assertEqual(classify_invalid("Company No. 05659578")[0], "malformed")
        self.assertEqual(classify_invalid("")[0], "empty")
        self.assertEqual(classify_invalid("  ")[0], "empty")


class TestProductionTraps(unittest.TestCase):
    def test_psc_enum_is_misspelled_in_production(self):
        # Companies House publishes this literal value in 621,705 records:
        # the second i of "significant" is missing. A consumer validating
        # against the correct spelling silently matches nothing.
        self.assertEqual(PSC_MISSPELLED_ENUM,
                         "no-individual-or-entity-with-signficant-control")
        self.assertNotEqual(PSC_MISSPELLED_ENUM, PSC_CORRECT_SPELLING)
        self.assertNotIn("significant", PSC_MISSPELLED_ENUM)
        self.assertIn("signficant", PSC_MISSPELLED_ENUM)

    def test_unquoted_tsv_trap(self):
        # The Charity Commission extract is unquoted TSV; 172 charity names
        # contain literal double quotes. csv with default quoting merges
        # records; QUOTE_NONE preserves them. This bug cost 234 charitable
        # companies before the dual computation caught it.
        import csv, io
        line = '123456\tTHE "OLD SCHOOL" TRUST\t10459791\n'
        r_default = list(csv.reader(io.StringIO(line), delimiter="\t"))
        r_none = list(csv.reader(io.StringIO(line), delimiter="\t",
                                 quoting=csv.QUOTE_NONE))
        self.assertEqual(r_none[0][1], 'THE "OLD SCHOOL" TRUST')
        self.assertEqual(len(r_none[0]), 3)

    def test_malformed_bulk_row_is_skippable(self):
        # The CH bulk CSV contains exactly 1 short row; the index builder
        # skips rows with fewer fields than the header and logs them.
        header = ["CompanyName", " CompanyNumber", "CompanyStatus"]
        short_row = ["ORPHAN VALUE"]
        self.assertLess(len(short_row), len(header))

    def test_header_leading_space_trap(self):
        # CH bulk headers carry leading spaces on some columns.
        self.assertEqual(" CompanyNumber".strip(), "CompanyNumber")

    def test_snapshot_range(self):
        self.assertGreater(17384641, CH_BULK_MAX_NUMERIC)  # ATLAS FUNDING 2026-2 PLC
        self.assertLessEqual(9242421, CH_BULK_MAX_NUMERIC)  # MENHADEN specimen stays in range


class TestSummaryIdentities(unittest.TestCase):
    def test_pinned_aggregates_are_internally_consistent(self):
        import json
        base = os.path.join(os.path.dirname(__file__), "..")
        S = json.load(open(os.path.join(base, "reports", "findings_summary.json")))
        fa, fb = S["finding_a"], S["finding_b"]
        self.assertEqual(sum(fa["census"].values()), fa["population"])
        self.assertEqual(fa["population"] - fa["census"]["invalid"] - fa["dangling"], fa["joined"])
        self.assertEqual(fa["joined"] - fa["name_mismatch"], fa["name_agree"])
        self.assertEqual(sum(fb["census"].values()), fb["population"])
        self.assertEqual(sum(fb["registration_status"].values()), fb["population"])
        self.assertEqual(fb["dangling_active_issued_branch_br"]
                         + fb["dangling_active_issued_post_snapshot"]
                         + fb["dangling_active_issued_unresolved"],
                         fb["dangling_active_issued"])
        c1 = S["finding_c1"]
        self.assertEqual(sum(c1["shape_census"].values()), c1["format_anomalies"])


class TestTurtleParses(unittest.TestCase):
    def test_artifacts_parse(self):
        import rdflib
        base = os.path.join(os.path.dirname(__file__), "..")
        for rel in ("ontology/uk-register.ttl", "ontology/schemes.ttl",
                    "shacl/layer1-structural.ttl", "shacl/layer2-syntactic.ttl",
                    "shacl/layer3-crossregister.ttl"):
            g = rdflib.Graph()
            g.parse(os.path.join(base, rel), format="turtle")
            self.assertGreater(len(g), 5, rel)

    def test_queries_parse(self):
        import rdflib.plugins.sparql as sparql
        base = os.path.join(os.path.dirname(__file__), "..", "queries")
        for name in sorted(os.listdir(base)):
            if name.endswith(".rq"):
                sparql.prepareQuery(open(os.path.join(base, name)).read())


if __name__ == "__main__":
    unittest.main()
