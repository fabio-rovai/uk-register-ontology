#!/usr/bin/env python3
"""Finding A: Charity Commission -> Companies House conformance (method 1, Python join).

Inputs : data/publicextract.charity.txt (Charity Commission extract, 2026-08-17)
         data/ch_index.tsv (from build_ch_index.py, CH bulk 2026-08-01)
Outputs: reports/a_dangling.tsv       charitable companies whose number is absent from the CH live file
         reports/a_name_mismatch.tsv  matched companies whose names differ after conservative normalisation
         reports/a_invalid_format.tsv company numbers failing the CH format rule
         stdout: headline counts (method 1)

Format rule: a canonical CH number is 8 chars, either 8 digits or 2 uppercase
letters + 6 digits. A purely numeric value shorter than 8 digits is treated as
valid-after-zero-padding (leading zeros restored) and joined in padded form;
these are counted separately in the format census.

Name normalisation (conservative, spec-fixed): uppercase; '&' -> ' AND ';
remove punctuation; collapse whitespace; drop ONLY the tokens
LTD, LIMITED, PLC, LLP, CIO, THE anywhere in the name; keep every other token.
"""
import csv, os, re, sys

csv.field_size_limit(10_000_000)
BASE = os.path.expanduser("~/projects/uk-register-ontology")
DATA = os.path.join(BASE, "data")
REPORTS = os.path.join(BASE, "reports")

NOISE = {"LTD", "LIMITED", "PLC", "LLP", "CIO", "THE"}
PUNCT = re.compile(r"[^A-Z0-9 ]")
NUM_RE = re.compile(r"^\d{8}$")
PREFIX_RE = re.compile(r"^[A-Z]{2}\d{6}$")

def normalise(name: str) -> str:
    s = name.upper().replace("&", " AND ")
    s = PUNCT.sub(" ", s)
    toks = [t for t in s.split() if t not in NOISE]
    return " ".join(toks)

def classify_number(raw: str):
    """Return (canonical_or_None, category)."""
    v = raw.strip().upper().replace(" ", "")
    if NUM_RE.match(v):
        return v, "valid_8digit"
    if PREFIX_RE.match(v):
        return v, "valid_prefix"
    if v.isdigit() and 1 <= len(v) < 8:
        return v.zfill(8), "valid_after_zeropad"
    return None, "invalid"

def self_test():
    assert normalise("THE RALPH LEVY CHARITABLE COMPANY LIMITED") == "RALPH LEVY CHARITABLE COMPANY"
    assert normalise("KAMPAKIS AND CO. LTD") == "KAMPAKIS AND CO"
    assert normalise("Smith & Jones Ltd") == normalise("SMITH AND JONES LIMITED")
    assert classify_number("686799") == ("00686799", "valid_after_zeropad")
    assert classify_number("SC123456") == ("SC123456", "valid_prefix")
    assert classify_number("10459791") == ("10459791", "valid_8digit")
    assert classify_number("N/A")[1] == "invalid"

def main():
    self_test()
    ch = {}
    with open(os.path.join(DATA, "ch_index.tsv")) as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3:
                ch[parts[0]] = (parts[1], parts[2])
    assert "10459791" in ch and ch["10459791"][0] == "KAMPAKIS AND CO. LTD", "known-answer join key failed"
    print(f"CH index: {len(ch)} live companies", file=sys.stderr)

    total = 0
    census = {}
    dangling, mismatch, invalid = [], [], []
    matched_ok = 0
    nonactive = {}
    with open(os.path.join(DATA, "publicextract.charity.txt"), encoding="utf-8-sig", newline="") as f:
        # QUOTE_NONE is essential: the CC extract is unquoted TSV and 172
        # charity names contain literal double quotes. Default quoting
        # silently merges records and drops 234 charitable companies.
        r = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        for row in r:
            if row["charity_registration_status"] != "Registered":
                continue
            raw = (row["charity_company_registration_number"] or "").strip()
            if not raw:
                continue
            total += 1
            canon, cat = classify_number(raw)
            census[cat] = census.get(cat, 0) + 1
            regno = row["registered_charity_number"]
            cname = row["charity_name"]
            if canon is None:
                invalid.append((regno, cname, raw))
                continue
            hit = ch.get(canon)
            if hit is None:
                dangling.append((regno, cname, raw, canon))
                continue
            ch_name, ch_status = hit
            if ch_status != "Active":
                nonactive[ch_status] = nonactive.get(ch_status, 0) + 1
            if normalise(cname) != normalise(ch_name):
                mismatch.append((regno, cname, canon, ch_name, ch_status))
            else:
                matched_ok += 1

    os.makedirs(REPORTS, exist_ok=True)
    def dump(name, rows, header):
        with open(os.path.join(REPORTS, name), "w") as o:
            o.write(header + "\n")
            for t in rows:
                o.write("\t".join(t) + "\n")
    dump("a_dangling.tsv", dangling, "charity_number\tcharity_name\traw_company_number\tcanonical")
    dump("a_name_mismatch.tsv", mismatch, "charity_number\tcharity_name\tcompany_number\tch_name\tch_status")
    dump("a_invalid_format.tsv", invalid, "charity_number\tcharity_name\traw_company_number")

    print("METHOD 1 (python dict join)")
    print(f"charitable companies (Registered, with company number): {total}")
    print(f"format census: {census}")
    print(f"invalid format: {len(invalid)}")
    print(f"dangling (absent from CH live file = missing OR dissolved): {len(dangling)}")
    print(f"matched, name agrees after normalisation: {matched_ok}")
    print(f"matched, NAME MISMATCH: {len(mismatch)}")
    print(f"matched companies with non-Active CH status: {nonactive}")

if __name__ == "__main__":
    main()
