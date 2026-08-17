#!/bin/bash
# Resumable harvester for the UK register-assurance vertical.
# Usage: harvest.sh <target>   where target is one of: ch_bulk, psc, cc, gleif, all
# Every target is idempotent: completed files (marked by .ok sentinel after zip
# integrity check) are skipped on re-run. Dates are pinned explicitly below so a
# re-run harvests the SAME snapshot, not a moving target.
set -u
DATA="$HOME/projects/uk-register-ontology/data"
mkdir -p "$DATA"

# Pinned snapshot dates (ISO 8601, YYYY-MM-DD), verified live on 2026-08-17.
CH_DATE="2026-08-01"          # Companies House Free Company Data Product, monthly
PSC_DATE="2026-08-17"         # Companies House PSC snapshot, daily
GLEIF_URL="https://goldencopy.gleif.org/storage/golden-copy-files/2026/08/17/1264880/20260817-0800-gleif-goldencopy-lei2-golden-copy.csv.zip"  # 2026-08-17 08:00 UTC publish, 3,403,856 records

fetch_resumable () {   # url outfile  (HTTP range resume supported)
  local url="$1" out="$2"
  if [ -f "$out.ok" ]; then echo "SKIP (done): $out"; return 0; fi
  echo "GET (resumable): $url"
  curl -fL --retry 5 --retry-delay 10 -C - -o "$out" "$url" || return 1
  if unzip -tq "$out" >/dev/null 2>&1; then touch "$out.ok"; echo "OK: $out"; else echo "CORRUPT: $out"; return 1; fi
}

fetch_gleif () {       # GLEIF golden copy: NO range resume; loop full re-download until zip verifies
  local out="$DATA/gleif-goldencopy-lei2-2026-08-17.csv.zip"
  if [ -f "$out.ok" ]; then echo "SKIP (done): $out"; return 0; fi
  local tries=0
  while [ $tries -lt 6 ]; do
    tries=$((tries+1))
    echo "GLEIF attempt $tries (full re-download, no resume supported)"
    curl -fL --retry 3 --retry-delay 15 -o "$out" "$GLEIF_URL"
    if unzip -tq "$out" >/dev/null 2>&1; then touch "$out.ok"; echo "OK: $out"; return 0; fi
    echo "GLEIF zip failed integrity check, re-downloading from scratch"
    rm -f "$out"
  done
  echo "GLEIF FAILED after $tries attempts"; return 1
}

case "${1:-all}" in
  ch_bulk)
    fetch_resumable "http://download.companieshouse.gov.uk/BasicCompanyDataAsOneFile-$CH_DATE.zip" "$DATA/BasicCompanyDataAsOneFile-$CH_DATE.zip" ;;
  psc)
    fetch_resumable "http://download.companieshouse.gov.uk/persons-with-significant-control-snapshot-$PSC_DATE.zip" "$DATA/psc-snapshot-$PSC_DATE.zip" ;;
  cc)
    fetch_resumable "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/txt/publicextract.charity.zip" "$DATA/publicextract.charity.zip"
    fetch_resumable "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/txt/publicextract.charity_other_regulators.zip" "$DATA/publicextract.charity_other_regulators.zip" ;;
  gleif)
    fetch_gleif ;;
  all)
    "$0" cc; "$0" ch_bulk; "$0" psc; "$0" gleif ;;
  *) echo "unknown target $1"; exit 2 ;;
esac
