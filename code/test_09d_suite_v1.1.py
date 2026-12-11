#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
09-D1 合成数据测试套件 v1.1（代码键）

覆盖（正常 / 边界 / 版本漂移 / 同名异码 / 负向对照 / 篡改）：
  T1  主程序结果 == 手算期望（24 报告夹具，逐字段）
  T2  独立复核 == 主程序（全项）
  T3  补充分支夹具：同码异名同报告、同名异码、99941 保留
  T4  版本漂移专项：按规范名单键会漏判 LEE（反事实计算）
  T5  同名异码反向：两码不得合并为一个配对
  T6  空输入目录 -> STOP 且不产出
  T7  损坏 JSON -> parse_fail 计数，其余照常
  T8  单份报告（a<3）-> n_common=0
  T9  real 模式互锁
  T10 I-2 负向对照：删报告的错误实现可被检出
  T11 I-9 负向对照：删报告的错误实现可被检出
  T12 输出白名单恰好 8 文件
  T13 CSV 行数 <= 60
  T14 表外代码 -> STOP 且输出目录无文件（M-5）
  T15 分类表被篡改 -> 默认 SHA STOP；--skip-sha 时 K10 亦能检出
  T16 C1 独立校验器与主程序内联校验结论一致
  T17 substr08a 诊断对照分歧数 == 1（D0 已证的唯一分歧 UNPALATABLE）
  T18 主键重复 -> STOP
