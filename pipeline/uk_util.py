"""Shared validators for UK register identifiers.

The normaliser and the company-number format rule are spec-fixed and identical
to the ones used by the finding scripts (finding_a_cc_to_ch.py,
finding_b_gleif_to_ch.py). The cross-scheme classifier maps values observed in
the company-number slot to the scheme they actually belong to, per
reports/FINDINGS.md.
"""
import re

# Conservative name normalisation, spec-fixed: uppercase; '&' -> ' AND ';
# remove punctuation; collapse whitespace; drop ONLY these tokens.
NOISE = {"LTD", "LIMITED", "PLC", "LLP", "CIO", "THE"}
PUNCT = re.compile(r"[^A-Z0-9 ]")
NUM_RE = re.compile(r"^\d{8}$")
PREFIX_RE = re.compile(r"^[A-Z]{2}\d{6}$")

# Placeholder values observed in the Charity Commission company-number field.
PLACEHOLDERS = {"00000000", "01234567", "12345678"}

# Highest company number present in the 2026-08-01 CH bulk file. Numeric
# values above it are almost certainly post-snapshot incorporations
# (timing skew between the 2026-08-01 and 2026-08-17 snapshots).
CH_BULK_MAX_NUMERIC = 17375000

# The misspelling Companies House actually publishes in production, in
# 621,705 PSC statement records (second i of "significant" missing).
PSC_MISSPELLED_ENUM = "no-individual-or-entity-with-signficant-control"
PSC_CORRECT_SPELLING = "no-individual-or-entity-with-significant-control"


def normalise(name: str) -> str:
    s = name.upper().replace("&", " AND ")
    s = PUNCT.sub(" ", s)
    return " ".join(t for t in s.split() if t not in NOISE)


def classify_number(raw: str):
    """Return (canonical_or_None, category) for a claimed CH company number."""
    v = raw.strip().upper().replace(" ", "")
    if NUM_RE.match(v):
        return v, "valid_8digit"
    if PREFIX_RE.match(v):
        return v, "valid_prefix"
    if v.isdigit() and 1 <= len(v) < 8:
        return v.zfill(8), "valid_after_zeropad"
    return None, "invalid"


# Cross-scheme signatures: identifier shapes from OTHER registers observed
# sitting in the company-number slot. Order matters; first match wins.
_FOREIGN = [
    (re.compile(r"^X[NRT]\d+$"), "hmrc_charity_reference"),
    (re.compile(r"^IP\d+R$"), "mutuals_register"),
    (re.compile(r"^CEO?\d+$"), "cio_register"),
    (re.compile(r"^R\d{7}$"), "ni_legacy_register"),
    (re.compile(r"^LP\d+$"), "limited_partnership_register"),
    (re.compile(r"^IC\d+$"), "icvc_register"),
    (re.compile(r"^MSSC\d+$"), "sea_cadet_unit"),
]


def classify_invalid(raw: str):
    """Classify a format-invalid company-number value.

    Returns (reason, foreign_scheme_or_None):
      reason "empty"        the register published an empty identifier slot
      reason "cross_scheme" a recognisable identifier from another scheme
      reason "malformed"    everything else (free text, truncations, typos)
    """
    v = raw.strip().upper().replace(" ", "")
    if not v:
        return "empty", None
    for rx, scheme in _FOREIGN:
        if rx.match(v):
            return "cross_scheme", scheme
    return "malformed", None
