#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
09-D1 合成夹具生成器 v1.2（代码键 + 八类报告级类别）

与 v1.1 夹具的差别：
  1. 期望值改为**八类互斥穷尽**（三标志位组合），废除 v1.1 的 `neither` 桶；
  2. 补充夹具由 4 份扩到 9 份，显式覆盖 v1.1 无法区分的三种复合情形
     （LEE+Ambiguous、Non-LEE+Ambiguous、三者并存）与"完全无术语"；
  3. 新增双向自检：手写期望值 vs 按夹具规格（RECORDS）独立推导值必须相等，
     防止"改期望值让测试通过"。

主夹具 24 份：14 Safety + 10 Both，核心成分 permethrin(P)/moxidectin(M)。
  每份报告只含 1 个术语，因此八类中只出现 lee_only / non_lee_only / ambiguous_only。

补充夹具 9 份：覆盖八类全部 8 个非零单元，且核心成分配对 a<3（共同集合为 0），
  不干扰主夹具的任何 SDR 判定。

术语全部取自冻结分类表 v1.1，不虚构代码。
"""
import os
import csv
import json

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.dirname(HERE)
OUT_DIR = os.path.join(MODULE, "validation", "fixtures_v12")
TABLE = os.path.join(MODULE, "00_design", "09D_term_classification_v1.1.csv")

SAFETY = "Safety Issue"
BOTH = "Both Safety And Lack Of Expected Effectiveness"

T = {
    "V":   ("334", "Vomiting"),
    "A":   ("654", "Ataxia"),
    "LA":  ("2649", "Lack of efficacy (ectoparasite) - flea"),
    "LB":  ("2649", "Lack of efficacy (flea)"),
    "U":   ("99951", "UNPALATABLE"),
    "D":   ("99941", "DEATH-TREATMENT FAILURE"),
    "AE1": ("3034", "Accidental exposure"),
    "AE2": ("99809", "Accidental exposure"),
}

RECORDS = [
    # --- Safety 14 份 ---
    (1,  SAFETY, ["permethrin"], ["V"]),
    (2,  SAFETY, ["permethrin"], ["V"]),
    (3,  SAFETY, ["permethrin"], ["V"]),
    (4,  SAFETY, ["permethrin"], ["V"]),
    (5,  SAFETY, ["permethrin"], ["A"]),
    (6,  SAFETY, ["moxidectin"], ["V"]),
    (7,  SAFETY, ["moxidectin"], ["LA"]),
    (8,  SAFETY, ["moxidectin"], ["LB"]),   # 同码异名：版本漂移
    (9,  SAFETY, ["moxidectin"], ["LA"]),
    (10, SAFETY, ["moxidectin"], ["A"]),
    (11, SAFETY, ["moxidectin"], ["U"]),
    (12, SAFETY, ["moxidectin"], ["U"]),
    (13, SAFETY, ["moxidectin"], ["U"]),
    (14, SAFETY, ["amoxicillin"], ["A"]),   # 非核心成分
    # --- Both 10 份 ---
    (15, BOTH, ["permethrin"], ["A"]),
    (16, BOTH, ["permethrin"], ["A"]),
    (17, BOTH, ["permethrin"], ["A"]),
    (18, BOTH, ["permethrin"], ["A"]),
    (19, BOTH, ["moxidectin"], ["LA"]),
    (20, BOTH, ["moxidectin"], ["LB"]),     # 同码异名
    (21, BOTH, ["moxidectin"], ["LA"]),
    (22, BOTH, ["permethrin"], ["LA"]),
    (23, BOTH, ["moxidectin"], ["U"]),
    (24, BOTH, ["permethrin"], ["U"]),
]

COMP_RECORDS = [
    ("CMP1", SAFETY, ["permethrin"], ["LA"]),                 # lee_only；同报告同码双名称见下
    ("CMP2", SAFETY, ["permethrin"], ["AE1"]),                # non_lee_only（代码 3034）
    ("CMP3", SAFETY, ["permethrin"], ["AE2"]),                # non_lee_only（代码 99809，不得与 3034 合并）
    ("CMP4", SAFETY, ["moxidectin"], ["D"]),                  # ambiguous_only（99941，S3-b 必须保留）
    ("CMP5", SAFETY, ["amoxicillin"], ["V", "U"]),            # non_lee_amb
    ("CMP6", SAFETY, ["amoxicillin"], ["LA", "V"]),           # mixed
    ("CMP7", SAFETY, ["amoxicillin"], ["LA", "U"]),           # lee_amb
    ("CMP8", SAFETY, ["amoxicillin"], ["LA", "V", "U"]),      # all3
    ("CMP9", SAFETY, ["amoxicillin"], []),                    # no_term
]

# 同报告同码双名称需要单独构造（build_record 按 key 展开会覆盖不了同名情形）
COMP1_EXTRA_NAME = "Lack of efficacy (flea)"

EXPECTED = {
    "_note": "数值由夹具设计手工推导，并与 RECORDS 规格独立推导值双向核对（见 _verify_expected）。",
    "_derivation": {
        "safety_drug_marg": {"permethrin": 5, "moxidectin": 8},
        "safety_rx_marg": {"334": 5, "654": 3, "2649": 3, "99951": 3},
        "both_drug_marg": {"permethrin": 6, "moxidectin": 4},
        "both_rx_marg": {"654": 4, "2649": 4, "99951": 2},
        "broad_drug_marg": {"permethrin": 11, "moxidectin": 12},
        "broad_rx_marg": {"334": 5, "654": 7, "2649": 7, "99951": 5},
        "domain_total": {"Safety": 14, "Both": 10, "Broad": 24},
        "P334_strict": "a=4,b=5-4=1,c=5-4=1,d=14-4-1-1=8 ROR=32 lo=1.561 -> 阳性",
        "P334_broad": "a=4,b=11-4=7,c=5-4=1,d=24-4-7-1=12 ROR=6.857 lo=0.632 -> 阴性 => STRICT_ONLY",
        "M2649_strict": "a=3,b=8-3=5,c=3-3=0,d=6 b*c=0 -> 阴性（守卫）",
        "M2649_broad": "a=6,b=12-6=6,c=7-6=1,d=24-6-6-1=11 ROR=11 lo=1.061 -> 阳性 => BROAD_ONLY",
        "M99951_strict": "a=3,b=8-3=5,c=3-3=0,d=6 b*c=0 -> 阴性",
        "M99951_broad": "a=4,b=12-4=8,c=5-4=1,d=24-4-8-1=11 ROR=5.5 lo=0.513 -> 阴性 => BOTH_NEGATIVE",
        "common": "双口径 a>=3 的配对：(P,334)(M,2649)(M,99951) 共 3 个",
        "S2": "排 2649 -> common 剩 (P,334)(M,99951)=2，翻转仅 (P,334)=1",
        "S3b": "再排 99951 -> common 剩 (P,334)=1，翻转 1（故 I-3b 差值为 0）",
        "d1_Safety": "7/8/9 三份为代码 2649 -> lee_only=3；1-5,6,10,14 为 334/654 -> non_lee_only=8；"
                     "11-13 为 99951 -> ambiguous_only=3；合计 14",
        "d1_Both": "19-22 -> lee_only=4；15-18 -> non_lee_only=4；23-24 -> ambiguous_only=2；合计 10",
    },
    "n_records": 24,
    "n_candidate_pairs": 8,
    "s1_common": 3,
    "s1_flip": 2,
    "s2_common": 2,
    "s2_flip": 1,
    "s3b_common": 1,
    "s3b_flip": 1,
    "d1_Safety": {
        "n_reports": 14,
        "lee_only": 3, "non_lee_only": 8, "mixed": 0,
        "ambiguous_only": 3, "no_term": 0,
        "lee_amb": 0, "non_lee_amb": 0, "all3": 0,
        "n_with_lee": 3, "n_with_non_lee": 8, "n_with_ambiguous": 3,
        "lee_occ": 3, "non_lee_occ": 8, "amb_occ": 3,
    },
    "d1_Both": {
        "n_reports": 10,
        "lee_only": 4, "non_lee_only": 4, "mixed": 0,
        "ambiguous_only": 2, "no_term": 0,
        "lee_amb": 0, "non_lee_amb": 0, "all3": 0,
        "n_with_lee": 4, "n_with_non_lee": 4, "n_with_ambiguous": 2,
        "lee_occ": 4, "non_lee_occ": 4, "amb_occ": 2,
    },
    "d2": {
        "LEE":       {"n_pairs": 1, "BROAD_ONLY_POSITIVE": 1, "BOTH_POSITIVE": 0,
                      "BOTH_NEGATIVE": 0, "STRICT_ONLY_POSITIVE": 0},
        "Non-LEE":   {"n_pairs": 1, "BROAD_ONLY_POSITIVE": 0, "BOTH_POSITIVE": 0,
                      "BOTH_NEGATIVE": 0, "STRICT_ONLY_POSITIVE": 1},
        "Ambiguous": {"n_pairs": 1, "BROAD_ONLY_POSITIVE": 0, "BOTH_POSITIVE": 0,
                      "BOTH_NEGATIVE": 1, "STRICT_ONLY_POSITIVE": 0},
        "ALL":       {"n_pairs": 3, "BROAD_ONLY_POSITIVE": 1, "BOTH_POSITIVE": 0,
                      "BOTH_NEGATIVE": 1, "STRICT_ONLY_POSITIVE": 1},
    },
    "d3": {
        "STRICT_ONLY_POSITIVE": {"n_flips": 1, "LEE": 0, "Non-LEE": 1, "Ambiguous": 0},
        "BROAD_ONLY_POSITIVE":  {"n_flips": 1, "LEE": 1, "Non-LEE": 0, "Ambiguous": 0},
        "ALL_FLIP":             {"n_flips": 2, "LEE": 1, "Non-LEE": 1, "Ambiguous": 0},
    },
    "d4": {
        "S1_original":                    {"n_common": 3, "n_flip": 2, "flip_rate_pct": 66.6667,
                                           "n_LEE_pairs_in_common": 1, "LEE_share_pct": 33.3333},
        "S2_exclude_LEE":                 {"n_common": 2, "n_flip": 1, "flip_rate_pct": 50.0,
                                           "n_LEE_pairs_in_common": 0, "LEE_share_pct": 0.0},
        "S3b_exclude_LEE_and_UNPALATABLE": {"n_common": 1, "n_flip": 1, "flip_rate_pct": 100.0,
                                            "n_LEE_pairs_in_common": 0, "LEE_share_pct": 0.0},
    },
}

COMPLEMENT = {
    "_note": "分支夹具：八类全覆盖 + 同码异名 + 同名异码 + 99941 保留性。",
    "_derivation": {
        "CMP1": "P + [2649 名A, 2649 名B] -> 按代码 lee_occ=1；按名称会得 2（版本漂移重复计数）",
        "CMP2": "P + 3034 Accidental exposure -> 配对 (permethrin,3034)",
        "CMP3": "P + 99809 Accidental exposure -> 配对 (permethrin,99809)，不得与 3034 合并",
        "CMP4": "M + 99941 DEATH-TREATMENT FAILURE -> S3-b 必须保留（仅排 99951）",
        "CMP5": "amoxicillin + [334, 99951] -> non_lee_amb（v1.1 会落进 neither）",
        "CMP6": "amoxicillin + [2649, 334] -> mixed",
        "CMP7": "amoxicillin + [2649, 99951] -> lee_amb（v1.1 会落进 lee_only）",
        "CMP8": "amoxicillin + [2649, 334, 99951] -> all3（v1.1 会落进 mixed）",
        "CMP9": "amoxicillin + [] -> no_term",
        "pairs": "(P,2649)(P,3034)(P,99809)(M,99941) = 4，全部 a<3 故共同集合 0",
        "sum": "1+2+1+1+1+1+1+1 = 9 = n_reports",
    },
    "n_records": 9,
    "n_candidate_pairs": 4,
    "s1_common": 0,
    "s3b_common": 0,
    "distinct_codes": 7,
    "d1_Safety": {
        "n_reports": 9,
        "lee_only": 1, "non_lee_only": 2, "mixed": 1,
        "ambiguous_only": 1, "no_term": 1,
        "lee_amb": 1, "non_lee_amb": 1, "all3": 1,
        "n_with_lee": 4, "n_with_non_lee": 5, "n_with_ambiguous": 4,
        "lee_occ": 4, "non_lee_occ": 5, "amb_occ": 4,
    },
}


def build_record(rid, rtype, ings, term_keys):
    uid = rid if isinstance(rid, str) else "09D1%05d" % rid
    return {
        "unique_aer_id_number": uid,
        "type_of_information": rtype,
        "drug": [{"active_ingredients": [{"name": n} for n in ings]}],
        "reaction": [{"veddra_term_code": T[k][0], "veddra_term_name": T[k][1],
                      "veddra_version": "18"} for k in term_keys],
        # 动物数固定写入但 09-D 不使用（仅证明程序不依赖它）
        "number_of_animals_affected": 1,
    }


def derive_d1(records, code2cls, domain_of):
    """按夹具规格（记录清单）独立推导 D1，仅用于与手写期望值对账。

    刻意不复用主程序的任何代码：这里直接对规格表做集合运算。
    """
    cells = {(1, 0, 0): "lee_only", (0, 1, 0): "non_lee_only", (1, 1, 0): "mixed",
             (0, 0, 1): "ambiguous_only", (0, 0, 0): "no_term",
             (1, 0, 1): "lee_amb", (0, 1, 1): "non_lee_amb", (1, 1, 1): "all3"}
    out = {}
    for rid, rtype, _ings, keys in records:
        dom = domain_of(rtype)
        codes = {T[k][0] for k in keys}
        L = int(any(code2cls[c] == "LEE" for c in codes))
        N = int(any(code2cls[c] == "Non-LEE" for c in codes))
        A = int(any(code2cls[c] == "Ambiguous" for c in codes))
        c = out.setdefault(dom, {})
        c["n_reports"] = c.get("n_reports", 0) + 1
        cell = cells[(L, N, A)]
        c[cell] = c.get(cell, 0) + 1
        c["n_with_lee"] = c.get("n_with_lee", 0) + L
        c["n_with_non_lee"] = c.get("n_with_non_lee", 0) + N
        c["n_with_ambiguous"] = c.get("n_with_ambiguous", 0) + A
        c["lee_occ"] = c.get("lee_occ", 0) + len({x for x in codes if code2cls[x] == "LEE"})
        c["non_lee_occ"] = c.get("non_lee_occ", 0) + len({x for x in codes if code2cls[x] == "Non-LEE"})
        c["amb_occ"] = c.get("amb_occ", 0) + len({x for x in codes if code2cls[x] == "Ambiguous"})
    for c in out.values():
        for k in ("lee_only", "non_lee_only", "mixed", "ambiguous_only", "no_term",
                  "lee_amb", "non_lee_amb", "all3", "n_with_lee", "n_with_non_lee",
                  "n_with_ambiguous", "lee_occ", "non_lee_occ", "amb_occ"):
            c.setdefault(k, 0)
    return out


def _domain_of(t):
    if not t:
        return "Missing"
    s = str(t).strip().lower()
    if s == "safety issue":
        return "Safety"
    if "both safety and lack of expected effectiveness" in s:
        return "Both"
    if "defect" in s:
        return "Defect"
    if "lack of expected effectiveness" in s or s.startswith("loee"):
        return "LOEE"
    if s in ("other", "other issue"):
        return "Other"
    return "Missing"


def main():
    with open(TABLE, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    code2cls = {r["reaction_code"]: r["classification"] for r in rows}
    used = {T[k][0] for k in T}
    missing = used - set(code2cls)
    if missing:
        raise SystemExit("夹具代码不在分类表中: %s" % sorted(missing))

    # ---- 双向自检：手写期望值 vs 规格独立推导 ----
    main_derived = derive_d1(RECORDS, code2cls, _domain_of)
    for dom in ("Safety", "Both"):
        hand, dv = EXPECTED["d1_%s" % dom], main_derived.get(dom, {})
        for k, v in hand.items():
            if dv.get(k, 0) != v:
                raise SystemExit("[自检失败] 主夹具 d1_%s.%s 手写=%s 推导=%s"
                                 % (dom, k, v, dv.get(k, 0)))
        if sum(dv[k] for k in ("lee_only", "non_lee_only", "mixed", "ambiguous_only",
                               "no_term", "lee_amb", "non_lee_amb", "all3")) != dv["n_reports"]:
            raise SystemExit("[自检失败] 主夹具 d1_%s 八类之和不等于报告数" % dom)

    comp_derived = derive_d1(COMP_RECORDS, code2cls, _domain_of)["Safety"]
    hand = COMPLEMENT["d1_Safety"]
    for k, v in hand.items():
        if comp_derived.get(k, 0) != v:
            raise SystemExit("[自检失败] 补充夹具 d1_Safety.%s 手写=%s 推导=%s"
                             % (k, v, comp_derived.get(k, 0)))
    if sum(comp_derived[k] for k in ("lee_only", "non_lee_only", "mixed", "ambiguous_only",
                                     "no_term", "lee_amb", "non_lee_amb", "all3")) != hand["n_reports"]:
        raise SystemExit("[自检失败] 补充夹具八类之和不等于报告数")
    if comp_derived["n_reports"] != COMPLEMENT["n_records"]:
        raise SystemExit("[自检失败] 补充夹具记录数不符")

    # ---- 落盘 ----
    os.makedirs(OUT_DIR, exist_ok=True)
    recs = [build_record(*r) for r in RECORDS]
    with open(os.path.join(OUT_DIR, "part_1.json"), "w", encoding="utf-8") as f:
        json.dump({"results": recs[:12]}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT_DIR, "part_2.json"), "w", encoding="utf-8") as f:
        json.dump({"results": recs[12:]}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT_DIR, "expected.json"), "w", encoding="utf-8") as f:
        json.dump(EXPECTED, f, ensure_ascii=False, indent=2)

    cdir = os.path.join(OUT_DIR, "complement")
    os.makedirs(cdir, exist_ok=True)
    crecs = [build_record(*r) for r in COMP_RECORDS]
    # CMP1 追加同码第二名称（模拟同一报告内跨版本名称并存）
    crecs[0]["reaction"].append({
        "veddra_term_code": T["LA"][0], "veddra_term_name": COMP1_EXTRA_NAME,
        "veddra_version": "9"})
    with open(os.path.join(cdir, "cmp.json"), "w", encoding="utf-8") as f:
        json.dump({"results": crecs}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(cdir, "expected_complement.json"), "w", encoding="utf-8") as f:
        json.dump(COMPLEMENT, f, ensure_ascii=False, indent=2)

    print("fixtures_v12 written: 24 records + %d complement records; 双向自检 PASS"
          % len(crecs), flush=True)


if __name__ == "__main__":
    main()
