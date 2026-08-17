#!/usr/bin/env python3
"""Finding B method 1: GLEIF golden copy -> Companies House (python csv streaming).

Input : data/20260817-0800-gleif-goldencopy-lei2-golden-copy.csv (4.9 GB, 3,403,856 records)
        data/ch_index.tsv
Output: data/gleif_gb_ch.tsv  (all records whose RegistrationAuthorityID is a
        UK Companies House code: RA000585, RA000586, RA000587)
        reports/b_dangling.tsv, reports/b_name_mismatch.tsv, reports/b_bad_registeredas.tsv
        stdout: headline counts

UK Companies House RA codes verified against https://api.gleif.org/api/v1/registration-authorities
on 2026-08-17: RA000585, RA000586, RA000587 (all www.companieshouse.gov.uk).
RA000375 is Companies House Gibraltar and is excluded.
"""
import csv, os, re, sys

csv.field_size_limit(10_000_000)
BASE = os.path.expanduser("~/projects/uk-register-ontology")
DATA = os.path.join(BASE, "data")
REPORTS = os.path.join(BASE, "reports")
SRC = os.path.join(DATA, "20260817-0800-gleif-goldencopy-lei2-golden-copy.csv")
CH_RAS = {"RA000585", "RA000586", "RA000587"}

NOISE = {"LTD", "LIMITED", "PLC", "LLP", "CIO", "THE"}
PUNCT = re.compile(r"[^A-Z0-9 ]")
NUM_RE = re.compile(r"^\d{8}$")
PREFIX_RE = re.compile(r"^[A-Z]{2}\d{6}$")

def normalise(name: str) -> str:
    s = name.upper().replace("&", " AND ")
    s = PUNCT.sub(" ", s)
    return " ".join(t for t in s.split() if t not in NOISE)

def classify_number(raw: str):
    v = raw.strip().upper().replace(" ", "")
    if NUM_RE.match(v): return v, "valid_8digit"
    if PREFIX_RE.match(v): return v, "valid_prefix"
    if v.isdigit() and 1 <= len(v) < 8: return v.zfill(8), "valid_after_zeropad"
    return None, "invalid"

def extract():
    """Pass 1 (resumable): write the GB/CH subset to gleif_gb_ch.tsv."""
    out = os.path.join(DATA, "gleif_gb_ch.tsv")
    if os.path.exists(out + ".ok"):
        print(f"SKIP extract: {out} done", file=sys.stderr); return out
    tmp = out + ".tmp"
    n = kept = 0
    with open(SRC, encoding="utf-8", newline="") as f, open(tmp, "w") as o:
        r = csv.reader(f)
        header = next(r)
        idx = {name: header.index(name) for name in [
            "LEI", "Entity.LegalName", "Entity.RegistrationAuthority.RegistrationAuthorityID",
            "Entity.RegistrationAuthority.RegistrationAuthorityEntityID",
            "Entity.LegalJurisdiction", "Entity.EntityStatus", "Registration.RegistrationStatus"]}
        o.write("lei\tlegal_name\tra_id\tregistered_as\tjurisdiction\tentity_status\treg_status\n")
        for row in r:
            n += 1
            if row[idx["Entity.RegistrationAuthority.RegistrationAuthorityID"]] in CH_RAS:
                kept += 1
                vals = [row[idx[k]].replace("\t", " ") for k in idx]
                o.write("\t".join(vals) + "\n")
    os.replace(tmp, out)
    open(out + ".ok", "w").close()
    print(f"extract: scanned {n} golden-copy records, kept {kept} with UK CH RA codes", file=sys.stderr)
    return out

def main():
    assert normalise("KAMPAKIS AND CO. LTD") == "KAMPAKIS AND CO"
    sub = extract()
    ch = {}
    with open(os.path.join(DATA, "ch_index.tsv")) as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3: ch[p[0]] = (p[1], p[2])
    assert ch["10459791"][0] == "KAMPAKIS AND CO. LTD"

    total = 0
    census = {}
    reg_status = {}
    entity_status = {}
    dangling, mismatch, bad = [], [], []
    matched_ok = 0
    dangling_active_issued = 0
    with open(sub) as f:
        r = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        for row in r:
            total += 1
            reg_status[row["reg_status"]] = reg_status.get(row["reg_status"], 0) + 1
            entity_status[row["entity_status"]] = entity_status.get(row["entity_status"], 0) + 1
            canon, cat = classify_number(row["registered_as"])
            census[cat] = census.get(cat, 0) + 1
            if canon is None:
                bad.append((row["lei"], row["legal_name"], row["registered_as"], row["reg_status"]))
                continue
            hit = ch.get(canon)
            if hit is None:
                dangling.append((row["lei"], row["legal_name"], row["registered_as"], canon,
                                 row["entity_status"], row["reg_status"]))
                if row["entity_status"] == "ACTIVE" and row["reg_status"] == "ISSUED":
                    dangling_active_issued += 1
            else:
                if normalise(row["legal_name"]) != normalise(hit[0]):
                    mismatch.append((row["lei"], row["legal_name"], canon, hit[0], row["reg_status"]))
                else:
                    matched_ok += 1

    def dump(name, rows, header):
        with open(os.path.join(REPORTS, name), "w") as o:
            o.write(header + "\n")
            for t in rows: o.write("\t".join(t) + "\n")
    dump("b_dangling.tsv", dangling, "lei\tlegal_name\traw_registered_as\tcanonical\tentity_status\treg_status")
    dump("b_name_mismatch.tsv", mismatch, "lei\tlegal_name\tcompany_number\tch_name\treg_status")
    dump("b_bad_registeredas.tsv", bad, "lei\tlegal_name\traw_registered_as\treg_status")

    print("METHOD 1 (python csv streaming)")
    print(f"GLEIF records with UK Companies House RA code: {total}")
    print(f"registeredAs format census: {census}")
    print(f"registration status distribution: {reg_status}")
    print(f"entity status distribution: {entity_status}")
    print(f"invalid registeredAs (junk in the identifier slot): {len(bad)}")
    print(f"dangling (valid-format number absent from CH live file): {len(dangling)}")
    print(f"  of which entity ACTIVE and registration ISSUED: {dangling_active_issued}")
    print(f"matched, name agrees: {matched_ok}")
    print(f"matched, NAME MISMATCH: {len(mismatch)}")

if __name__ == "__main__":
    main()
