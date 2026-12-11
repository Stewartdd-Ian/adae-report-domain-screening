#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
09-D 报告域与反应术语一致性诊断分析 —— 主程序 v1.3

授权依据：《ADAE 09-D2 正式全库术语分类诊断 —— 授权书 v1.1（最终冻结版）》
          §七 7.1 M1–M7（D2-0 程序最小解锁）
          《ADAE 09-D1 程序加固与验收授权书 v1.0》C3 / C4（沿用，不改）

v1.3 相对 v1.2 的变更（v1.2 原文件逐字节保留，本文件为独立新版本）：
  M1 real 模式受控解锁：--auth-record 校验授权书 SHA / 程序自 SHA / 分类表 SHA /
     输入聚合指纹四项 + stage / scopes 封闭映射 + nonce；缺省（无记录）仍 die。
  M2 real 模式 --class-table 任何显式传入即 STOP（含冻结路径本身）。
  M3 01 表增四行：class_table_override / class_table_path /
     ingredient_unmapped / reaction_unmapped（仅记录，不参与计算）。
  M4 版本串统一为 v1.3（修正 v1.2 两处误写 "v1.1"：argparse 描述、07 报告正文）。
  M5 合成回归：20 项 + 互锁专项；v1.2 与 v1.3 在 v1.2 夹具上 6 个 CSV 逐位一致
     （剔除 M3 四行后比对）。
  M6 real 模式按授权记录 scopes 门控【结果落盘】：05 只写已放行情景行；
     06 中依赖未放行情景的恒等式记 DEFERRED 且不写观测值；08 只列已放行情景。
     synthetic 模式 scopes 恒为三情景，输出与 v1.2 逐位一致。
  M7 唯一正式入口防护：四项冻结常量硬编码、无环境变量/配置覆盖、无 --skip-auth
     类旁路参数；扫描前检查输入目录，命中冻结真实目录或 >=159 个 JSON 时，
     无论 --mode 取值都强制走 real 授权路径（封堵 synthetic 读全库的旁路 G11）。

【不变量】统计计算逻辑逐字未改：signal() / build_2x2 / domain_of / D1_CELL
  八类聚合 / 15 条恒等式公式 / 四格重建 / 三情景单次扫描累积，全部与 v1.2 相同。
  M6 只裁剪落盘，不改变任何公式、判定与聚合；I-0 的判定语义亦保持 v1.2 原样。

与 v1.0 的差异（v1.0 原文件保留不动；以下为 v1.2 已完成的修订，v1.3 全部继承）：
  1. 术语身份：`veddra_term_code` 为唯一键；名称仅用于①占位符排除（继承 Stage 4
     冻结口径）②展示与审计。同一代码的多个名称变体自动合并为一条。
  2. 术语划分：`LEE` / `Non-LEE` / `Ambiguous` 三值互斥；`Unclassified` 不是分类值，
     而是运行时完整性告警——出现表外代码立即 STOP，**不**自动归入 Non-LEE。
  3. 情景：S1 / S2（排 LEE）/ **S3-b**（S2 再排 `UNPALATABLE`，代码 99951）。
     `DEATH-TREATMENT FAILURE`（99941）保持 Ambiguous 且**不**被排除。
  4. D1 结构（v1.2 修订）：三个独立标志位（是否含 LEE / 是否含 Non-LEE / 是否含
     Ambiguous）→ **八个互斥且穷尽的报告级类别**。v1.1 的 `neither` 桶把"仅含
     Ambiguous"与"完全无术语"合并，等于让 Ambiguous 冒充"无术语"，已废除。
  5. 去重报告数：按 `unique_aer_id_number` **真实去重**，不以主键唯一性假设代替。
  6. 恒等式：I-3b、I-7/I-7b/I-7c/I-7d、**I-8**（分类表完整性）、**I-9**（S3-b 单术语性质）。
  7. 分类表路径：real 模式**固定常量**，不接受 `--class-table` 覆盖；仅 synthetic 可覆盖。

冻结继承（与 Stage 4 严格一致，不得改动）：
  - SDR 判定：importlib 加载 `scripts/07_sensitivity/run_sensitivity.py` 的 `signal()`
  - 域映射：同源 `domain_of()` / `TYPE2DOMAIN`
  - 四格：与 Stage 4 等价实现（`build_2x2`）
  - 术语过滤：`name != "" and name.lower() not in ("unknown","none")`（逐字继承）

设计要点（不得更改，见方案 v1.2 §3 D4 / §6）：
  - S2 / S3-b 只剔除术语的事件维度资格，【不删除报告】。一份仅含 LEE 术语的报告在
    2x2 中落入 b 格（有暴露、无该临床事件），删除它会人为压缩分母。
  - 由此可证：S2 下非 LEE 配对、S3-b 下非 99951 配对的四格与判定，与前一情景逐格相同。

