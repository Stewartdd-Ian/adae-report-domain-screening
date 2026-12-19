# -*- coding: utf-8 -*-
"""verify_reported_numbers.py

Re-derives the numbers printed in Tables 3-5 and in the Abstract from the frozen
derived tables shipped in data/derived/ (version 1.1 primary analysis: word-boundary
ingredient matching). No raw openFDA files are needed. The pre-specified substring-rule
tables are kept under data/derived_sensitivity_substring/ for the sensitivity analysis.

Run:  python verify_reported_numbers.py
Exit code 0 = every identity holds.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DER = os.path.join(HERE, "data", "derived")

failures = []


def check(name, got, want):
    ok = got == want
    print(("OK   " if ok else "FAIL ") + f"{name}: {got}" + ("" if ok else f" (expected {want})"))
    if not ok:
        failures.append(name)


def rows(name):
    with open(os.path.join(DER, name), encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------- 1. scope totals
scopes = {r["scope"]: int(r["sdr_positive"]) for r in rows("WP1_scopes_summary.csv")}
A, B = scopes["STRICT_SAFETY"], scopes["BROAD_SAFETY"]
C, D = scopes["SAFETY_PLUS_LOEE"], scopes["SAFETY_PLUS_LOEE_PLUS_BOTH"]
check("composition scope A (Strict) positives", A, 1735)
check("composition scope B (Broad) positives", B, 1793)
check("composition scope C (Safety+LOEE) positives", C, 1669)
check("composition scope D (Safety+LOEE+Both) positives", D, 1729)

# ---------------------------------------------------------------- 2. net changes
totals = {"A-B": B - A, "A-C": C - A, "B-D": D - B, "C-D": D - C}
check("A->B total change", totals["A-B"], 58)
check("A->C total change", totals["A-C"], -66)
check("B->D total change", totals["B-D"], -64)
check("C->D total change", totals["C-D"], 60)

# ---------------------------------------------------------------- 3. common-set transitions
within, newly, common = {}, {}, {}
for r in rows("WP1C_transitions_common_evaluable.csv"):
    key = r["comparison"]
    if key not in totals:
        continue
    p2n, n2p = int(r["POS_TO_NEG"]), int(r["NEG_TO_POS"])
    within[key] = n2p - p2n
    newly[key] = totals[key] - within[key]
    common[key] = int(r["pairs_in_common"])
    check(f"{key} status_changes = POS_TO_NEG + NEG_TO_POS",
          int(r["status_changes"]), p2n + n2p)
    check(f"{key} pairs_in_common = four cells",
          common[key], int(r["POS_BOTH"]) + int(r["NEG_BOTH"]) + p2n + n2p)
    check(f"{key} NOT_COMPUTABLE_IN_ONE = 0", int(r["NOT_COMPUTABLE_IN_ONE"]), 0)

check("A->B within-set component", within["A-B"], -7)
check("A->C within-set component", within["A-C"], -97)
check("B->D within-set component", within["B-D"], -87)
check("C->D within-set component", within["C-D"], 13)

check("A->B newly eligible positives", newly["A-B"], 65)
check("A->C newly eligible positives", newly["A-C"], 31)
check("B->D newly eligible positives", newly["B-D"], 23)
check("C->D newly eligible positives", newly["C-D"], 47)

# ---------------------------------------------------------------- 4. by-class decomposition
by = {}
for r in rows("09D2_D1_transition_by_class_v1.0.csv"):
    key = r["comparison"].replace("->", "-")
    by.setdefault(key, {"net": 0, "n": 0})
    by[key]["net"] += int(r["net"])
    by[key]["n"] += int(r["n_common"])
for key in ("A-B", "A-C", "B-D", "C-D"):
    check(f"{key} class-level nets sum to within-set", by[key]["net"], within[key])
    check(f"{key} class-level n_common sums to common set", by[key]["n"], common[key])

# ---------------------------------------------------------------- 5. changed-pair audit
# The file holds only the pairs whose disposition differed in at least one comparison
# (70 of the 108 core-grid pairs), not the full grid.
aud = rows("09D2_disposition_audit_108pairs_v1.0.csv")
check("pairs with a changed disposition", len(aud), 70)
check("of which SDR-classification changes", sum(int(r["sdr_changed"]) for r in aud), 36)
check("of which computability / eligibility changes only",
      len(aud) - sum(int(r["sdr_changed"]) for r in aud), 34)

print()
if failures:
    print(f"{len(failures)} check(s) failed:", ", ".join(failures))
    sys.exit(1)
print("All reported numbers reproduce from the frozen derived tables.")
