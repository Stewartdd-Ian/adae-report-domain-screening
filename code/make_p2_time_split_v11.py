# -*- coding: utf-8 -*-
"""make_p2_v11.py — corrected P2 outputs (primary ingredient matching) written as new files;
the frozen P2 v1.0 files are not modified."""
import os, csv, json, shutil
from collections import Counter, defaultdict

BASE = r"D:/Workdata/Research project/3.Veterinary_Intelligence/09_Full_Scope_Screening/09D_term_consistency"
RVS = os.path.join(BASE, "submission", "5.Research in Veterinary Science（RVS）")
WORK = os.path.join(RVS, "_work", "v13_recompute")
P2 = os.path.join(BASE, "P2_time_stratification")
res = json.load(open(os.path.join(WORK, "recompute_results.json"), encoding="utf-8"))
crows = json.load(open(os.path.join(WORK, "p2_core_rows_v13.json"), encoding="utf-8"))
p2rows = list(csv.DictReader(open(os.path.join(P2, "P2_time_split_pairs_v1.0.csv"), encoding="utf-8-sig")))
p1c = {r["core_id"]: r for r in csv.DictReader(open(os.path.join(BASE, "P1_external_evidence", "P1c_core108_evidence_matrix_v1.1.csv"), encoding="utf-8-sig"))}
corr = {r["core_id"]: r for r in crows["corr"]}
orig = {r["core_id"]: r for r in crows["orig"]}

# ---- per-pair v1.1
out_rows = []
q1 = Counter(); q2 = Counter(); q2det = Counter(); q2grp = defaultdict(Counter); q2detgrp = defaultdict(Counter)
for r in p2rows:
    cid = r["core_id"]; p = r["pattern_ABCD_pooled"]; o = corr[cid]; sg = r["state_group"]
    row = dict(r)
    for sc in "ABCD":
        row[f"W2_a_{sc}"] = str(o[f"W2_a_{sc}"])
    for k in ("W2_computable_ABCD", "W2_eligible_ABCD", "W2_pattern_ABCD", "W2_internal_state"):
        row[k] = str(o[k])
    row["W2_matches_pooled"] = str(o["W2_matches_pooled"])
    # Q1 / Q2 categories
    if sg == "flipped":
        # unchanged categories (verified identical patterns)
        q1[row["Q1_category"]] += 1
        for w in ("W1", "W2"):
            assert o[f"{w}_pattern_ABCD"] == r[f"{w}_pattern_ABCD"], (cid, w)
        row["Q1_category"] = r["Q1_category"]; row["Q1_detail"] = r["Q1_detail"]
    else:
        p1, d1 = o["W1_pattern_ABCD"], bool(o["W1_decidable"])
        p2_, d2 = o["W2_pattern_ABCD"], bool(o["W2_decidable"])
        if not (d1 and d2):
            cat, det = "window_undecidable", "window_undecidable"
        else:
            m1 = p1 == p; m2 = p2_ == p
            cat = "both_maintain_pooled" if (m1 and m2) else "at_least_one_window_changed"
            det = ("both_maintain" if (m1 and m2) else
                   ("W1_changed_only" if (not m1 and m2) else
                    ("W2_changed_only" if (m1 and not m2) else "both_changed")))
        row["Q2_category"] = cat; row["Q2_detail"] = det
        q2[cat] += 1; q2det[det] += 1
        grp = ("LEE: " + p1c[cid]["evidence_level"]) if p1c[cid]["class"] == "LEE-coded" else ("Non-LEE: " + p1c[cid]["matrix_category"])
        q2grp[grp][cat] += 1; q2detgrp[grp][det] += 1
    out_rows.append(row)