红线：incidence / risk / causal / 动物负担 / 药物排名 / 逐配对明细 —— 全部禁止。
"""
import os
import sys
import csv
import json
import glob
import hashlib
import argparse
import importlib.util
from collections import defaultdict, Counter
from datetime import datetime

# ----------------------------------------------------------------------------
# 路径与冻结锚点
# ----------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.dirname(HERE)
SCREEN = os.path.dirname(MODULE)
ROOT = os.path.dirname(SCREEN)

FROZEN_SCRIPT = os.path.join(ROOT, "scripts", "07_sensitivity", "run_sensitivity.py")
DICT_DIR = os.path.join(ROOT, "02_Data_Dictionary")
ING_CSV = os.path.join(DICT_DIR, "ingredient_mapping.csv")
RTYPE_CSV = os.path.join(DICT_DIR, "report_type_mapping.csv")
CLASS_TABLE = os.path.join(MODULE, "00_design", "09D_term_classification_v1.1.csv")
STAGE4_SCOPE = os.path.join(SCREEN, "results", "02_scope_counts.csv")

FROZEN_HASH = {
    FROZEN_SCRIPT: "36bb13f4927e89b1623052527f9be9796030d44b296e245b2ee2a9968439f87b",
    ING_CSV:       "967f63fc46ec449f4e77539ba1817cb8e4b2c10c9b2f5c63e61ff21ba46ce8ff",
    RTYPE_CSV:     "4f5da3e60213c603f0c1bf893a58ca1b3136b2aed1a2e02cc72cfff2ce5ce1a1",
}

# 分类表冻结锚点（09D0R_manifest_sha256.md「冻结锚点：分类表」）
CLASS_SHA256 = "44b2315b02803d2bc9d01bfee4d3f6bc5b5869a431166c954f8fb5e0c158b031"
CLASS_ROWS = 3123

# ----------------------------------------------------------------------------
# D2 授权互锁常量（M1 / M7）。硬编码，不提供任何环境变量 / 配置 / CLI 覆盖通道。
# ----------------------------------------------------------------------------
# 授权书 v1.1 最终冻结版 SHA-256（登记于 09D2_authorization_freeze_v1.0.md）
AUTH_SHA256 = "779d0f58700333a19278d588d773ada97c6cff4d4908ecc85b65d907790f0cee"
# 159 个 clean JSON 的聚合指纹（09D0_manifest_sha256.md；定义见下）
INPUT_FINGERPRINT = "2790a81a678f1c11c14ddcbe24e085783f99a907b498f966f6a817a5f8fcfc45"
REAL_INPUT_DIR = os.path.join(ROOT, "outputs", "derived", "W1-001", "unzipped_clean")

# stage -> scopes 封闭映射（授权书 §三 3.4.1）。不接受凭证自带任意情景列表。
STAGE_SCOPES = {
    "D2-0": [],
    "D2-1": ["S1"],
    "D2-2": ["S1", "S2"],
    "D2-3": ["S1", "S2", "S3b"],
    "D2-4": ["S1", "S2", "S3b"],
}
ALL_SCOPES = ["S1", "S2", "S3b"]
# 依赖 S2 / S3b 的恒等式（M6：未放行时记 DEFERRED，不写观测值）
ID_NEEDS_S2 = {"I-2", "I-3", "I-3b", "I-9", "I-10"}
ID_NEEDS_S3B = {"I-3b", "I-9", "I-10"}
AUTH_KEYS = {"authorization_sha256", "program_sha256", "class_table_sha256",
             "input_fingerprint", "stage", "scopes", "record_nonce", "issued_at"}

# D1 报告级类别：由三个独立标志位 (L, N, A) 唯一确定，八类互斥且穷尽。
# 不接受任何优先级折叠——含 Ambiguous 的复合报告单列，不并入 lee_only / non_lee_only。
D1_CELL = {
    (1, 0, 0): "lee_only",
    (0, 1, 0): "non_lee_only",
    (1, 1, 0): "mixed",
    (0, 0, 1): "ambiguous_only",
    (0, 0, 0): "no_term",
    (1, 0, 1): "lee_amb",
    (0, 1, 1): "non_lee_amb",
    (1, 1, 1): "all3",
}
D1_CELLS = list(D1_CELL.values())
VALID_CLASS = ("LEE", "Non-LEE", "Ambiguous")
TERM_CLASSES = ["LEE", "Non-LEE", "Ambiguous"]

UNPALATABLE_CODE = "99951"          # S3-b 唯一额外排除项
DEATH_TF_CODE = "99941"             # 必须保留，仅作断言展示

REAL_ANCHORS = {"n_files": 159, "n_records": 1378854}

DROP_NAMES = {"", "unknown", "none"}   # 逐字继承 Stage 4 / D0 的占位符过滤

OUTPUT_WHITELIST = [
    "01_09d_input_integrity.csv",
    "02_09d_d1_report_term_cross.csv",
    "03_09d_d2_common_by_term_class.csv",
    "04_09d_d3_flip_by_term_class.csv",
    "05_09d_d4_scenario_comparison.csv",
    "06_09d_identity_checks.csv",
    "07_09d_validation_report.md",
    "08_09d_summary_report.md",
]
CSV_ROW_LIMIT = {n: 60 for n in OUTPUT_WHITELIST if n.endswith(".csv")}
SERIALIZABLE_EXT = (".csv", ".json", ".parquet", ".tsv", ".pkl", ".pickle", ".feather")

LEE_SUBSTR08A = ("lack of efficacy", "lack of expected", "ineffective",
                 "unpalatable", "efficacy", "resistance", "not effective")

DOMAINS_D1 = ["Safety", "Both", "Defect", "LOEE", "Other", "Missing"]
DOM_IDX = {d: i for i, d in enumerate(DOMAINS_D1)}
SDR_STATES = ["BOTH_POSITIVE", "BOTH_NEGATIVE", "STRICT_ONLY_POSITIVE", "BROAD_ONLY_POSITIVE"]

SCENARIOS = (("S1", "S1_original"), ("S2", "S2_exclude_LEE"), ("S3b", "S3b_exclude_LEE_and_UNPALATABLE"))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def die(msg):
    print("[STOP] " + msg, flush=True)
    sys.exit(2)


def validate_auth_record(path):
    """M1：real 模式授权记录校验。任一缺失 / 为空 / 不匹配即 die；返回 (stage, scopes)。

    记录须由门禁脚本生成（授权书 §三 3.4.2 第 5 条），不得手写。
    程序自哈希使任何改动 v1.3 的行为都会令凭证失配。
    """
    if not path or not os.path.isfile(path):
        die("real 模式需单独执行授权（D2）：缺少 --auth-record 授权记录，或文件不存在。")
    try:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
    except Exception as e:
        die("授权记录解析失败：%s" % e)
    if not isinstance(rec, dict) or set(rec) != AUTH_KEYS:
        die("授权记录字段集不合法（须且仅须 8 个字段）；不得手写或增删字段。")
    four = [
        ("authorization_sha256", AUTH_SHA256, rec.get("authorization_sha256")),
        ("program_sha256", sha256(os.path.abspath(__file__)), rec.get("program_sha256")),
        ("class_table_sha256", CLASS_SHA256, rec.get("class_table_sha256")),
        ("input_fingerprint", INPUT_FINGERPRINT, rec.get("input_fingerprint")),
    ]
    for name, expect, got in four:
        if not got or got != expect:
            die("授权记录四项绑定失败：%s 缺失 / 为空 / 不匹配。" % name)
    for name in ("record_nonce", "issued_at"):
        if not rec.get(name):
            die("授权记录 %s 缺失或为空。" % name)
    stage = rec.get("stage")
    if stage not in STAGE_SCOPES or stage == "D2-0":
        die("授权记录 stage 非法：D2-0 门禁凭证不得解锁 real 分析；stage=%r" % stage)
    scopes = rec.get("scopes")
    if not isinstance(scopes, list) or scopes != STAGE_SCOPES[stage]:
        die("授权记录 scopes 与 stage 的封闭映射不一致，或自带越界情景列表。")
    return stage, scopes


def guard_input_scope(input_dir, mode, auth_ok):
    """M7：封堵 synthetic 读全库的第二入口。必须在任何扫描之前调用。"""
    files = glob.glob(os.path.join(input_dir, "*.json"))
    is_real_dir = os.path.abspath(input_dir) == os.path.abspath(REAL_INPUT_DIR)
    is_full = len(files) >= REAL_ANCHORS["n_files"]
    if (is_real_dir or is_full) and (mode != "real" or not auth_ok):
        die("检测到全库输入（目录=%s, json=%d）但未经 real 授权；"
            "synthetic 模式不得用于全库数据，禁止绕过授权互锁。" % (input_dir, len(files)))
    return len(files)


def apply_scope_gate(identities, scopes):
    """M6 纯函数：按 scopes 裁剪恒等式表。未放行项记 DEFERRED 且不写观测值。

    只作用于落盘内容，不改变任何公式、判定与聚合。
    """
    if set(scopes) == set(ALL_SCOPES):
        return [list(x) for x in identities]
    need = set()
    if "S2" not in scopes:
        need |= ID_NEEDS_S2
    if "S3b" not in scopes:
        need |= ID_NEEDS_S3B
    out = []
    for ident, desc, obs, exp, result in identities:
        if ident in need:
            out.append([ident, desc + "（未放行，DEFERRED）",
                        "DEFERRED", "DEFERRED", "DEFERRED"])
        else:
            out.append([ident, desc, obs, exp, result])
    return out


def check_frozen_assets():
    bad = []
    for path, expect in FROZEN_HASH.items():
        if not os.path.isfile(path):
            bad.append("missing " + os.path.basename(path))
        elif sha256(path) != expect:
            bad.append("hash mismatch " + os.path.basename(path))
    if bad:
        die("冻结资产校验失败：" + "; ".join(bad))
    return True


def load_frozen_module():
    spec = importlib.util.spec_from_file_location("frozen_sensitivity_09d", FROZEN_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ----------------------------------------------------------------------------
# C1 内联：分类表加载与启动校验
#   与独立校验器 check_class_table_09d1.py **各自实现**，结论须一致（测试项 T-C1）。
# ----------------------------------------------------------------------------
def load_class_table(path):
    """按 reaction_code 建键。返回 (cls_map, name_map, variants_map, stats)。

    cls_map:      code -> classification
    name_map:     code -> 规范名（仅展示）
    variants_map: code -> 该代码在表中的全部名称变体（仅诊断对照用）
    启动即校验 SHA-256 / 行数 / 主键唯一 / 分类值合法；任一不符即 STOP。
    """
    if not os.path.isfile(path):
        die("分类表不存在: " + path)

    digest = sha256(path)
    if digest != CLASS_SHA256:                      # I-8 (a)
        die("分类表 SHA-256 与冻结锚点不符: %s" % digest)

    cls_map, name_map, variants_map = {}, {}, {}
    dup, bad_cls = [], set()
    n = 0
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            n += 1
            code = (row.get("reaction_code") or "").strip()
            cls = (row.get("classification") or "").strip()
            if not code:
                die("分类表存在空 reaction_code（第 %d 行）" % n)
            if code in cls_map:                     # I-8 (b)
                dup.append(code)
            if cls not in VALID_CLASS:              # I-8 (c)
                bad_cls.add(cls or "<empty>")
            cls_map[code] = cls
            name_map[code] = (row.get("reaction_name") or "").strip()
            raw_v = (row.get("name_variants") or "").strip()
            variants_map[code] = [v.strip() for v in raw_v.split("|") if v.strip()] or [name_map[code]]

    if n != CLASS_ROWS:
        die("分类表行数 %d != %d" % (n, CLASS_ROWS))
    if dup:
        die("分类表主键重复: " + ", ".join(dup[:5]))
    if bad_cls:
        die("分类表存在非法分类值: " + ", ".join(sorted(bad_cls)))
    if cls_map.get(UNPALATABLE_CODE) != "Ambiguous":
        die("锚点校验失败: %s 应为 Ambiguous" % UNPALATABLE_CODE)
    if cls_map.get(DEATH_TF_CODE) != "Ambiguous":
        die("锚点校验失败: %s 应为 Ambiguous" % DEATH_TF_CODE)

    stats = {"rows": n, "sha256": digest, "n_lee": sum(1 for v in cls_map.values() if v == "LEE")}
    return cls_map, name_map, variants_map, stats


def scan_substr08a_divergence(cls_map, variants_map):
    """诊断对照：08A 七子串规则 vs 冻结表分类，仅输出分歧计数。

    08A 规则作用在**名称**上，且真实 pipeline 对同一代码的任一名称变体命中即算命中，
    因此这里遍历该代码在分类表中的全部名称变体（不是只看规范名）。
    **不参与任何情景计算**（方案 v1.1 §4.2）。
    """
    diverged = []
    for code, cls in cls_map.items():
        hit = any(any(t in v.lower() for t in LEE_SUBSTR08A) for v in variants_map.get(code, []))
        by_rule = "LEE" if hit else "Non-LEE"
        if (cls == "LEE") != (by_rule == "LEE"):
            diverged.append(code)
    return {"n_disagree": len(diverged), "codes": sorted(diverged)}


# ----------------------------------------------------------------------------
# 四格与判定（与 Stage 4 等价，不改）
# ----------------------------------------------------------------------------
def build_2x2(a, drug_tot, rx_tot, domain_total):
    b = drug_tot - a
    c = rx_tot - a
    d = domain_total - a - b - c
    if min(a, b, c, d) < 0:
        d = max(domain_total - drug_tot - rx_tot + a, 0)
    return a, b, c, d


def signal_bool(signal, a, b, c, d):
    if b * c == 0:
        return False
    return bool(signal(a, b, c, d)[0])


# ----------------------------------------------------------------------------
# 扫描
# ----------------------------------------------------------------------------
def scan_input(input_dir, frozen, mode, cls_map, stats):
    files = sorted(glob.glob(os.path.join(input_dir, "*.json")))
    if not files:
        die("输入目录无 JSON: " + input_dir)
    if mode == "real" and len(files) != REAL_ANCHORS["n_files"]:
        die("输入卷数 %d != %d" % (len(files), REAL_ANCHORS["n_files"]))

    CORE, TOKENS = frozen.CORE, frozen.TOKENS
    domain_of = frozen.domain_of

    scen = {}
    for name, _label in SCENARIOS:
        scen[name] = {
            "counts": {"Safety": defaultdict(int), "Both": defaultdict(int)},
            "drug_marg": {"Safety": Counter(), "Both": Counter()},
            "rx_marg": {"Safety": Counter(), "Both": Counter()},
            "domain_total": {"Safety": 0, "Both": 0},
            "pairs": set(),
        }

    # D1：uid -> 位打包（真实去重）。低 3 位域索引，高位四标志。
    #   bit3 lee | bit4 non_lee | bit5 ambiguous | bit6 no_term
    d1 = {d: Counter() for d in DOMAINS_D1}
    d1_bits = {}

    n_rec = 0
    uid_set = set()
    uid_dup = 0
    parse_fail = 0
    excl = Counter()
    unlisted_codes = set()
    n_dropped_placeholder = 0
    n_empty_code_with_name = 0

    for fpath in files:
        try:
            with open(fpath, encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            parse_fail += 1
            continue
        for rec in data.get("results", []):
            n_rec += 1
            uid = rec.get("unique_aer_id_number")
            if uid in uid_set:
                uid_dup += 1
            else:
                uid_set.add(uid)

            dom = domain_of(rec.get("type_of_information"))

            ing_set = set()
            for dr in rec.get("drug", []) or []:
                for ing in dr.get("active_ingredients", []) or []:
                    nm = str(ing.get("name") or "").lower()
                    for core in CORE:
                        if any(t in nm for t in TOKENS.get(core, [core])):
                            ing_set.add(core)

            # ---- 术语解析：键 = reaction_code ----
            codes = set()
            for rxn in rec.get("reaction", []) or []:
                nm = (rxn.get("veddra_term_name") or "").strip()
                cd = (rxn.get("veddra_term_code") or "").strip()
                if nm.lower() in DROP_NAMES:
                    n_dropped_placeholder += 1
                    continue
                if not cd:
                    # Stage 4 会纳入该行；v1.1 无法用代码表示 → 不得静默丢弃
                    n_empty_code_with_name += 1
                    die("术语代码为空但名称有效（uid=%s, name=%r）；"
                        "该情形会改变分母，必须停止并核对数据字典。" % (uid, nm))
                if cd not in cls_map:
                    unlisted_codes.add(cd)
                    continue
                codes.add(cd)

            if not ing_set:
                excl["ingredient_unmapped"] += 1
            if not codes:
                excl["reaction_unmapped"] += 1

            lee_codes = {c for c in codes if cls_map[c] == "LEE"}
            non_lee_codes = {c for c in codes if cls_map[c] == "Non-LEE"}
            amb_codes = {c for c in codes if cls_map[c] == "Ambiguous"}

            # ---- D1：报告级（按 uid 合并，S1 口径）----
            packed = (DOM_IDX.get(dom, 4)
                      | (1 << 3 if lee_codes else 0)
                      | (1 << 4 if non_lee_codes else 0)
                      | (1 << 5 if amb_codes else 0)
                      | (1 << 6 if not codes else 0))
            prev = d1_bits.get(uid)
            if prev is None:
                d1_bits[uid] = packed
            else:
                if (prev & 7) != (packed & 7):
                    excl["uid_domain_conflict"] += 1
                d1_bits[uid] = prev | packed

            # 术语—报告出现次数：本快照主键唯一（I-7c 断言），故按记录累加；
            # 若主键重复，扫描末尾直接 STOP，不做错误合并。
            dc = d1[dom]
            dc["lee_occ"] += len(lee_codes)
            dc["non_lee_occ"] += len(non_lee_codes)
            dc["amb_occ"] += len(amb_codes)

            # ---- 三情景事件集合（报告集合完全相同）----
            rx_sets = {
                "S1": codes,
                "S2": codes - lee_codes,
                "S3b": codes - lee_codes - ({UNPALATABLE_CODE} if UNPALATABLE_CODE in codes else set()),
            }

            if dom == "Safety":
                domains_in = ("Safety",)
            elif dom == "Both":
                domains_in = ("Both",)
            else:
                domains_in = ()

            if not domains_in:
                continue

            for name in ("S1", "S2", "S3b"):
                rx_set = rx_sets[name]
                sc = scen[name]
                for dkey in domains_in:
                    sc["domain_total"][dkey] += 1
                    dm = sc["drug_marg"][dkey]
                    for core in ing_set:
                        dm[core] += 1
                    rm = sc["rx_marg"][dkey]
                    for r in rx_set:
                        rm[r] += 1
                    cnt = sc["counts"][dkey]
                    prs = sc["pairs"]
                    for core in ing_set:
                        for r in rx_set:
                            pair = (core, r)
                            prs.add(pair)
                            cnt[pair] += 1

        # 表外代码：本文件内收集完毕即停止，不写任何输出（M-5）
        if unlisted_codes:
            die("出现表外术语代码: %s；不自动归入 Non-LEE，立即停止。"
                % ", ".join(sorted(unlisted_codes)[:8]))

    # Broad 口径 = Safety 域 + Both 域
    for name, sc in scen.items():
        merged = {"drug_marg": Counter(), "rx_marg": Counter(), "domain_total": 0}
        for dkey in ("Safety", "Both"):
            merged["domain_total"] += sc["domain_total"][dkey]
            for k, v in sc["drug_marg"][dkey].items():
                merged["drug_marg"][k] += v
            for k, v in sc["rx_marg"][dkey].items():
                merged["rx_marg"][k] += v
        sc["broad"] = merged

    # D1 聚合：三个标志位 -> 八个互斥穷尽类别（无优先级折叠）
    for _uid, v in d1_bits.items():
        dom = DOMAINS_D1[v & 7]
        L = (v >> 3) & 1
        N = (v >> 4) & 1
        A = (v >> 5) & 1
        NT = (v >> 6) & 1
        c = d1[dom]
        c["n_reports"] += 1
        c[D1_CELL[(L, N, A)]] += 1
        c["n_with_lee"] += L
        c["n_with_non_lee"] += N
        c["n_with_ambiguous"] += A
        c["n_no_term_flag"] += NT

    if uid_dup:
        die("主键重复 %d 条：D1 术语—报告出现次数无法按报告正确合并，停止。" % uid_dup)

    integ = {
        "n_files": len(files),
        "n_records": n_rec,
        "parse_fail": parse_fail,
        "uid_total": len(uid_set) + uid_dup,
        "uid_unique": len(uid_set),
        "uid_dup": uid_dup,
        "uid_unique_rate": round(len(uid_set) / n_rec, 6) if n_rec else 0.0,
        "dropped_placeholder": n_dropped_placeholder,
        "empty_code_with_name": n_empty_code_with_name,
        "unlisted_codes": sorted(unlisted_codes),
    }
    if mode == "real" and n_rec != REAL_ANCHORS["n_records"]:
        die("真实输入锚点校验失败: records=%d" % n_rec)

    return {"scen": scen, "d1": d1, "integ": integ, "excl": dict(excl),
            "d1_n_uid": len(d1_bits), "class_stats": stats}


# ----------------------------------------------------------------------------
# 共同集合与翻转（单情景）
# ----------------------------------------------------------------------------
def evaluate(sc, frozen):
    signal = frozen.signal
    counts_strict = sc["counts"]["Safety"]
    counts_broad_pair = defaultdict(int)
    for dkey in ("Safety", "Both"):
        for k, v in sc["counts"][dkey].items():
            counts_broad_pair[k] += v

    dm_s = sc["drug_marg"]["Safety"]
    rm_s = sc["rx_marg"]["Safety"]
    dt_s = sc["domain_total"]["Safety"]
    dm_b = sc["broad"]["drug_marg"]
    rm_b = sc["broad"]["rx_marg"]
    dt_b = sc["broad"]["domain_total"]

    common, n_neg = [], 0
    for pair in sc["pairs"]:
        c, r = pair
        a_s = counts_strict.get(pair, 0)
        a_b = counts_broad_pair.get(pair, 0)
        if a_s >= 3 and a_b >= 3:
            b_s = build_2x2(a_s, dm_s[c], rm_s[r], dt_s)
            b_b = build_2x2(a_b, dm_b[c], rm_b[r], dt_b)
            if min(b_s) < 0 or min(b_b) < 0:
                n_neg += 1
                continue
            common.append((pair, signal_bool(signal, *b_s), signal_bool(signal, *b_b), b_s, b_b))
    return {"common": common, "n_negative_cells": n_neg}


def sdr_state(sig_s, sig_b):
    if sig_s and sig_b:
        return "BOTH_POSITIVE"
    if not sig_s and not sig_b:
        return "BOTH_NEGATIVE"
    return "STRICT_ONLY_POSITIVE" if sig_s else "BROAD_ONLY_POSITIVE"


def n_flip(common):
    return sum(1 for _p, a, b, _x, _y in common if a != b)


# ----------------------------------------------------------------------------
# 恒等式
# ----------------------------------------------------------------------------
def build_identities(scan, res, cls_map, expect):
    out = []
    s1, s2, s3 = res["S1"], res["S2"], res["S3b"]
    n1, n2, n3 = len(s1["common"]), len(s2["common"]), len(s3["common"])
    f1, f2, f3 = n_flip(s1["common"]), n_flip(s2["common"]), n_flip(s3["common"])

    cls_of = lambda p: cls_map[p[1]]

    lee_flip = sum(1 for p, a, b, _x, _y in s1["common"] if a != b and cls_of(p) == "LEE")
    unp_flip_s2 = sum(1 for p, a, b, _x, _y in s2["common"]
                      if a != b and p[1] == UNPALATABLE_CODE)

    # I-0
    exp0 = expect.get("n_common")
    if exp0 is None:
        exp0 = expect.get("s1_common")
    out.append(["I-0", "S1 共同集合 == 冻结/期望值", n1, exp0,
                "PASS" if exp0 is not None and n1 == exp0 else ("NA" if exp0 is None else "FAIL")])

    # I-1 边际守恒
    bad1 = 0
    s1s = scan["scen"]["S1"]
    for pair in s1s["pairs"]:
        c, r = pair
        a = s1s["counts"]["Safety"].get(pair, 0)
        if a > s1s["drug_marg"]["Safety"][c] or a > s1s["rx_marg"]["Safety"][r]:
            bad1 += 1
    out.append(["I-1", "Strict 域 a<=drug_marg 且 a<=rx_marg（违规数）", bad1, 0,
                "PASS" if bad1 == 0 else "FAIL"])

    # I-2 S2 下非 LEE 配对四格与判定 == S1
    map1 = {p: (a, b, bs, bb) for p, a, b, bs, bb in s1["common"]}
    bad2 = 0
    for p, a, b, bs, bb in s2["common"]:
        if cls_of(p) == "LEE":
            bad2 += 1
            continue
        if p not in map1:
            bad2 += 1
            continue
        a1, b1, bs1, bb1 = map1[p]
        if a1 != a or b1 != b or bs1 != bs or bb1 != bb:
            bad2 += 1
    # 反向：S1 中所有非 LEE 配对必须仍在 S2 共同集合中
    common2 = {p for p, _a, _b, _x, _y in s2["common"]}
    missing2 = sum(1 for p in map1 if cls_of(p) != "LEE" and p not in common2)
    bad2 += missing2
    out.append(["I-2", "S2 下非 LEE 配对四格与判定逐格等于 S1（违反数）",
                "%d/%d" % (bad2 - missing2, missing2), "0/0",
                "PASS" if bad2 == 0 else "FAIL"])

    # I-3
    out.append(["I-3", "S1翻转 - S2翻转 == D3 中 LEE 类翻转数", "%d-%d=%d" % (f1, f2, f1 - f2),
                lee_flip, "PASS" if (f1 - f2) == lee_flip else "FAIL"])

    # I-3b
    out.append(["I-3b", "S2翻转 - S3b翻转 == S2 中 99951 配对翻转数",
                "%d-%d=%d" % (f2, f3, f2 - f3), unp_flip_s2,
                "PASS" if (f2 - f3) == unp_flip_s2 else "FAIL"])

    # I-4
    s1s_dm = scan["scen"]["S1"]["drug_marg"]["Safety"]
    s1s_rm = scan["scen"]["S1"]["rx_marg"]["Safety"]
    s1s_dt = scan["scen"]["S1"]["domain_total"]["Safety"]
    n_strict_eval = 0
    for pair in s1s["pairs"]:
        c, r = pair
        a = s1s["counts"]["Safety"].get(pair, 0)
        if a >= 3 and build_2x2(a, s1s_dm[c], s1s_rm[r], s1s_dt)[0] >= 3:
            n_strict_eval += 1
    out.append(["I-4", "N_common == N_strict_eval", n1, n_strict_eval,
                "PASS" if n1 == n_strict_eval else "FAIL"])

    # I-5
    st_cnt = Counter()
    for _p, a, b, _x, _y in s1["common"]:
        st_cnt[sdr_state(a, b)] += 1
    tot5 = sum(st_cnt.values())
    flip5 = st_cnt["STRICT_ONLY_POSITIVE"] + st_cnt["BROAD_ONLY_POSITIVE"]
    out.append(["I-5", "四类之和==N_common 且 SO+BO==N_flip",
                "%d/%d" % (tot5, flip5), "%d/%d" % (n1, f1),
                "PASS" if (tot5 == n1 and flip5 == f1) else "FAIL"])

    # I-6
    tot6 = sum(1 for p, _a, _b, _x, _y in s1["common"] if cls_of(p) in TERM_CLASSES)
    out.append(["I-6", "各术语类别配对之和 == 共同集合配对数", tot6, n1,
                "PASS" if tot6 == n1 else "FAIL"])

    # I-7 D1 八类完备（互斥且穷尽）
    bad7 = 0
    for d in DOMAINS_D1:
        c = scan["d1"][d]
        if sum(c.get(k, 0) for k in D1_CELLS) != c.get("n_reports", 0):
            bad7 += 1
    out.append(["I-7", "D1 八类之和 == 该域报告数（违规域数）", bad7, 0,
                "PASS" if bad7 == 0 else "FAIL"])

    # I-7b 三标志位聚合与八类交叉一致
    bad7b = 0
    for d in DOMAINS_D1:
        c = scan["d1"][d]
        for flag, cells in (("n_with_lee", ("lee_only", "mixed", "lee_amb", "all3")),
                            ("n_with_non_lee", ("non_lee_only", "mixed", "non_lee_amb", "all3")),
                            ("n_with_ambiguous", ("ambiguous_only", "lee_amb", "non_lee_amb", "all3"))):
            if c.get(flag, 0) != sum(c.get(k, 0) for k in cells):
                bad7b += 1
    out.append(["I-7b", "标志位聚合 == 对应四类之和（违规域×标志数）", bad7b, 0,
                "PASS" if bad7b == 0 else "FAIL"])

    # I-7c 去重 uid 数 == 报告数（本快照主键唯一时成立）
    out.append(["I-7c", "D1 去重 uid 数 == 记录数", scan["d1_n_uid"], scan["integ"]["n_records"],
                "PASS" if scan["d1_n_uid"] == scan["integ"]["n_records"] else "FAIL"])

    # I-7d 无术语类别 == 无术语标志位计数（Ambiguous 不得被算进"无术语"）
    bad7d = 0
    for d in DOMAINS_D1:
        c = scan["d1"][d]
        if c.get("no_term", 0) != c.get("n_no_term_flag", 0):
            bad7d += 1
    out.append(["I-7d", "no_term == 无术语标志位计数（违规域数）", bad7d, 0,
                "PASS" if bad7d == 0 else "FAIL"])

    # I-8 分类表完整性
    cs = scan["class_stats"]
    ok8 = (cs["sha256"] == CLASS_SHA256 and cs["rows"] == CLASS_ROWS and not scan["integ"]["unlisted_codes"])
    out.append(["I-8", "分类表 SHA 一致 / 3123 行 / 表外代码 0",
                "%s|%d|%d" % (cs["sha256"][:8], cs["rows"], len(scan["integ"]["unlisted_codes"])),
                "%s|%d|0" % (CLASS_SHA256[:8], CLASS_ROWS), "PASS" if ok8 else "FAIL"])

    # I-9 S3-b 下所有非 99951 配对四格 == S2
    map2 = {p: (a, b, bs, bb) for p, a, b, bs, bb in s2["common"]}
    bad9, missing9 = 0, 0
    for p, a, b, bs, bb in s3["common"]:
        if p[1] == UNPALATABLE_CODE:
            continue
        if p not in map2:
            bad9 += 1
            continue
        a2, b2, bs2, bb2 = map2[p]
        if a2 != a or b2 != b or bs2 != bs or bb2 != bb:
            bad9 += 1
    common3 = {p for p, _a, _b, _x, _y in s3["common"]}
    missing9 = sum(1 for p in map2 if p[1] != UNPALATABLE_CODE and p not in common3)
    out.append(["I-9", "S3-b 下非 99951 配对四格与判定逐格等于 S2（违反/缺失）",
                "%d/%d" % (bad9, missing9), "0/0",
                "PASS" if (bad9 == 0 and missing9 == 0) else "FAIL"])

    # I-10 99941 未被 S3-b 排除（单术语性质的显式确认）
    in_s2 = any(p[1] == DEATH_TF_CODE for p in map2)
    in_s3 = any(p[1] == DEATH_TF_CODE for p in common3)
    out.append(["I-10", "99941 在 S2 与 S3-b 中的存在性一致", "%s/%s" % (in_s2, in_s3),
                "同值", "PASS" if in_s2 == in_s3 else "FAIL"])

    return out


# ----------------------------------------------------------------------------
# 写盘
# ----------------------------------------------------------------------------
def write_outputs(out_dir, scan, res, args, scopes):
    os.makedirs(out_dir, exist_ok=True)
    written = []
    scopes = list(scopes)

    def wcsv(name, header, rows):
        path = os.path.join(out_dir, name)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        written.append(name)
        return path

    integ = scan["integ"]
    cs = scan["class_stats"]

    checks = [
        ("mode", args.mode, "INFO"),
        ("lee_rule", args.lee_rule, "INFO"),
        ("unpalatable_code", UNPALATABLE_CODE, "INFO"),
        ("death_treatment_failure_code", DEATH_TF_CODE + " (保留)", "INFO"),
        ("input_json_files", integ["n_files"], "PASS"),
        ("records", integ["n_records"], "INFO" if args.mode == "synthetic" else "PASS"),
        ("parse_fail", integ["parse_fail"], "PASS" if integ["parse_fail"] == 0 else "FAIL"),
        ("pk_unique_rate", integ["uid_unique_rate"],
         "PASS" if integ["uid_unique_rate"] >= 1.0 else "FAIL"),
        ("class_table_sha256", cs["sha256"], "PASS" if cs["sha256"] == CLASS_SHA256 else "FAIL"),
        ("class_table_rows", cs["rows"], "PASS" if cs["rows"] == CLASS_ROWS else "FAIL"),
        ("class_table_lee_codes", cs["n_lee"], "INFO"),
        ("unlisted_code_count", len(integ["unlisted_codes"]), "PASS" if not integ["unlisted_codes"] else "FAIL"),
        ("dropped_placeholder_instances", integ["dropped_placeholder"], "INFO"),
        ("empty_code_with_name", integ["empty_code_with_name"], "INFO"),
        ("substr08a_disagreement", args.substr08a_n, "INFO"),
        ("n_candidate_pairs", len(scan["scen"]["S1"]["pairs"]), "INFO"),
        # M3：四项审计记录（不参与任何计算；M5 比对时按 check 名剔除）
        ("class_table_override", "TRUE" if args.class_table_override else "FALSE", "INFO"),
        ("class_table_path", scan.get("class_table_path", CLASS_TABLE), "INFO"),
        ("ingredient_unmapped", scan["excl"].get("ingredient_unmapped", 0), "INFO"),
        ("reaction_unmapped", scan["excl"].get("reaction_unmapped", 0), "INFO"),
    ]
    for p, h in FROZEN_HASH.items():
        ok = sha256(p) == h
        checks.append(("frozen_hash_" + os.path.basename(p), "OK" if ok else "MISMATCH",
                       "PASS" if ok else "FAIL"))
    wcsv("01_09d_input_integrity.csv", ["check", "value", "result"], checks)

    d1_cols = ["n_reports",
               "lee_only", "non_lee_only", "mixed", "ambiguous_only", "no_term",
               "lee_amb", "non_lee_amb", "all3",
               "n_with_lee", "n_with_non_lee", "n_with_ambiguous",
               "lee_occ", "non_lee_occ", "amb_occ"]
    # 术语—报告出现次数需要单独累积（D1 聚合阶段只有标志位），在 scan 中补算
    rows = []
    for d in DOMAINS_D1:
        c = scan["d1"][d]
        rows.append([d] + [c.get(k, 0) for k in d1_cols])
    wcsv("02_09d_d1_report_term_cross.csv", ["domain"] + d1_cols, rows)

    rows = []
    for cls in TERM_CLASSES:
        cnt = Counter()
        for pair, s, b, _bs, _bb in res["S1"]["common"]:
            if scan["cls_map"][pair[1]] == cls:
                cnt[sdr_state(s, b)] += 1
        tot = sum(cnt.values())
        rows.append([cls, tot] + [cnt.get(k, 0) for k in SDR_STATES])
    all_cnt = Counter()
    for _p, s, b, _bs, _bb in res["S1"]["common"]:
        all_cnt[sdr_state(s, b)] += 1
    rows.append(["ALL", len(res["S1"]["common"])] + [all_cnt.get(k, 0) for k in SDR_STATES])
    wcsv("03_09d_d2_common_by_term_class.csv", ["term_class", "n_pairs"] + SDR_STATES, rows)

    rows = []
    for st in ("STRICT_ONLY_POSITIVE", "BROAD_ONLY_POSITIVE"):
        cnt = Counter()
        for pair, s, b, _bs, _bb in res["S1"]["common"]:
            if sdr_state(s, b) == st:
                cnt[scan["cls_map"][pair[1]]] += 1
        rows.append([st, sum(cnt.values())] + [cnt.get(k, 0) for k in TERM_CLASSES])
    tot_cnt = Counter()
    for pair, s, b, _bs, _bb in res["S1"]["common"]:
        if s != b:
            tot_cnt[scan["cls_map"][pair[1]]] += 1
    rows.append(["ALL_FLIP", sum(tot_cnt.values())] + [tot_cnt.get(k, 0) for k in TERM_CLASSES])
    wcsv("04_09d_d3_flip_by_term_class.csv", ["direction", "n_flips"] + TERM_CLASSES, rows)

    rows = []
    for key, label in SCENARIOS:
        if key not in scopes:          # M6：未放行情景的结果不落盘
            continue
        r = res[key]
        n = len(r["common"])
        f = n_flip(r["common"])
        rate = round(100.0 * f / n, 4) if n else 0.0
        lee_n = sum(1 for p, _s, _b, _bs, _bb in r["common"] if scan["cls_map"][p[1]] == "LEE")
        rows.append([label, n, f, rate, lee_n,
                     round(100.0 * lee_n / n, 4) if n else 0.0])
    wcsv("05_09d_d4_scenario_comparison.csv",
         ["scenario", "n_common", "n_flip", "flip_rate_pct",
          "n_LEE_pairs_in_common", "LEE_share_pct"], rows)

    gated_ids = apply_scope_gate(res["identities"], scopes)   # M6
    wcsv("06_09d_identity_checks.csv", ["identity", "description", "observed", "expected", "result"],
         gated_ids)

    vpath = os.path.join(out_dir, "07_09d_validation_report.md")
    with open(vpath, "w", encoding="utf-8") as f:
        f.write("# 09-D 验证报告（程序 v1.3，生成于 %s）\n\n" % datetime.now().isoformat(timespec="seconds"))
        f.write("- mode: `%s`（synthetic=合成测试，不得作为研究结论）\n" % args.mode)
        f.write("- lee_rule: `%s`\n" % args.lee_rule)
        f.write("- 术语键: `veddra_term_code`（名称仅用于占位符排除与展示）\n")
        f.write("- 分类表: `%s`，SHA-256 `%s`\n" % (os.path.basename(scan.get("class_table_path", CLASS_TABLE)), cs["sha256"]))
        f.write("- 情景: S1 / S2（排 LEE）/ S3-b（S2 再排 %s）\n\n" % UNPALATABLE_CODE)
        f.write("## 恒等式判定\n\n| 编号 | 说明 | 观测 | 期望 | 判定 |\n| --- | --- | --- | --- | --- |\n")
        for ident, desc, obs, exp, r in gated_ids:
            f.write("| %s | %s | %s | %s | **%s** |\n" % (ident, desc, obs, exp, r))
        f.write("\n## 写盘清单\n\n%s\n\n" % "、".join(sorted(set(written + ["07_09d_validation_report.md"]))))
        f.write("## 禁止项反向声明\n\n")
        f.write("- 未输出逐药物—事件配对明细；未输出任何含 unique_aer_id_number 的行级数据；\n")
        f.write("- 未计算 PRR/BCPNN 作为交付；未做动物负担分析；未写 incidence/risk/causal；\n")
        f.write("- 未做药物安全性排名；未启动 08B-2 / 08B-3；\n")
        f.write("- 未修改 Stage 4 任何冻结输入、程序或结果；未替换 3.5571%% 冻结值；\n")
        f.write("- 本程序为 v1.3；v1.2 / v1.1 / v1.0 原文件均逐字节保留未改动。\n")
        f.write("- 授权 stage: `%s`；允许落盘 scopes: `%s`（M6 门控，未放行恒等式记 DEFERRED）。\n"
                % (args.auth_stage, ",".join(scopes)))
        f.write("- 分类表 override: `%s`（real 模式恒 FALSE）。\n"
                % ("TRUE" if args.class_table_override else "FALSE"))
    written.append("07_09d_validation_report.md")

    s1, s2, s3 = res["S1"], res["S2"], res["S3b"]
    spath = os.path.join(out_dir, "08_09d_summary_report.md")
    with open(spath, "w", encoding="utf-8") as f:
        f.write("# 09-D 结果摘要（程序 v1.3，生成于 %s）\n\n" % datetime.now().isoformat(timespec="seconds"))
        f.write("> mode=`%s`，lee_rule=`%s`，授权 stage=`%s`，落盘 scopes=`%s`。"
                "合成模式结果不得作为研究结论。\n\n"
                % (args.mode, args.lee_rule, args.auth_stage, ",".join(scopes)))
        f.write("| 情景 | 共同集合 | 翻转 | 翻转率 |\n| --- | ---: | ---: | ---: |\n")
        for key, nm, r in (("S1", "S1 原始", s1), ("S2", "S2 排除 LEE", s2),
                           ("S3b", "S3-b 再排 UNPALATABLE", s3)):
            if key not in scopes:          # M6：未放行情景数值不进入摘要
                continue
            n = len(r["common"])
            fl = n_flip(r["common"])
            f.write("| %s | %d | %d | %.4f%% |\n" % (nm, n, fl, 100.0 * fl / n if n else 0.0))
        f.write("\n## 表述限制\n\n")
        f.write("- D3 的分层翻转比为描述性结果，不得表述为\"某类术语翻转概率是另一类的 N 倍\"。\n")
        f.write("- 禁用 signal loss / emergence 以外的因果措辞；不得称\"假信号\"\"漏检\"\"真信号被掩盖\"。\n")
        f.write("- S2 在数学上等价于\"LEE 配对退出共同集合\"，不是独立的新发现，仅为 D3 提供算术校验。\n")
        f.write("- S3-b 是**单术语敏感性分析**，不得称为\"Ambiguous 校正\"。\n")
        f.write("- `Non-LEE` 不等于 `Clinical`：3,123 个代码中仅 13 个逐条审定为临床事件。\n")
        f.write("- 3.5571% 为 Stage 4 冻结值，本阶段不替换、不修正。\n")
    written.append("08_09d_summary_report.md")

    return written


def self_attest(out_dir, written):
    rep = {"white_list_ok": True, "no_extra_serializable": True,
           "row_limit_ok": True, "extra_files": [], "row_checks": []}
    if set(written) - set(OUTPUT_WHITELIST):
        rep["white_list_ok"] = False
        rep["extra_files"] += sorted(set(written) - set(OUTPUT_WHITELIST))
    for root, _dirs, files in os.walk(out_dir):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), out_dir).replace("\\", "/")
            if fn.lower().endswith(SERIALIZABLE_EXT) and rel not in OUTPUT_WHITELIST:
                rep["no_extra_serializable"] = False
                rep["extra_files"].append(rel)
    for fn, lim in CSV_ROW_LIMIT.items():
        path = os.path.join(out_dir, fn)
        if os.path.isfile(path):
            with open(path, encoding="utf-8-sig") as f:
                n = sum(1 for _ in f) - 1
            rep["row_checks"].append({"file": fn, "rows": n, "limit": lim, "ok": n <= lim})
            if n > lim:
                rep["row_limit_ok"] = False
    rep["pass"] = (rep["white_list_ok"] and rep["no_extra_serializable"] and rep["row_limit_ok"])
    return rep


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="09-D 报告域与反应术语一致性诊断（v1.3，代码键）")
    ap.add_argument("--input-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--mode", choices=("synthetic", "real"), default="synthetic")
    ap.add_argument("--lee-rule", choices=("table", "substr08a"), default="table",
                    help="table=冻结表（唯一可用于冻结输出）；substr08a=仅输出与 08A 的分歧计数")
    ap.add_argument("--expect-json", default=None)
    ap.add_argument("--class-table", default=None,
                    help="**仅 synthetic 可用**（用于篡改/缺码/重复键等负向测试）；"
                         "real 模式固定使用冻结常量 CLASS_TABLE，任何显式传入即 STOP")
    ap.add_argument("--auth-record", default=None,
                    help="仅 real 可用：由门禁脚本生成的授权记录 JSON（不得手写）")
    # M7：不提供 --skip-auth / --force / --no-interlock 一类旁路参数。
    args = ap.parse_args()

    # M2：real 模式任何显式传入 --class-table 即 STOP（含冻结路径本身）
    if args.mode == "real" and args.class_table is not None:
        die("real 模式不得通过 --class-table 替换冻结分类表（含冻结路径本身）；"
            "正式入口固定 %s" % CLASS_TABLE)
    if args.mode == "synthetic" and args.auth_record is not None:
        die("synthetic 模式不接受 --auth-record；授权记录仅用于 real 正式入口。")

    # M1：real 模式受控解锁；synthetic 模式恒为三情景（保证 M5 逐位一致）
    stage, scopes = "SYNTHETIC", list(ALL_SCOPES)
    auth_ok = False
    if args.mode == "real":
        stage, scopes = validate_auth_record(args.auth_record)
        auth_ok = True
    args.auth_stage = stage
    args.class_table_override = (args.class_table is not None)   # M3
    guard_input_scope(args.input_dir, args.mode, auth_ok)         # M7
    args.class_table = args.class_table or CLASS_TABLE

    print("[09D1] mode=%s lee_rule=%s prog=v1.3 stage=%s scopes=%s"
          % (args.mode, args.lee_rule, stage, ",".join(scopes)), flush=True)
    check_frozen_assets()
    print("[09D1] 冻结资产哈希 PASS", flush=True)

    frozen = load_frozen_module()
    cls_map, name_map, variants_map, class_stats = load_class_table(args.class_table)
    print("[09D1] 分类表校验 PASS rows=%d sha=%s" % (class_stats["rows"], class_stats["sha256"][:8]), flush=True)

    sub = {"n_disagree": 0, "codes": []}
    if args.lee_rule == "substr08a":
        sub = scan_substr08a_divergence(cls_map, variants_map)
        print("[09D1] substr08a 分歧代码数=%d（不参与情景计算）" % sub["n_disagree"], flush=True)
    args.substr08a_n = sub["n_disagree"]

    scan = scan_input(args.input_dir, frozen, args.mode, cls_map, class_stats)
    scan["cls_map"] = cls_map
    scan["class_table_path"] = args.class_table
    print("[09D1] 扫描完成 records=%d pairs=%d" % (scan["integ"]["n_records"],
                                                 len(scan["scen"]["S1"]["pairs"])), flush=True)

    res = {}
    for name, _label in SCENARIOS:
        res[name] = evaluate(scan["scen"][name], frozen)

    expect = {}
    if args.expect_json:
        with open(args.expect_json, encoding="utf-8") as f:
            expect = json.load(f)
    if args.mode == "real" and os.path.isfile(STAGE4_SCOPE):
        with open(STAGE4_SCOPE, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row["category"] == "common_evaluable_pairs":
                    expect["n_common"] = int(row["count"])

    res["identities"] = build_identities(scan, res, cls_map, expect)

    fails = [i[0] for i in res["identities"] if i[4] == "FAIL"]
    written = write_outputs(args.output_dir, scan, res, args, scopes)
    att = self_attest(args.output_dir, written)
    if fails:
        die("恒等式失败: " + ",".join(fails))
    if not att["pass"]:
        die("自证失败: " + str(att))

    print("[09D1] IDENTITIES=" + json.dumps(
        [{"id": i[0], "result": i[4]} for i in res["identities"]], ensure_ascii=False), flush=True)
    print("[09D1] RESULT_JSON=" + json.dumps({
        "mode": args.mode,
        "auth_stage": stage,
        "scopes": scopes,
        "class_table_override": args.class_table_override,
        "lee_rule": args.lee_rule,
        "n_records": scan["integ"]["n_records"],
        "n_candidate_pairs": len(scan["scen"]["S1"]["pairs"]),
        "s1_common": len(res["S1"]["common"]),
        "s2_common": len(res["S2"]["common"]),
        "s3b_common": len(res["S3b"]["common"]),
        "s1_flip": n_flip(res["S1"]["common"]),
        "s2_flip": n_flip(res["S2"]["common"]),
        "s3b_flip": n_flip(res["S3b"]["common"]),
        "unlisted_codes": len(scan["integ"]["unlisted_codes"]),
        "dropped_placeholder": scan["integ"]["dropped_placeholder"],
        "substr08a_disagreement": args.substr08a_n,
        "attest_pass": att["pass"],
    }, ensure_ascii=False, sort_keys=True), flush=True)
    print("[09D1] DONE", flush=True)


if __name__ == "__main__":
    main()
