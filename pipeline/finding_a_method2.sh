#!/bin/bash
# Finding A method 2: independent recomputation with awk + sort + join.
# Same spec as finding_a_cc_to_ch.py but a fully separate implementation:
# naive tab splitting (no csv quoting), awk normaliser, coreutils join.
set -eu
DATA="$HOME/projects/uk-register-ontology/data"
TMP="$DATA/m2"
mkdir -p "$TMP"

# 1. Charitable companies: canonical number TAB normalised name.
#    Columns (1-based): 3 registered_charity_number, 5 charity_name,
#    7 charity_registration_status, 24 charity_company_registration_number.
awk -F'\t' '
function norm(s,   i, n, out, t) {
  s = toupper(s)
  gsub(/&/, " AND ", s)
  gsub(/[^A-Z0-9 ]/, " ", s)
  n = split(s, arr, /[ ]+/)
  out = ""
  for (i = 1; i <= n; i++) {
    t = arr[i]
    if (t == "" || t == "LTD" || t == "LIMITED" || t == "PLC" || t == "LLP" || t == "CIO" || t == "THE") continue
    out = (out == "" ? t : out " " t)
  }
  return out
}
NR > 1 && $7 == "Registered" && $24 != "" {
  raw = $24
  gsub(/^[ ]+|[ ]+$/, "", raw)
  gsub(/ /, "", raw)
  raw = toupper(raw)
  if (raw ~ /^[0-9]{8}$/)            { cat = "valid_8digit"; canon = raw }
  else if (raw ~ /^[A-Z]{2}[0-9]{6}$/) { cat = "valid_prefix"; canon = raw }
  else if (raw ~ /^[0-9]{1,7}$/)     { cat = "valid_after_zeropad"; canon = sprintf("%08d", raw) }
  else                                { cat = "invalid"; canon = "" }
  census[cat]++
  if (canon != "") print canon "\t" norm($5)
}
END { for (c in census) printf "CENSUS %s %d\n", c, census[c] > "/dev/stderr" }
' "$DATA/publicextract.charity.txt" | sort -t$'\t' -k1,1 > "$TMP/cc_canon.tsv"

# 2. CH index: number TAB normalised name.
awk -F'\t' '
function norm(s,   i, n, out, t) {
  s = toupper(s)
  gsub(/&/, " AND ", s)
  gsub(/[^A-Z0-9 ]/, " ", s)
  n = split(s, arr, /[ ]+/)
  out = ""
  for (i = 1; i <= n; i++) {
    t = arr[i]
    if (t == "" || t == "LTD" || t == "LIMITED" || t == "PLC" || t == "LLP" || t == "CIO" || t == "THE") continue
    out = (out == "" ? t : out " " t)
  }
  return out
}
{ print $1 "\t" norm($2) }
' "$DATA/ch_index.tsv" | sort -t$'\t' -k1,1 > "$TMP/ch_norm.tsv"

echo "--- METHOD 2 counts ---"
echo -n "charitable companies with valid/padded number: "; wc -l < "$TMP/cc_canon.tsv" | tr -d ' '
echo -n "dangling (no join hit in CH live file): "
join -t$'\t' -1 1 -2 1 -v 1 "$TMP/cc_canon.tsv" "$TMP/ch_norm.tsv" | wc -l | tr -d ' '
echo -n "joined rows: "
join -t$'\t' -1 1 -2 1 "$TMP/cc_canon.tsv" "$TMP/ch_norm.tsv" > "$TMP/joined.tsv"
wc -l < "$TMP/joined.tsv" | tr -d ' '
echo -n "name mismatches after normalisation: "
awk -F'\t' '$2 != $3' "$TMP/joined.tsv" | wc -l | tr -d ' '
echo -n "name agreements: "
awk -F'\t' '$2 == $3' "$TMP/joined.tsv" | wc -l | tr -d ' '
