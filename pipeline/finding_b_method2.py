#!/usr/bin/env python3
"""Finding B method 2: independent recomputation with the pandas C parser.

Reads the raw GLEIF golden copy in chunks (usecols only), reapplies the spec
from scratch, and prints the same headline counts as method 1 for comparison.
"""
import os, re
import pandas as pd

BASE = os.path.expanduser("~/projects/uk-register-ontology")
SRC = os.path.join(BASE, "data", "20260817-0800-gleif-goldencopy-lei2-golden-copy.csv")
CH_RAS = {"RA000585", "RA000586", "RA000587"}
COLS = ["LEI", "Entity.LegalName", "Entity.RegistrationAuthority.RegistrationAuthorityID",
        "Entity.RegistrationAuthority.RegistrationAuthorityEntityID",
        "Entity.EntityStatus", "Registration.RegistrationStatus"]

NOISE = {"LTD", "LIMITED", "PLC", "LLP", "CIO", "THE"}
PUNCT = re.compile(r"[^A-Z0-9 ]")

def normalise(name):
    s = str(name).upper().replace("&", " AND ")
    s = PUNCT.sub(" ", s)
    return " ".join(t for t in s.split() if t not in NOISE)

def canon(raw):
    v = str(raw).strip().upper().replace(" ", "")
    if re.match(r"^\d{8}$", v) or re.match(r"^[A-Z]{2}\d{6}$", v):
        return v
    if v.isdigit() and 1 <= len(v) < 8:
        return v.zfill(8)
    return None

chunks = []
for chunk in pd.read_csv(SRC, usecols=COLS, dtype=str, chunksize=500_000,
                         engine="c", keep_default_na=False):
    chunks.append(chunk[chunk["Entity.RegistrationAuthority.RegistrationAuthorityID"].isin(CH_RAS)])
gb = pd.concat(chunks, ignore_index=True)
print("METHOD 2 (pandas C parser)")
print(f"GLEIF records with UK Companies House RA code: {len(gb)}")
print("registration status distribution:")
print(gb["Registration.RegistrationStatus"].value_counts().to_string())

gb["canon"] = gb["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].map(canon)
print(f"invalid registeredAs: {int(gb['canon'].isna().sum())}")

ch = pd.read_csv(os.path.join(BASE, "data", "ch_index.tsv"), sep="\t", header=None,
                 names=["num", "name", "status", "diss"], dtype=str,
                 quoting=3, keep_default_na=False)
assert (ch.loc[ch["num"] == "10459791", "name"] == "KAMPAKIS AND CO. LTD").all()

valid = gb[gb["canon"].notna()].copy()
m = valid.merge(ch[["num", "name", "status"]], left_on="canon", right_on="num", how="left")
dangling = m[m["num"].isna()]
print(f"dangling: {len(dangling)}")
print(f"  of which ACTIVE+ISSUED: {len(dangling[(dangling['Entity.EntityStatus']=='ACTIVE') & (dangling['Registration.RegistrationStatus']=='ISSUED')])}")
joined = m[m["num"].notna()].copy()
joined["n1"] = joined["Entity.LegalName"].map(normalise)
joined["n2"] = joined["name"].map(normalise)
mm = joined[joined["n1"] != joined["n2"]]
print(f"matched, name agrees: {len(joined) - len(mm)}")
print(f"matched, NAME MISMATCH: {len(mm)}")
