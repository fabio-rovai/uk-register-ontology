#!/usr/bin/env python3
"""Finding C method 2: full JSON parse of the PSC snapshot (independent of the
grep/sed method 1). Counts record kinds, statement types, distinct company
numbers, and distinct companies carrying a no-PSC-style statement.

Input : data/persons-with-significant-control-snapshot-2026-08-17.txt (12.9 GB, JSON lines)
Output: stdout counts; resumable via a progress checkpoint is unnecessary since
        a full pass is a single sequential read; on interruption simply re-run.
"""
import json, os, sys
from collections import Counter

SRC = os.path.expanduser(
    "~/projects/uk-register-ontology/data/persons-with-significant-control-snapshot-2026-08-17.txt")

kinds = Counter()
statements = Counter()
companies = set()
companies_with_no_psc_stmt = set()
bad_lines = 0
n = 0
with open(SRC, encoding="utf-8") as f:
    for line in f:
        n += 1
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            bad_lines += 1
            continue
        cn = rec.get("company_number", "")
        companies.add(cn)
        d = rec.get("data", {})
        k = d.get("kind", "MISSING")
        kinds[k] += 1
        if k == "persons-with-significant-control-statement":
            s = d.get("statement", "MISSING")
            statements[s] += 1
            if "no-individual" in s:
                companies_with_no_psc_stmt.add(cn)

print("METHOD 2 (python json full parse)")
print(f"lines: {n}  unparseable: {bad_lines}")
print(f"distinct company numbers in snapshot: {len(companies)}")
print("kinds:")
for k, v in kinds.most_common():
    print(f"  {k}: {v}")
print("statement types:")
for k, v in statements.most_common():
    print(f"  {k}: {v}")
print(f"distinct companies with a no-individual-* statement: {len(companies_with_no_psc_stmt)}")
