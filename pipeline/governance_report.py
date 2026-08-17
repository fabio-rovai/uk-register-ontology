"""Dual-computation gate. Every headline number is computed set-based from the
specimen report TSVs AND independently via SPARQL/SHACL over the graph, then
compared against the pinned aggregates in reports/findings_summary.json (the
numbers stated in reports/FINDINGS.md). Any disagreement exits non-zero.
Known-answer cases are asserted first.

SHACL sh:sparql shapes are executed as SINGLE-PASS queries over the data
graph, never per focus node: each of our sparql shapes is a self-contained
SELECT, so executing each query once yields the identical violation set that
per-focus-node evaluation would, without the quadratic cost. The shape files
remain the normative artifacts; this is an execution strategy.

Usage: python3 pipeline/governance_report.py [--skip-shacl]
"""
import csv, json, os, sys

BASE = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.dirname(__file__))
from uk_util import (normalise, classify_number, classify_invalid,
                     PLACEHOLDERS, CH_BULK_MAX_NUMERIC)

failures = []


def check(label, a, b):
    ok = a == b
    print(f"{'OK ' if ok else 'FAIL'} {label}: {a} vs {b}")
    if not ok:
        failures.append(label)


def read_tsv(name):
    with open(os.path.join(BASE, "reports", name), newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


S = json.load(open(os.path.join(BASE, "reports", "findings_summary.json")))

# ---------- known-answer cases ----------
ka = S["known_answer"]
assert normalise(ka["ch_name"]) == ka["normalised"], "normaliser known-answer failed"
assert normalise("KAMPAKIS AND CO LIMITED") == ka["normalised"], "normaliser equivalence failed"
assert classify_number(ka["company_number"]) == (ka["company_number"], "valid_8digit")
ch_index = os.path.join(BASE, "data", "ch_index.tsv")
if os.path.exists(ch_index):
    hit = None
    with open(ch_index) as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if p[0] == ka["company_number"]:
                hit = p
                break
    assert hit and hit[1] == ka["ch_name"] and hit[2] == ka["ch_status"], \
        f"known-answer row failed against live index: {hit}"
    print("known-answer case passes against data/ch_index.tsv (live index)")
else:
    print("known-answer case passes (normaliser + format; data/ch_index.tsv not present)")

# ---------- method 1: set-based from the specimen TSVs ----------
def census_invalid(rows, field):
    by_reason = {}
    for r in rows:
        reason, _ = classify_invalid(r[field])
        by_reason[reason] = by_reason.get(reason, 0) + 1
    return by_reason


def census_dangling(rows):
    n_br = n_beyond = n_placeholder = 0
    for r in rows:
        c = r["canonical"]
        if c.startswith("BR"):
            n_br += 1
        elif c.isdigit() and int(c) > CH_BULK_MAX_NUMERIC:
            n_beyond += 1
        if c in PLACEHOLDERS:
            n_placeholder += 1
    return n_br, n_beyond, n_placeholder


a_invalid = read_tsv("a_invalid_format.tsv")
a_dangling = read_tsv("a_dangling.tsv")
a_mismatch = read_tsv("a_name_mismatch.tsv")
b_bad = read_tsv("b_bad_registeredas.tsv")
b_dangling = read_tsv("b_dangling.tsv")
b_mismatch = read_tsv("b_name_mismatch.tsv")

check("A invalid-format rows == pinned", len(a_invalid), S["finding_a"]["census"]["invalid"])
check("A dangling rows == pinned", len(a_dangling), S["finding_a"]["dangling"])
check("A name-mismatch rows == pinned", len(a_mismatch), S["finding_a"]["name_mismatch"])
check("B junk rows == pinned", len(b_bad), S["finding_b"]["census"]["invalid"])
check("B dangling rows == pinned", len(b_dangling), S["finding_b"]["dangling"])
check("B name-mismatch rows == pinned", len(b_mismatch), S["finding_b"]["name_mismatch"])

# arithmetic identities against the pinned populations
fa, fb = S["finding_a"], S["finding_b"]
check("A joined identity", fa["population"] - fa["census"]["invalid"] - fa["dangling"], fa["joined"])
check("A agree identity", fa["joined"] - fa["name_mismatch"], fa["name_agree"])
check("A census sums to population",
      sum(fa["census"].values()), fa["population"])
check("B agree identity",
      fb["population"] - fb["census"]["invalid"] - fb["dangling"] - fb["name_mismatch"],
      fb["name_agree"])
check("B census sums to population", sum(fb["census"].values()), fb["population"])
check("B registration statuses sum to population",
      sum(fb["registration_status"].values()), fb["population"])
check("B 127 decomposition",
      fb["dangling_active_issued_branch_br"] + fb["dangling_active_issued_post_snapshot"]
      + fb["dangling_active_issued_unresolved"],
      fb["dangling_active_issued"])
check("C1 shape census sums to anomalies",
      sum(S["finding_c1"]["shape_census"].values()), S["finding_c1"]["format_anomalies"])

# placeholder census from rows
a_br, a_beyond, a_placeholder = census_dangling(a_dangling)
b_br, b_beyond, b_placeholder = census_dangling(b_dangling)
check("A placeholder rows == pinned", a_placeholder, sum(fa["placeholders"].values()))
check("B placeholders", b_placeholder, 0)

# the candidate defect set inside Finding B, recomputed from rows
active_issued = [r for r in b_dangling
                 if r["entity_status"] == "ACTIVE" and r["reg_status"] == "ISSUED"]
ai_br = sum(1 for r in active_issued if r["canonical"].startswith("BR"))
ai_beyond = sum(1 for r in active_issued
                if r["canonical"].isdigit() and int(r["canonical"]) > CH_BULK_MAX_NUMERIC)
check("B ACTIVE+ISSUED dangling == pinned", len(active_issued), fb["dangling_active_issued"])
check("B ACTIVE+ISSUED BR == pinned", ai_br, fb["dangling_active_issued_branch_br"])
check("B ACTIVE+ISSUED post-snapshot == pinned", ai_beyond, fb["dangling_active_issued_post_snapshot"])
check("B ACTIVE+ISSUED unresolved == pinned",
      len(active_issued) - ai_br - ai_beyond, fb["dangling_active_issued_unresolved"])

a_reasons = census_invalid(a_invalid, "raw_company_number")
b_reasons = census_invalid(b_bad, "raw_registered_as")
set_reasons = {k: a_reasons.get(k, 0) + b_reasons.get(k, 0)
               for k in set(a_reasons) | set(b_reasons)}
set_assertions = (len(a_invalid) + len(a_dangling) + len(a_mismatch)
                  + len(b_bad) + len(b_dangling) + len(b_mismatch) + 1)  # +1 known-answer
set_recons = len(a_mismatch) + len(b_mismatch)
set_dangling_shape = (len(a_dangling) + len(b_dangling)
                      - (a_br + b_br) - (a_beyond + b_beyond))
set_series_out_of_scope = a_br + b_br
set_beyond = a_beyond + b_beyond
set_placeholder = a_placeholder + b_placeholder

# ---------- method 2: SPARQL over the graph ----------
import rdflib
g = rdflib.Graph()
g.parse(os.path.join(BASE, "data", "graph.ttl"), format="turtle")
UK = "https://gov.tesseract.academy/def/uk#"
P = f"PREFIX uk: <{UK}>\n"


def q1(query):
    return int(list(g.query(P + query))[0][0].toPython())


check("total assertions", set_assertions,
      q1("SELECT (COUNT(?a) AS ?n) WHERE { ?a a uk:IdentifierAssertion }"))
check("charity register assertions", len(a_invalid) + len(a_dangling) + len(a_mismatch),
      q1("SELECT (COUNT(?a) AS ?n) WHERE { ?a a uk:IdentifierAssertion ; uk:assertedBy uk:charityRegister }"))
check("GLEIF assertions", len(b_bad) + len(b_dangling) + len(b_mismatch),
      q1("SELECT (COUNT(?a) AS ?n) WHERE { ?a a uk:IdentifierAssertion ; uk:assertedBy uk:gleifGoldenCopy }"))
for reason, n in sorted(set_reasons.items()):
    check(f"reason {reason}", n,
          q1(f'SELECT (COUNT(?a) AS ?n) WHERE {{ ?a uk:nonConformanceReason "{reason}" }}'))
check("reconciliations", set_recons,
      q1("SELECT (COUNT(?o) AS ?n) WHERE { ?o a uk:ReconciliationObservation }"))
check("disagreements", set_recons,
      q1("SELECT (COUNT(?o) AS ?n) WHERE { ?o a uk:ReconciliationObservation ; uk:agrees false }"))
check("dangling (excl. out-of-scope and post-snapshot)", set_dangling_shape,
      q1("SELECT (COUNT(?a) AS ?n) WHERE { ?a a uk:DanglingIdentifier }"))
check("series out of scope (BR)", set_series_out_of_scope,
      q1("SELECT (COUNT(?a) AS ?n) WHERE { ?a a uk:SeriesOutOfScope }"))
check("beyond snapshot range", set_beyond,
      q1("SELECT (COUNT(?a) AS ?n) WHERE { ?a uk:beyondSnapshotRange true }"))
check("placeholders", set_placeholder,
      q1("SELECT (COUNT(?a) AS ?n) WHERE { ?a uk:placeholderValue true }"))
check("ACTIVE+ISSUED unresolved (q4 population)",
      len(active_issued) - ai_br - ai_beyond,
      q1('SELECT (COUNT(?a) AS ?n) WHERE { ?a a uk:DanglingIdentifier ; '
         'uk:gleifEntityStatus "ACTIVE" ; uk:gleifRegistrationStatus "ISSUED" }'))
check("known-answer node resolves", 1,
      q1('SELECT (COUNT(?a) AS ?n) WHERE { ?a a uk:KnownAnswerCase ; '
         'uk:resolvesInTargetRegister true ; uk:expectedName "KAMPAKIS AND CO. LTD" ; '
         'uk:expectedStatus "Active" }'))

# every pinned census metric must round-trip through the graph
def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten(v, key))
        elif isinstance(v, int) and not isinstance(v, bool):
            out[key] = v
    return out


