# Report-domain composition and disproportionality screening — analysis code

Code and frozen derived tables for the manuscript:

> *How report-domain composition influences disproportionality screening in veterinary
> pharmacovigilance: an analysis of six antiparasitic ingredients.*

Zu X, Wang X, Zheng Y, Li D, Xu F.

The repository has one job: let a reader check that the counts reported in the paper follow
from the tables, and see how those tables were produced. Raw openFDA files are not
redistributed; they are public and can be downloaded from the endpoint below.

## Quick check (no raw data, no dependencies)

```bash
python code/verify_reported_numbers.py
```

This re-derives every headline number from `data/derived/` with the standard library only:
the four composition-scope totals (1,735 / 1,793 / 1,669 / 1,728), the four net changes
(+58, −66, −65, +59), the within-set components (−7, −97, −88, +12), the newly eligible
positives (65, 31, 23, 47), the cell-arithmetic of each transition matrix, the class-level
sums, and the 70-pair disposition audit (36 SDR changes + 34 computability changes).
It exits 0 only when all identities hold.

## What is here

| Path | Contents |
|---|---|
| `code/run_09d_diagnostic_v1.3.py` | Main pipeline: ingredient and reaction matching, per-scope 2 × 2 tables, ROR with 95% CI, computability / eligibility / positivity rules |
| `code/make_09d_fixture_v1.2.py`, `code/test_09d_suite_v1.1.py` | Synthetic fixture and its test suite (used to check the pipeline before it touched real records) |
| `code/draw_figures_v11.py` | Generates Figures 1–4 from the frozen tables |
| `code/verify_reported_numbers.py` | Standalone verifier described above |
| `data/derived/` | Scope summary, transition matrices (common-eligible and all-computable), class-level decomposition, pair-level disposition audit, 108-pair composition grid |
| `data/design/` | Reaction-term classification (LEE / Ambiguous / Non-LEE) and the frozen LEE code list |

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

The pipeline was executed inside the study's working layout and its paths are kept as they
were: it expects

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
