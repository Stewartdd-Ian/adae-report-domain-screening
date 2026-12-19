# Correction record v1.1 — ingredient matching

Date: 19 December 2026. Applies to archive version 1.1. The frozen v1.0 tables and the
`v1.0` tag are unchanged.

## What changed and why

Version 1.0 used the pre-specified ingredient rule: a lower-cased `active_ingredients[].name`
was matched when it contained a fixed token as a substring (no word-boundary anchor).
A name-level audit of all 22,766 distinct ingredient-name strings in the snapshot
(1,043 matched strings; `data/derived/ingredient_name_match_audit_v1.1.csv`) found two
Safety reports naming other pyrethroids that entered permethrin through the substring
"permethrin":

* USA-USFDACVM-2020-US-040498, naming "Pyrethroid - Zetacypermethrin"
* USA-USFDACVM-2024-US-060020, naming "Cypermethrin"

Version 1.1 makes the word-boundary rule primary: the token must match as a word
(`(?<![a-z])token(?![a-z])`), with recorded spelling variants retained (`imidaclopride`,
`milbemycine`, `praziquantel`; `milbemcyin` already in the token list). The pre-specified
substring rule is kept as a sensitivity analysis. Permethrin ingredient reports fall from
2,007 to 2,005; the other five ingredients are unaffected.

## Validation

The recomputation script re-ran the original substring rule and compared every value with
the frozen tables before applying the new rule: 10,996 pairs x four composition scopes
(a, computable, eligible, SDR-positive) agreed with the frozen pair table; the 108-row
temporal table and the 30 documented pairs agreed field by field (0 discrepancies).
All pooled 108-pair core classifications and the evidence matrix are unchanged.

## Full-space effects (10,996 candidate pairs)

| Quantity | v1.0 substring | v1.1 primary |
|---|---:|---:|
| Eligible, A (Strict / Safety) | 7,000 | 6,998 |
| Eligible, B (Broad / Safety + Both) | 7,336 | 7,334 |
| Eligible, C (Safety + LOEE) | 7,132 | 7,130 |
| Eligible, D (Safety + Both + LOEE) | 7,404 | 7,402 |
| Eligible, pooled | 7,616 | 7,614 |
| Eligible, LOEE-excluded | 7,241 | 7,239 |
| Eligible, A' / B' (Clinical Studies removed) | 6,999 / 7,335 | 6,997 / 7,333 |
| SDR-positive, A / B / C | 1,735 / 1,793 / 1,669 | unchanged |
| SDR-positive, D | 1,728 | 1,729 |
| B to D change | -65 = -88 + 23 | -64 = -87 + 23 |
| C to D change | +59 = +12 + 47 | +60 = +13 + 47 |
| Q3 pooled flips (Strict vs Broad) | 249 / 7,000 = 3.5571% | 249 / 6,998 = 3.5582% |
| Q3 W2 flips | 235 / 6,099 = 3.8531% | 236 / 6,097 = 3.8708% |

Three pairs move:

* permethrin-hypochloraemia and permethrin-low sodium-potassium ratio (Na:K ratio):
  a falls from 3 to 2 in every scope, so both leave the eligible set (negative throughout).
* permethrin-pneumonia: becomes SDR-positive under scope D only (D positives 1,728 to
  1,729); unchanged under A, B and C.
* one non-core pair (permethrin-sleepiness, systemic disorder) turns SDR-positive in W2
  scope A only (lower bound 0.9990 to 1.0011), which moves the W2 flips from 235 to 236.

## Core-95 temporal layer (Table 6 of the manuscript)

| Quantity | v1.0 substring | v1.1 primary |
|---|---:|---:|
| Maintained in both windows | 52 | 51 |
| Changed in at least one window | 28 | 29 |
| Undecidable in at least one window | 15 | 15 |
| Changed in W1 only / W2 only | 12 / 16 | 12 / 17 |
| Non-LEE (n = 72) maintained / changed / undecidable | 46 / 21 / 5 | 45 / 22 / 5 |
| LEE (n = 23) maintained / changed / undecidable | 6 / 7 / 10 | unchanged |

The single change is S52 (permethrin-elevated alanine aminotransferase): its W2
four-scope pattern moves from 0000 to 0010 (scope C only, lower bound 0.9994 to 1.0010),
so it changes from "maintained" to "changed in W2". The 13 non-constant pairs (Q1) are
unchanged, and the undecidable pair list is unchanged.

## Per-pair temporal table (108 rows)

* W2 `a` values each drop by 1 in all four scopes for S48 (Death), S51 (Diarrhoea),
  S58 (Lethargy) and S61 (Vomiting).
* S52: `W2_pattern_ABCD` 0000 to 0010, `W2_internal_state` constant_0000 to flipped,
  `W2_matches_pooled` 1 to 0, Q2 category/detail changed.
* Remaining 103 pairs: all fields identical to v1.0.

## Files

New under `data/derived/`:

* `P2_time_split_pairs_v1.1.csv`, `P2_time_split_summary_v1.1.csv` (temporal layer)
* `P1d_documented30_pairs_v1.3.csv` (S51 and S61 `a_A` to `a_D` each 1 lower; other 28 pairs unchanged)
* `ingredient_name_match_audit_v1.1.csv` (1,043 matched strings; 2 collisions flagged)

Updated under `data/derived/`: `WP1_scopes_summary.csv`,
`WP1C_transitions_common_evaluable.csv`, `WP1C_transitions_all_computable.csv`,
`WP1C_pairwise_transitions.csv`, `09D2_D1_transition_by_class_v1.0.csv`.
The v1.0 versions of these five tables are preserved verbatim under
`data/derived_sensitivity_substring/`.

New code: `code/recompute_boundary_matching_v13.py` (primary recomputation, read-only on
raw JSON), `code/make_p2_time_split_v11.py`, `code/draw_figures_v13.py` (replaces
`code/draw_figures_v11.py`; Fig. 1 and Fig. 3 redrawn with the v1.1 numbers).

No raw file, frozen v1.0 derived table or release tag was modified.