census_fail = 0
for metric, value in sorted(flatten(S).items()):
    got = list(g.query(
        P + 'SELECT ?v WHERE { ?c a uk:RegisterCensus ; uk:censusMetric "'
        + metric + '" ; uk:censusValue ?v }'))
    gv = int(got[0][0].toPython()) if got else None
    if gv != value:
        print(f"FAIL census {metric}: pinned={value} graph={gv}")
        census_fail += 1
check("census metrics round-trip", census_fail, 0)

summary = {
    "assertions": set_assertions,
    "reconciliations": set_recons,
    "reasons": set_reasons,
    "dangling_excl_scope_and_skew": set_dangling_shape,
    "series_out_of_scope_br": set_series_out_of_scope,
    "beyond_snapshot_range": set_beyond,
    "placeholders": set_placeholder,
    "active_issued_unresolved": len(active_issued) - ai_br - ai_beyond,
}

# ---------- SHACL, single-pass ----------
if "--skip-shacl" not in sys.argv:
    import time
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")

    def run_layer(layer):
        sg = rdflib.Graph()
        sg.parse(os.path.join(BASE, "shacl", layer), format="turtle")
        total = 0
        t = time.time()
        for s, p, o in sg.triples((None, SH.select, None)):
            q = str(o).replace("$this", "?this")
            total += len(list(g.query(q)))
        for shape in sg.subjects(rdflib.RDF.type, SH.NodeShape):
            tc = sg.value(shape, SH.targetClass)
            if tc is None:
                continue
            for pshape in sg.objects(shape, SH.property):
                path = sg.value(pshape, SH.path)
                minc = sg.value(pshape, SH.minCount)
                if path is None or minc is None or int(minc) < 1:
                    continue
                q = f"SELECT ?x WHERE {{ ?x a <{tc}> . FILTER NOT EXISTS {{ ?x <{path}> ?v }} }}"
                total += len(list(g.query(q)))
        return total, round(time.time() - t, 1)

    n1, t1 = run_layer("layer1-structural.ttl")
    print(f"SHACL layer1 (single-pass): violations={n1} ({t1}s)")
    if n1 != 0:
        failures.append("layer1 must be clean")

    n2, t2 = run_layer("layer2-syntactic.ttl")
    expected2 = sum(set_reasons.values()) + set_placeholder
    print(f"SHACL layer2 (single-pass): violations={n2} ({t2}s)")
    check("layer2 violations == syntactic defect classes", expected2, n2)

    n3, t3 = run_layer("layer3-crossregister.ttl")
    expected3 = (set_dangling_shape + set_series_out_of_scope + set_beyond
                 + set_recons)
    print(f"SHACL layer3 (single-pass): violations={n3} ({t3}s)")
    check("layer3 violations == boundary defect classes", expected3, n3)
    summary["shacl"] = {"layer1": n1, "layer2": n2, "layer3": n3}

with open(os.path.join(BASE, "reports", "GOVERNANCE_SUMMARY.json"), "w") as f:
    json.dump(summary, f, indent=1)
print(json.dumps(summary, indent=1))

print()
if failures:
    print("GOVERNANCE FAILURES:", failures)
    sys.exit(1)
print("ALL CROSS-CHECKS AGREE")