out_csv = os.path.join(P2, "P2_time_split_pairs_v1.1.csv")
with open(out_csv, "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(p2rows[0].keys()))
    w.writeheader(); w.writerows(out_rows)
print("wrote", out_csv, len(out_rows))

# ---- summary v1.1
rows = []
def add(sec, group, item, n="", den="", pct="", note=""):
    rows.append({"section": sec, "group": group, "item": item, "n": n, "denominator": den, "pct": pct, "note": note})

# Q1 (unchanged)
add("Q1", "all", "core_flipped_pairs", 13, 13, "100.0000", "核心 108 中冻结状态为 flipped 的 13 对")
for cat in ["both_windows_flipped", "W1_only_flipped", "W2_only_flipped", "both_constant_same",
            "both_constant_direction_different", "window_undecidable"]:
    n = q1.get(cat, 0)
    add("Q1", "category", cat, n, 13, "%.4f" % (100.0 * n / 13), "")

# Q2 by stratum/category (same display as Table 6)
groups = ["Non-LEE: Direct ADR", "Non-LEE: Partial/indirect", "Non-LEE: Not identified",
          "Non-LEE: Outcome-context", "Non-LEE subtotal", "LEE: Externally concordant",
          "LEE: Not identified", "LEE subtotal"]
# build group counters including subtotals
grp_cnt = {}
for g in groups:
    if g == "Non-LEE subtotal":
        c = Counter(); d = Counter()
        for k in ["Non-LEE: Direct ADR", "Non-LEE: Partial/indirect", "Non-LEE: Not identified", "Non-LEE: Outcome-context"]:
            c.update(q2grp[k]); d.update(q2detgrp[k])
        grp_cnt[g] = (c, d)
    elif g == "LEE subtotal":
        c = Counter(); d = Counter()
        for k in ["LEE: Externally concordant", "LEE: Not identified"]:
            c.update(q2grp[k]); d.update(q2detgrp[k])
        grp_cnt[g] = (c, d)
    else:
        grp_cnt[g] = (q2grp[g], q2detgrp[g])

add("Q2", "ALL", "stable_pairs", 95, 95, "100.0000", "四口径稳定核心对（P1c v1.1）；按证据层与类别分组，与正文 Table 6 一致")
for g in groups:
    c, d = grp_cnt[g]
    n = sum(c.values())
    add("Q2", g, "class_total", n, 95, "%.4f" % (100.0 * n / 95), "")
    for cat in ["both_maintain_pooled", "at_least_one_window_changed", "window_undecidable"]:
        k = c.get(cat, 0)
        add("Q2", g, cat, k, n, "%.4f" % (100.0 * k / n) if n else "", "")
    for det in ["W1_changed_only", "W2_changed_only", "both_maintain", "window_undecidable"]:
        if d.get(det, 0):
            add("Q2", g, "detail:" + det, d[det], n, "%.4f" % (100.0 * d[det] / n), "")
    if g in ("Non-LEE subtotal", "LEE subtotal"):
        for det in ["W1_changed_only", "W2_changed_only"]:
            pass
add("Q2", "ALL", "both_maintain_pooled", q2["both_maintain_pooled"], 95, "%.4f" % (100.0 * q2["both_maintain_pooled"] / 95), "")
add("Q2", "ALL", "at_least_one_window_changed", q2["at_least_one_window_changed"], 95, "%.4f" % (100.0 * q2["at_least_one_window_changed"] / 95), "")
add("Q2", "ALL", "window_undecidable", q2["window_undecidable"], 95, "%.4f" % (100.0 * q2["window_undecidable"] / 95), "")

# Q3
qo = res["q3"]["orig"]; qc = res["q3"]["corr"]
add("Q3", "meta", "date_list_records", 10, "", "", "列表型日期取最早值；每条只入一窗")
add("Q3", "meta", "date_missing_records", 83, "", "", "无日期字段，两窗均不归入")
add("Q3", "meta", "records_total", 1378854, "", "", "W1+W2+无日期")
for w in ("W1", "W2"):
    q = qc[w]
    add("Q3", w, "window_records", 563089 if w == "W1" else 815682, "", "", "记录数（按最早日期规则）")
    add("Q3", w, "N_scope_A", q["N_A"], "", "", "Safety only 域报告数")
    add("Q3", w, "N_scope_B", q["N_B"], "", "", "Safety+Both 域报告数")
    for k in ("n_observed_pairs", "n_strict_evaluable_pairs", "n_broad_evaluable_pairs",
              "n_common", "n_common_both_computable", "BOTH_POSITIVE", "BOTH_NEGATIVE",
              "STRICT_ONLY_POSITIVE", "BROAD_ONLY_POSITIVE", "N_flip"):
        add("Q3", w, k, q[k], "", "", "重算值（主分析口径，边界匹配）")
    add("Q3", w, "P_flip_pct", q["N_flip"], q["n_common"], "%.4f" % q["P_flip_pct"], "重算值；描述性，不做检验")
qp = qc["POOLED"]
add("Q3", "pooled_primary", "N_common", qp["n_common"], "", "", "主分析口径（修正匹配）共同集合；重算值")
add("Q3", "pooled_primary", "N_flip", qp["N_flip"], qp["n_common"], "%.4f" % qp["P_flip_pct"], "重算值；描述性，不做检验")
# also keep substring sensitivity reference rows
add("Q3", "pooled_substring_frozen", "N_common", qo["POOLED"]["n_common"], "", "", "原字符串口径（冻结核对）：7,000 共同集合")
add("Q3", "pooled_substring_frozen", "N_flip", qo["POOLED"]["N_flip"], qo["POOLED"]["n_common"], "%.4f" % qo["POOLED"]["P_flip_pct"], "原字符串口径（冻结核对）")
for w in ("W1", "W2"):
    add("Q3", f"{w}_substring_frozen", "N_common", qo[w]["n_common"], "", "", "原字符串口径（冻结核对）")
    add("Q3", f"{w}_substring_frozen", "N_flip", qo[w]["N_flip"], qo[w]["n_common"], "%.4f" % qo[w]["P_flip_pct"], "原字符串口径（冻结核对）")

out_sum = os.path.join(P2, "P2_time_split_summary_v1.1.csv")
with open(out_sum, "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["section", "group", "item", "n", "denominator", "pct", "note"])
    w.writeheader(); w.writerows(rows)
print("wrote", out_sum, len(rows))
print("Q1", dict(q1)); print("Q2", dict(q2), dict(q2det))
for g in groups: print(g, sum(grp_cnt[g][0].values()), dict(grp_cnt[g][0]), dict(grp_cnt[g][1]))
for w in ("W1", "W2", "POOLED"):
    print(w, qc[w])

# ---- copy to RVS as Supplementary Data S3 v1.1
shutil.copyfile(out_csv, os.path.join(RVS, "Supplementary_Data_S3_P2_time_split_pairs_v1.1.csv"))
print("copied S3 v1.1")
