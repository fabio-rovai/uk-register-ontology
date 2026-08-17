#!/usr/bin/env python3
"""Build a compact join index from the Companies House bulk CSV.

Input : data/BasicCompanyDataAsOneFile-2026-08-01.csv (2.8 GB)
Output: data/ch_index.tsv  (CompanyNumber \t CompanyName \t CompanyStatus \t DissolutionDate)
Resumable: skips work if output exists and is newer than input, unless --force.
"""
import csv, os, sys

csv.field_size_limit(10_000_000)

BASE = os.path.expanduser("~/projects/uk-register-ontology/data")
SRC = os.path.join(BASE, "BasicCompanyDataAsOneFile-2026-08-01.csv")
OUT = os.path.join(BASE, "ch_index.tsv")

def main():
    if os.path.exists(OUT) and "--force" not in sys.argv and os.path.getmtime(OUT) > os.path.getmtime(SRC):
        print(f"SKIP: {OUT} up to date"); return
    tmp = OUT + ".tmp"
    n = 0
    with open(SRC, encoding="utf-8", errors="replace", newline="") as f, open(tmp, "w") as o:
        r = csv.reader(f)
        header = [h.strip() for h in next(r)]
        i_num = header.index("CompanyNumber")
        i_name = header.index("CompanyName")
        i_status = header.index("CompanyStatus")
        i_diss = header.index("DissolutionDate")
        short = 0
        need = max(i_num, i_name, i_status, i_diss) + 1
        for row in r:
            if len(row) < need:
                short += 1
                continue
            o.write(f"{row[i_num].strip()}\t{row[i_name]}\t{row[i_status]}\t{row[i_diss]}\n")
            n += 1
        if short:
            print(f"WARNING: skipped {short} short rows (fewer than {need} fields)")
    os.replace(tmp, OUT)
    print(f"wrote {n} rows to {OUT}")

if __name__ == "__main__":
    main()
