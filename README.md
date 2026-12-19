# Report-domain composition and disproportionality screening — analysis code

Code and frozen derived tables for the manuscript:

> *Report-domain composition, screening stability and label and literature evidence in
> veterinary pharmacovigilance: a case study of six antiparasitic ingredients.*

Zu X, Wang X, Zheng Y, Li D, Xu F.

The repository has one job: let a reader check that the counts reported in the paper follow
from the tables, and see how those tables were produced. Raw openFDA files are not
redistributed; they are public and can be downloaded from the endpoint below.

## Quick check (no raw data, no dependencies)

```bash
python code/verify_reported_numbers.py
```

This re-derives every headline number from `data/derived/` with the standard library only:
the four composition-scope totals (1,735 / 1,793 / 1,669 / 1,729), the four net changes
(+58, −66, −64, +60), the within-set components (−7, −97, −87, +13), the newly eligible
positives (65, 31, 23, 47), the cell-arithmetic of each transition matrix, the class-level
sums, and the 70-pair disposition audit (36 SDR changes + 34 computability changes).
It exits 0 only when all identities hold.

## What is here

| Path | Contents |
|---|---|
| `code/run_09d_diagnostic_v1.3.py` | Main pipeline as first run: ingredient and reaction matching under the pre-specified substring rule, per-scope 2 × 2 tables, ROR with 95% CI, computability / eligibility / positivity rules |
| `code/recompute_boundary_matching_v13.py` | Primary (v1.1 archive) procedure: read-only recomputation under the word-boundary ingredient rule (with recorded spelling variants), plus the substring-rule rerun for comparison; checks both against the frozen tables |
| `code/make_p2_time_split_v11.py` | Builds the v1.1 per-pair and summary temporal tables from the recomputation output |
| `code/make_09d_fixture_v1.2.py`, `code/test_09d_suite_v1.1.py` | Synthetic fixture and its test suite (used to check the pipeline before it touched real records) |
| `code/draw_figures_v13.py` | Generates Figures 1–4 from the frozen tables (Fig. 1 and Fig. 3 redrawn with the v1.1 numbers) |
| `code/verify_reported_numbers.py` | Standalone verifier described above |
| `data/derived/` | Primary (v1.1) scope summary, transition matrices (common-eligible and all-computable), pairwise and class-level transitions, disposition audit, 108-pair composition grid, inventory of the 30 documented core pairs, temporal tables `P2_time_split_*_v1.1.csv`, and the ingredient-name match audit (`ingredient_name_match_audit_v1.1.csv`) |
| `data/derived_sensitivity_substring/` | The same five full-space summary tables under the pre-specified substring rule (sensitivity analysis; Supplementary Table S10 of the manuscript) |
| `data/design/` | Reaction-term classification (LEE / Ambiguous / Non-LEE) and the frozen LEE code list |
| `docs/CORRECTION_v1.1_ingredient_matching.md` | What changed between v1.0 and v1.1, with the full before/after list |

## Version history

* **v1.1 (19 December 2026)** — primary ingredient matching changed to a word-boundary
  rule retaining recorded spelling variants (`imidaclopride`, `milbemycine`,
  `praziquantel`); two Safety reports naming other pyrethroids (`Pyrethroid -
  Zetacypermethrin`, `Cypermethrin`) no longer enter permethrin through the substring
  "permethrin". Permethrin ingredient reports: 2,007 → 2,005. All pooled 108-pair core
  classifications and the evidence matrix are unchanged; scope D positives 1,728 → 1,729
  (one non-core pair, permethrin–pneumonia); one core pair (S52, permethrin–elevated
  alanine aminotransferase) changed its W2 four-scope pattern from 0000 to 0010, so the
  stable-pattern set becomes 51 maintained / 29 changed / 15 undecidable. The pre-specified
  substring rule is retained in `data/derived_sensitivity_substring/` and in the v1.0 tag.
* **v1.0 (11 December 2026)** — first archive; pre-specified substring rule throughout.

## Data source

```
Endpoint : https://open.fda.gov/apis/animalandveterinary/event/
Snapshot : official bulk export, 18 November 2026
SHA-256  : 0f6d668a33db05265fae2442c167e26c145578f061029ba5d06ca1710fd36482
```

Download the bulk files from the endpoint, unzip, and point `REAL_INPUT_DIR` in
`code/run_09d_diagnostic_v1.3.py` at the unzipped directory. The script refuses to run on
a directory whose fingerprint does not match the recorded value.

## Reproduction notes

The scripts were executed inside the study's working layout and their paths are kept as
they were: they expect

```
<project>/02_Data_Dictionary/ingredient_mapping.csv
<project>/02_Data_Dictionary/report_type_mapping.csv
<project>/09D_term_consistency/00_design/09D_term_classification_v1.1.csv
<project>/outputs/derived/W1-001/unzipped_clean/
```

The two dictionary files live outside this repository because they are shared with other
sub-projects; the classification table is included. Reproducing the six manuscript tables
end to end therefore needs that layout, whereas `code/verify_reported_numbers.py` needs
nothing but the files in `data/`.

`code/run_09d_diagnostic_v1.3.py` implements the ingredient rule exactly as it was
pre-specified (token as substring, no boundary anchor). The primary analysis of the paper
uses the word-boundary rule; that rerun is `code/recompute_boundary_matching_v13.py`, which
writes the numbers behind `data/derived/` and the `derived_sensitivity_substring/` copies.

Where the scripts and the manuscript disagree about detail, the manuscript is the citable
record; the numbers themselves should agree, and the verifier is the test of that.

## Not included

* The 159 raw ADAE ZIP files (public; see the endpoint above).
* Report-level records and any intermediate file containing individual report identifiers.
* Editor and manuscript-building scripts used to typeset the submission documents.

## Licence

Code: MIT (`LICENSE`). Derived tables: CC BY 4.0 (`LICENSE-DATA.md`).

## Contact

Xiaodong Zu — tewartddzu@gmail.com