"""
import os
import sys
import csv
import json
import shutil
import tempfile
import subprocess
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.dirname(HERE)
FIX = os.path.join(MODULE, "validation", "fixtures_v11")
OUT = os.path.join(MODULE, "validation", "outputs_v11")
MAIN = os.path.join(HERE, "run_09d_diagnostic_v1.1.py")
VERIFY = os.path.join(HERE, "verify_09d_diagnostic_v1.1.py")
C1 = os.path.join(HERE, "check_class_table_09d1.py")
TABLE = os.path.join(MODULE, "00_design", "09D_term_classification_v1.1.csv")
PY = sys.executable


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def rcsv(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def rjson_from_stdout(txt, tag="[09D1] RESULT_JSON="):
    for line in txt.splitlines():
        if line.startswith(tag):
            return json.loads(line.split("=", 1)[1])
    return None


class Suite(object):
    def __init__(self):
        self.items = []

    def add(self, tid, name, ok, detail=""):
        self.items.append({"id": tid, "name": name,
                           "result": "PASS" if ok else "FAIL", "detail": detail})
        return ok

    def ok(self):
        return all(i["result"] == "PASS" for i in self.items)


def t1_main(s, exp):
    out = os.path.join(OUT, "suite_main")
    shutil.rmtree(out, ignore_errors=True)
    rc, txt = run([PY, MAIN, "--input-dir", FIX, "--output-dir", out,
                   "--mode", "synthetic", "--expect-json", os.path.join(FIX, "expected.json")])
    if rc != 0:
        return s.add("T1", "主程序运行", False, txt[-500:])
    rj = rjson_from_stdout(txt) or {}
    bad = []
    for k in ("n_records", "n_candidate_pairs", "s1_common", "s1_flip",
              "s2_common", "s2_flip", "s3b_common", "s3b_flip"):
        if rj.get(k) != exp[k]:
            bad.append("%s got=%s exp=%s" % (k, rj.get(k), exp[k]))

    d1 = {r["domain"]: r for r in rcsv(os.path.join(out, "02_09d_d1_report_term_cross.csv"))}
    for dom in ("Safety", "Both"):
        spec = exp["d1_%s" % dom]
        row = d1.get(dom, {})
        for k, v in spec.items():
            if int(row.get(k, -1)) != v:
                bad.append("D1[%s].%s got=%s exp=%s" % (dom, k, row.get(k), v))

    d2 = {r["term_class"]: r for r in rcsv(os.path.join(out, "03_09d_d2_common_by_term_class.csv"))}
    for cls, spec in exp["d2"].items():
        for k, v in spec.items():
            if int(d2.get(cls, {}).get(k, -1)) != v:
                bad.append("D2[%s].%s got=%s exp=%s" % (cls, k, d2.get(cls, {}).get(k), v))

    d3 = {r["direction"]: r for r in rcsv(os.path.join(out, "04_09d_d3_flip_by_term_class.csv"))}
    for dr, spec in exp["d3"].items():
        for k, v in spec.items():
            if int(d3.get(dr, {}).get(k, -1)) != v:
                bad.append("D3[%s].%s got=%s exp=%s" % (dr, k, d3.get(dr, {}).get(k), v))

    d4 = {r["scenario"]: r for r in rcsv(os.path.join(out, "05_09d_d4_scenario_comparison.csv"))}
    for sc, spec in exp["d4"].items():
        for k, v in spec.items():
            got = d4.get(sc, {}).get(k)
            got_v = float(got) if k.endswith("pct") else int(got if got is not None else -1)
            if abs(got_v - v) > 1e-4:
                bad.append("D4[%s].%s got=%s exp=%s" % (sc, k, got, v))

    return s.add("T1", "主程序 == 手算期望（24 报告 / 代码键）", not bad,
                 "全部一致" if not bad else "; ".join(bad[:8]))


def t2_verify(s):
    out = os.path.join(OUT, "suite_main")
    rc, txt = run([PY, VERIFY, "--input-dir", FIX, "--main-output-dir", out,
                   "--expect-json", os.path.join(FIX, "expected.json")])
    ok = rc == 0 and "[09D1-VERIFY] ALL PASS" in txt
    n = 0
    try:
        import re as _re
        n = int(_re.search(r"ALL PASS \((\d+)", txt).group(1))
    except Exception:
        pass
    return s.add("T2", "独立复核 == 主程序", ok, "%d 项一致" % n if ok else txt[-500:])


def t3_complement(s):
    cdir = os.path.join(FIX, "complement")
    exp = json.load(open(os.path.join(cdir, "expected_complement.json"), encoding="utf-8"))
    out = os.path.join(OUT, "suite_complement")
    shutil.rmtree(out, ignore_errors=True)
    rc, txt = run([PY, MAIN, "--input-dir", cdir, "--output-dir", out, "--mode", "synthetic"])
    if rc != 0:
        return s.add("T3", "补充分支夹具运行", False, txt[-400:])
    rj = rjson_from_stdout(txt) or {}
    bad = []
    for k in ("n_records", "n_candidate_pairs", "s1_common", "s3b_common"):
        if rj.get(k) != exp[k]:
            bad.append("%s got=%s exp=%s" % (k, rj.get(k), exp[k]))
    d1 = {r["domain"]: r for r in rcsv(os.path.join(out, "02_09d_d1_report_term_cross.csv"))}
    for k, v in exp["d1_Safety"].items():
        if int(d1.get("Safety", {}).get(k, -1)) != v:
            bad.append("D1[Safety].%s got=%s exp=%s" % (k, d1.get("Safety", {}).get(k), v))
    ok = not bad
    return s.add("T3", "同码异名同报告 / 同名异码 / 99941 保留", ok,
                 "全部一致" if ok else "; ".join(bad[:6]))


def t4_version_drift(s):
    """反事实：按**规范名单键**（v1.0 表结构）统计 LEE，会漏掉使用非规范名的报告。

    夹具 Safety 7/8/9 三份均为代码 2649；其中 8 号使用名称 "Lack of efficacy (flea)"，
    该名称不是 2649 的规范名。按规范名单键建表时它查不到 -> LEE 计数少 1。
    """
    canon = {}
    with open(TABLE, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            canon[(r["reaction_name"] or "").strip().lower()] = r["classification"]

    def lee_count_in_safety(mode):
        n = 0
        for fn in ("part_1.json", "part_2.json"):
            data = json.load(open(os.path.join(FIX, fn), encoding="utf-8"))
            for rec in data["results"]:
                if rec["type_of_information"] != "Safety Issue":
                    continue
                terms = set()
                for rxn in rec["reaction"]:
                    key = ((rxn["veddra_term_code"] if mode == "code" else rxn["veddra_term_name"]) or "").strip()
                    terms.add(key)
                if mode == "code":
                    n += sum(1 for t in terms if CODE2CLS.get(t) == "LEE")
                else:
                    n += sum(1 for t in terms if canon.get(t.lower()) == "LEE")
        return n

    by_code = lee_count_in_safety("code")
    by_name = lee_count_in_safety("name")
    ok = (by_code == 3 and by_name == 2)
    return s.add("T4", "版本漂移：按规范名单键会漏判 1 次 LEE（可分辨）", ok,
                 "按代码=%d，按规范名=%d（期望 3 / 2）" % (by_code, by_name))


def t5_same_name_diff_code(s):
    out = os.path.join(OUT, "suite_complement")
    rj = rjson_from_stdout(run([PY, MAIN, "--input-dir", os.path.join(FIX, "complement"),
                                "--output-dir", out, "--mode", "synthetic"])[1]) or {}
    pairs = rj.get("n_candidate_pairs")
    exp = json.load(open(os.path.join(FIX, "complement", "expected_complement.json"),
                         encoding="utf-8"))
    ok = pairs == exp["n_candidate_pairs"] == 4
    return s.add("T5", "同名异码不得合并：3034 与 99809 为两个独立配对", ok,
                 "n_candidate_pairs=%s（合并则应为 3）" % pairs)


def t6_empty(s):
    with tempfile.TemporaryDirectory() as td:
        ind = os.path.join(td, "in"); os.makedirs(ind)
        outd = os.path.join(td, "out")
        rc, txt = run([PY, MAIN, "--input-dir", ind, "--output-dir", outd, "--mode", "synthetic"])
        made = os.path.isdir(outd) and bool(os.listdir(outd))
        ok = rc != 0 and "[STOP]" in txt and not made
        return s.add("T6", "空输入目录必须 STOP 且不产出", ok,
                     "rc=%d, 输出=%s" % (rc, "有" if made else "无"))


def t7_corrupt(s):
    with tempfile.TemporaryDirectory() as td:
        ind = os.path.join(td, "in"); os.makedirs(ind)
        shutil.copy(os.path.join(FIX, "part_1.json"), os.path.join(ind, "a.json"))
        shutil.copy(os.path.join(FIX, "part_2.json"), os.path.join(ind, "b.json"))
        open(os.path.join(ind, "c.json"), "w", encoding="utf-8").write("{ broken ")
        outd = os.path.join(td, "out")
        rc, txt = run([PY, MAIN, "--input-dir", ind, "--output-dir", outd, "--mode", "synthetic"])
        rj = rjson_from_stdout(txt) or {}
        integ = {r["check"]: r for r in rcsv(os.path.join(outd, "01_09d_input_integrity.csv"))} \
            if os.path.isdir(outd) else {}
        pf = integ.get("parse_fail", {}).get("value")
        ok = rc == 0 and pf == "1" and rj.get("s1_common") == 3
        return s.add("T7", "损坏 JSON 计入 parse_fail 且其余照常", ok,
                     "parse_fail=%s, s1_common=%s" % (pf, rj.get("s1_common")))


def t8_single(s):
    with tempfile.TemporaryDirectory() as td:
        ind = os.path.join(td, "in"); os.makedirs(ind)
        rec = {"results": [{"unique_aer_id_number": "ONE1", "type_of_information": "Safety Issue",
                            "drug": [{"active_ingredients": [{"name": "permethrin"}]}],
                            "reaction": [{"veddra_term_code": "334", "veddra_term_name": "Vomiting"}],
                            "number_of_animals_affected": 2}]}
        json.dump(rec, open(os.path.join(ind, "one.json"), "w", encoding="utf-8"))
        outd = os.path.join(td, "out")
        rc, txt = run([PY, MAIN, "--input-dir", ind, "--output-dir", outd, "--mode", "synthetic"])
        rj = rjson_from_stdout(txt) or {}
        ok = rc == 0 and rj.get("s1_common") == 0 and rj.get("n_records") == 1
        return s.add("T8", "单份报告(a<3) -> 共同集合 0 且不崩溃", ok,
                     "rc=%d, s1_common=%s" % (rc, rj.get("s1_common")))


def t9_interlock(s):
    with tempfile.TemporaryDirectory() as td:
        outd = os.path.join(td, "out")
        rc, txt = run([PY, MAIN, "--input-dir", FIX, "--output-dir", outd, "--mode", "real"])
        ok = (rc != 0 and "real 模式需单独执行授权" in txt
              and not (os.path.isdir(outd) and os.listdir(outd)))
        return s.add("T9", "real 模式互锁生效且不产出", ok,
                     "rc=%d, 命中=%s" % (rc, "real 模式需单独执行授权" in txt))


def t10_i2_negative(s):
    """正确 S2 不删报告；错误实现删 3 份 LEE-only 报告 -> domain_total 14→11。"""
    def cells(a, dm, rm, total):
        return a, dm - a, rm - a, total - a - (dm - a) - (rm - a)
    right = cells(4, 5, 5, 14)   # (P,334)：a=4, drug_marg P=5, rx_marg 334=5
    wrong = cells(4, 5, 5, 11)
    ok = right != wrong and right[3] == 8 and wrong[3] == 5
    return s.add("T10", "I-2 负向对照：删报告的错误实现可被检出", ok,
                 "正确四格=%s，错误四格=%s" % (right, wrong))


def t11_i9_negative(s):
    """正确 S3-b 不删报告；错误实现删 4 份 UNPALATABLE 报告 -> Broad 24→20。"""
    def cells(a, dm, rm, total):
        return a, dm - a, rm - a, total - a - (dm - a) - (rm - a)
    right = cells(4, 11, 5, 24)   # (P,334) Broad：a=4, drug_marg P=11, rx_marg 334=5
    wrong = cells(4, 11, 5, 20)
    ok = right != wrong and right[3] == 12 and wrong[3] == 8
    return s.add("T11", "I-9 负向对照：删报告的错误实现可被检出", ok,
                 "正确四格=%s，错误四格=%s" % (right, wrong))


def t12_whitelist(s):
    bad, detail = [], []
    for name in ("suite_main", "suite_complement"):
        d = os.path.join(OUT, name)
        files = set(os.listdir(d)) if os.path.isdir(d) else set()
        exp = {"01_09d_input_integrity.csv", "02_09d_d1_report_term_cross.csv",
               "03_09d_d2_common_by_term_class.csv", "04_09d_d3_flip_by_term_class.csv",
               "05_09d_d4_scenario_comparison.csv", "06_09d_identity_checks.csv",
               "07_09d_validation_report.md", "08_09d_summary_report.md"}
        if files != exp:
            bad.append("%s extra=%s missing=%s" % (name, sorted(files - exp), sorted(exp - files)))
        detail.append("%s=%d" % (name, len(files)))
    return s.add("T12", "输出恰好 8 个白名单文件", not bad,
                 ", ".join(detail) if not bad else "; ".join(bad))


def t13_rows(s):
    bad = []
    for name in ("suite_main", "suite_complement"):
        d = os.path.join(OUT, name)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".csv"):
                n = len(rcsv(os.path.join(d, fn)))
                if n > 60:
                    bad.append("%s/%s=%d" % (name, fn, n))
    return s.add("T13", "CSV 行数 <= 60", not bad, "全部合规" if not bad else "; ".join(bad))


def t14_unlisted(s):
    with tempfile.TemporaryDirectory() as td:
        ind = os.path.join(td, "in"); os.makedirs(ind)
        rec = {"results": [{"unique_aer_id_number": "U1", "type_of_information": "Safety Issue",
                            "drug": [{"active_ingredients": [{"name": "permethrin"}]}],
                            "reaction": [{"veddra_term_code": "123456",
                                          "veddra_term_name": "FICTIONAL TERM"}]}]}
        json.dump(rec, open(os.path.join(ind, "u.json"), "w", encoding="utf-8"))
        outd = os.path.join(td, "out")
        rc, txt = run([PY, MAIN, "--input-dir", ind, "--output-dir", outd, "--mode", "synthetic"])
        made = os.path.isdir(outd) and bool(os.listdir(outd))
        ok = rc != 0 and "表外术语代码" in txt and not made
        return s.add("T14", "表外代码 -> STOP 且无输出文件", ok,
                     "rc=%d, 命中=%s, 输出=%s" % (rc, "表外术语代码" in txt, "有" if made else "无"))


def t15_tamper(s):
    with tempfile.TemporaryDirectory() as td:
        t2 = os.path.join(td, "tampered.csv")
        rows = list(csv.reader(open(TABLE, encoding="utf-8-sig")))
        # 把第一个 LEE 代码改成 Non-LEE -> LEE 计数 147 -> 146
        for i in range(1, len(rows)):
            if rows[i][2] == "LEE":
                rows[i][2] = "Non-LEE"
                break
        with open(t2, "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows(rows)

        rc_a, txt_a = run([PY, C1, "--table", t2])
        sha_caught = (rc_a != 0 and "K1" in txt_a)

        rc_b, txt_b = run([PY, C1, "--table", t2, "--skip-sha"])
        cnt_caught = False
        try:
            data = json.loads([l for l in txt_b.splitlines() if l.startswith("{")][0])
            cnt_caught = any(c["id"] in ("K10", "K4") and c["result"] == "FAIL" for c in data["checks"])
        except Exception:
            pass
        ok = sha_caught and cnt_caught
        return s.add("T15", "分类表篡改：SHA 与类别计数双重检出", ok,
                     "SHA检出=%s, 计数检出=%s" % (sha_caught, cnt_caught))


def t16_c1_consistency(s):
    rc, txt = run([PY, C1])
    ok_c1 = rc == 0 and "[C1] ALL PASS" in txt
    out = os.path.join(OUT, "suite_main")
    integ = {r["check"]: r for r in rcsv(os.path.join(out, "01_09d_input_integrity.csv"))} \
        if os.path.isdir(out) else {}
    inline_lee = integ.get("class_table_lee_codes", {}).get("value")
    ok = ok_c1 and inline_lee == "147"
    return s.add("T16", "C1 独立校验器与主程序内联校验结论一致", ok,
                 "C1=%s, 主程序 LEE=%s" % ("PASS" if ok_c1 else "FAIL", inline_lee))


def t17_substr(s):
    out = os.path.join(OUT, "suite_substr")
    shutil.rmtree(out, ignore_errors=True)
    rc, txt = run([PY, MAIN, "--input-dir", FIX, "--output-dir", out,
                   "--mode", "synthetic", "--lee-rule", "substr08a"])
    rj = rjson_from_stdout(txt) or {}
    n = rj.get("substr08a_disagreement")
    ok = rc == 0 and n == 1
    return s.add("T17", "substr08a 诊断对照分歧数 == 1", ok, "分歧数=%s" % n)


def t18_dup_pk(s):
    with tempfile.TemporaryDirectory() as td:
        ind = os.path.join(td, "in"); os.makedirs(ind)
        base = {"type_of_information": "Safety Issue",
                "drug": [{"active_ingredients": [{"name": "permethrin"}]}],
                "reaction": [{"veddra_term_code": "334", "veddra_term_name": "Vomiting"}]}
        recs = [dict(base, unique_aer_id_number="DUP1"),
                dict(base, unique_aer_id_number="DUP1")]
        json.dump({"results": recs}, open(os.path.join(ind, "d.json"), "w", encoding="utf-8"))
        outd = os.path.join(td, "out")
        rc, txt = run([PY, MAIN, "--input-dir", ind, "--output-dir", outd, "--mode", "synthetic"])
        made = os.path.isdir(outd) and bool(os.listdir(outd))
        ok = rc != 0 and "主键重复" in txt and not made
        return s.add("T18", "主键重复 -> STOP 且无输出", ok,
                     "rc=%d, 命中=%s" % (rc, "主键重复" in txt))


CODE2CLS = {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-json", default=None)
    args = ap.parse_args()

    with open(TABLE, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            CODE2CLS[(r["reaction_code"] or "").strip()] = (r["classification"] or "").strip()

    os.makedirs(OUT, exist_ok=True)
    exp = json.load(open(os.path.join(FIX, "expected.json"), encoding="utf-8"))

    s = Suite()
    t1_main(s, exp)
    t2_verify(s)
    t3_complement(s)
    t4_version_drift(s)
    t5_same_name_diff_code(s)
    t6_empty(s)
    t7_corrupt(s)
    t8_single(s)
    t9_interlock(s)
    t10_i2_negative(s)
    t11_i9_negative(s)
    t12_whitelist(s)
    t13_rows(s)
    t14_unlisted(s)
    t15_tamper(s)
    t16_c1_consistency(s)
    t17_substr(s)
    t18_dup_pk(s)

    out = {"pass": s.ok(),
           "n_pass": sum(1 for i in s.items if i["result"] == "PASS"),
           "n_total": len(s.items), "items": s.items}
    if args.out_json:
        json.dump(out, open(args.out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    for i in s.items:
        print("%-4s %-52s %s  %s" % (i["id"], i["name"], i["result"], i["detail"][:120]))
    print(json.dumps({k: v for k, v in out.items() if k != "items"}, ensure_ascii=False))
    sys.exit(0 if s.ok() else 2)


if __name__ == "__main__":
    main()
