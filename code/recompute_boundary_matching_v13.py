# -*- coding: utf-8 -*-
"""recompute_v13.py — read-only recomputation of full-space summaries under the corrected
(boundary-aware, spelling-variant-retaining) ingredient matching and the original
substring matching.  Nothing in the frozen project is modified.

Outputs (in this folder):
  recompute_results.json   scope summaries, transitions, decomposition, rank stats, Q3 windows
  p2_core_rows_v13.json    per-window values for the 108 core pairs (orig and corr)
  p1d_30_rows_v13.json     a_A..a_D for the 30 P1d documented pairs (orig and corr)
  pair_status.npz          per-pair arrays (orig/corr, scopes + windows)
"""
import os, json, glob, csv, math, re, time, pickle
from collections import defaultdict, Counter
import numpy as np

BASE = r"D:/Workdata/Research project/3.Veterinary_Intelligence/09_Full_Scope_Screening/09D_term_consistency"
RAW = r"D:/Workdata/Research project/3.Veterinary_Intelligence/outputs/derived/W1-001/unzipped_clean"
OUT = os.path.join(BASE, "submission", "5.Research in Veterinary Science（RVS）", "_work", "v13_recompute")
D1 = os.path.join(BASE, "validation", "09D2_D1_pairs_labeled_v1.0.csv")
P2PAIRS = os.path.join(BASE, "P2_time_stratification", "P2_time_split_pairs_v1.0.csv")
P1D = os.path.join(BASE, "P1_external_evidence", "P1d_documented30_pairs_v1.2.csv")
TERMCLASS = os.path.join(BASE, "00_design", "09D_term_classification_v1.1.csv")

CORE = ["permethrin", "pyriproxyfen", "imidacloprid", "moxidectin", "milbemycin", "praziquantel"]
TOKENS = {
    "permethrin": ["permethrin"], "pyriproxyfen": ["pyriproxyfen"],
    "imidacloprid": ["imidacloprid"], "moxidectin": ["moxidectin"],
    "milbemycin": ["milbemycin", "milbemcyin"], "praziquantel": ["praziquantel"],
}
VARIANTS = {"imidacloprid": ["imidaclopride"], "milbemycin": ["milbemycine"],
            "praziquantel": ["praziquantelt"]}
BOUND = {c: re.compile(r"(?<![a-z])(" + "|".join(sorted(TOKENS[c], key=len, reverse=True)) + r")(?![a-z])")
         for c in CORE}
VAR_RE = {c: [re.compile(re.escape(v)) for v in VARIANTS.get(c, [])] for c in CORE}

ATOMS = ["S", "S_CS", "L", "L_CS", "DF", "DX", "B", "B_CS", "O", "M"]
DX_RAW = "Manufacturing/Product Defect Manufacturing Defect (Safety)"
RAW2ATOM = {
    "Safety Issue": "S", "Safety Issue (Clinical Studies)": "S_CS",
    "Lack Of Expected Effectiveness": "L", "Lack Of Expected Effectiveness (Clinical Studies)": "L_CS",
    "Manufacturing/Product Defect Manufacturing Defect With no Adverse Events": "DF",
    "Manufacturing/Product Defect Manufacturing Defect (Safety)": "DX",
    "Manufacturing/Product Defect Manufacturing Defect (Loee)": "DF",
    "Both Safety And Lack Of Expected Effectiveness": "B",
    "Manufacturing/Product Defect Manufacturing Defect (Both Safety And Loee)": "B",
    "Both Safety And LOEE Issue (Clinical Studies)": "B_CS",
    "Other": "O",
}
SCOPES = {
    "A": ["S", "S_CS"],
    "B": ["S", "S_CS", "B", "B_CS"],
    "C": ["S", "S_CS", "L", "L_CS"],
    "D": ["S", "S_CS", "B", "B_CS", "L", "L_CS"],
    "POOLED": ATOMS,
    "LOEE_EXCL": ["S", "S_CS", "DF", "DX", "O", "M"],
    "DEFECT": ["DX"],
    "A2": ["S"],          # A' Clinical Studies excluded
    "B2": ["S", "B"],     # B' Clinical Studies excluded
}
WINS = ("W1", "W2")

# ----------------------------------------------------------------------------- scan
def scan():
    rows = list(csv.DictReader(open(D1, encoding="utf-8-sig")))
    assert len(rows) == 10996, len(rows)
    pairs = [(r["ingredient"], r["reaction"]) for r in rows]
    idx = {p: i for i, p in enumerate(pairs)}
    assert len(idx) == len(pairs)
    rx_names = sorted({r["reaction"] for r in rows})
    rx_idx = {n: i for i, n in enumerate(rx_names)}
    P, NR, NC = len(pairs), len(rx_names), len(CORE)
    core_idx = {c: i for i, c in enumerate(CORE)}
    p_core = np.array([core_idx[p[0]] for p in pairs], dtype=np.int32)
    p_rx = np.array([rx_idx[p[1]] for p in pairs], dtype=np.int32)
    core_of = np.array(CORE)
    pmap = np.full((NC, NR), -1, dtype=np.int32)
    for i in range(P):
        pmap[p_core[i], p_rx[i]] = i

    def new_block():
        return {"TOT": {a: 0 for a in ATOMS},
                "ING": {a: np.zeros(NC, np.int64) for a in ATOMS},
                "RX": {a: np.zeros(NR, np.int64) for a in ATOMS},
                "CNT": {a: np.zeros(P, np.int32) for a in ATOMS}}

    data = {"orig": new_block(), "corr": new_block(),
            "worig": {w: new_block() for w in WINS},
            "wcorr": {w: new_block() for w in WINS}}
    name_cache = {}
    def match_names(lows):
        o = set(); c = set()
        for nm in lows:
            hit = name_cache.get(nm)
            if hit is None:
                ho = tuple(core for core in CORE if any(t in nm for t in TOKENS[core]))
                hc = tuple(core for core in CORE
                           if BOUND[core].search(nm) or any(v.search(nm) for v in VAR_RE[core]))
                hit = (ho, hc); name_cache[nm] = hit
            o.update(hit[0]); c.update(hit[1])
        return o, c

    def parse_win(val):
        if val is None:
            return None
        if isinstance(val, list):
            vals = [str(x).strip() for x in val if len(str(x).strip()) == 8 and str(x).strip().isdigit()]
            if not vals:
                return None
            return "W1" if min(vals) < "20150101" else "W2"
        s = str(val).strip()
        if len(s) == 8 and s.isdigit():
            return "W1" if s < "20150101" else "W2"
        return None

    files = sorted(glob.glob(os.path.join(RAW, "*.json")))
    assert len(files) == 159, len(files)
    nrec = 0; t0 = time.time(); nwin = Counter(); atom_missing = Counter()
    for fi, fp in enumerate(files):
        data_j = json.load(open(fp, encoding="utf-8"))
        for rec in data_j.get("results", []):
            nrec += 1
            raw = rec.get("type_of_information")
            atom = RAW2ATOM.get(raw)
            if atom is None:
                if raw in (None, ""):
                    atom = "M"
                else:
                    atom_missing[raw] += 1
                    atom = "O"
            win = parse_win(rec.get("original_receive_date"))
            if win:
                nwin[win] += 1
            lows = set(); rxs = set()
            for dr in rec.get("drug", []) or []:
                for ai in dr.get("active_ingredients", []) or []:
                    lows.add(str(ai.get("name") or "").lower())
            ing_o, ing_c = match_names(lows) if lows else (set(), set())
            for rxn in rec.get("reaction", []) or []:
                nm = (rxn.get("veddra_term_name") or "").strip()
                if nm and nm.lower() not in ("unknown", "none") and nm in rx_idx:
                    rxs.add(rx_idx[nm])
            rxlist = sorted(rxs)
            if rxlist:
                rxA = np.array(rxlist, dtype=np.int32)
            else:
                rxA = None
            for m, ings in (("orig", ing_o), ("corr", ing_c)):
                blk = data[m]
                blk["TOT"][atom] += 1
                cis = [core_idx[c] for c in ings]
                for ci in cis:
                    blk["ING"][atom][ci] += 1
                if rxA is not None:
                    blk["RX"][atom][rxA] += 1
                for ci in cis:
                    for ri in rxlist:
                        pi = pmap[ci, ri]
                        if pi >= 0:
                            blk["CNT"][atom][pi] += 1
            if win:
                for m, ings, blk in (("orig", ing_o, data["worig"][win]), ("corr", ing_c, data["wcorr"][win])):
                    blk["TOT"][atom] += 1
                    cis = [core_idx[c] for c in ings]
                    for ci in cis:
                        blk["ING"][atom][ci] += 1
                    if rxA is not None:
                        blk["RX"][atom][rxA] += 1
                    for ci in cis:
                        for ri in rxlist:
                            pi = pmap[ci, ri]
                            if pi >= 0:
                                blk["CNT"][atom][pi] += 1
        if (fi + 1) % 10 == 0:
            print("files", fi + 1, "records", nrec, "elapsed", round(time.time() - t0, 1), flush=True)
    stat = {"n_files": len(files), "n_records": nrec, "raw_unmapped": dict(atom_missing),
            "W1": nwin["W1"], "W2": nwin["W2"], "elapsed_sec": round(time.time() - t0, 1)}
    print("scan stat", stat, flush=True)
    meta = {"pairs": pairs, "rx_names": rx_names, "p_core": p_core, "p_rx": p_rx, "stat": stat}
    return data, meta

# ----------------------------------------------------------------------------- status
def evaluate(block, scope, meta):
    atoms = SCOPES[scope]
    N = int(sum(block["TOT"][a] for a in atoms))
    ing = np.zeros(len(CORE), np.int64); rx = np.zeros(len(meta["rx_names"]), np.int64)
    a = np.zeros(len(meta["pairs"]), np.int64)
    for at in atoms:
        ing += block["ING"][at]; rx += block["RX"][at]; a += block["CNT"][at]
    # extra: single atom ingredient count for diagnostic
    A = a.astype(np.float64)
    ingt = ing[meta["p_core"]].astype(np.float64)
    rxt = rx[meta["p_rx"]].astype(np.float64)
    B = ingt - A; C = rxt - A; D = N - A - B - C
    D = np.where(D < 0, np.maximum(N - ingt - rxt + A, 0), D)
    comp = (A > 0) & (B > 0) & (C > 0) & (D > 0)
    elig = a >= 3
    with np.errstate(divide="ignore", invalid="ignore"):
        ror = np.where(comp, (A * D) / (B * C), np.nan)
        se = np.sqrt(1.0 / A + 1.0 / B + 1.0 / C + 1.0 / D)
        lo = np.exp(np.log(ror) - 1.96 * se)
    pos = comp & elig & (lo > 1)
    return {"N": N, "ing": ing, "rx": rx, "a": a, "comp": comp, "elig": elig, "pos": pos,
            "ror": ror, "lo": lo, "cells_min": np.minimum(np.minimum(A, B), np.minimum(C, D))}

def scope_summary(ev):
    N = ev["N"]; ncomp = int(ev["comp"].sum()); nelig = int(ev["elig"].sum()); npos = int(ev["pos"].sum())
    return {"N": N, "computable": ncomp, "eligible": nelig, "positive": npos,
            "pct_pos_comp": round(100.0 * npos / ncomp, 4) if ncomp else None,
            "pct_pos_elig": round(100.0 * npos / nelig, 4) if nelig else None}

def transitions(ev1, ev2, mode):
    """mode 'allcomp' (S1) or 'common_elig' (S4)."""
    if mode == "allcomp":
        base = ev1["comp"] & ev2["comp"]
    else:
        base = ev1["elig"] & ev2["elig"]
    p1 = ev1["pos"][base]; p2 = ev2["pos"][base]
    out = {"common": int(base.sum()),
           "pos_both": int((p1 & p2).sum()), "neg_both": int((~p1 & ~p2).sum()),
           "pos_to_neg": int((p1 & ~p2).sum()), "neg_to_pos": int((~p1 & p2).sum())}
    out["net"] = out["neg_to_pos"] - out["pos_to_neg"]
    # computable in one scope only (allcomp table)
    out["comp_one_only"] = int((ev1["comp"] ^ ev2["comp"]).sum())
    return out

def decomp(ev1, ev2):
    E1, E2 = ev1["elig"], ev2["elig"]
    new = E2 & ~E1
    tr = transitions(ev1, ev2, "common_elig")
    tot = int(ev2["pos"].sum() - ev1["pos"].sum())
    newpos = int(ev2["pos"][new].sum())
    return {"total_change": tot, "common_change": tr["net"], "newly_eligible": int(new.sum()),
            "newly_eligible_pos": newpos, "identity_ok": (tot == tr["net"] + newpos),
            "new_rate": round(100.0 * newpos / int(new.sum()), 4) if new.sum() else None,
            "second_scope_elig_rate": round(100.0 * int(ev2["pos"].sum()) / int(E2.sum()), 4) if E2.sum() else None}

def tie_rank(x):
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    r = np.empty(len(x), dtype=np.float64)
    i = 0; n = len(x)
    while i < n:
        j = i + 1
        while j < n and xs[j] == xs[i]:
            j += 1
        r[order[i:j]] = (i + j + 1) / 2.0
        i = j
    return r

def rank_stats(ev1, ev2, pairs):
    both = ev1["comp"] & ev2["comp"]
    x = ev1["ror"][both]; y = ev2["ror"][both]
    rx = tie_rank(x); ry = tie_rank(y)
    # pearson on ranks = spearman
    rx0 = rx - rx.mean(); ry0 = ry - ry.mean()
    rho = float((rx0 * ry0).sum() / math.sqrt((rx0 ** 2).sum() * (ry0 ** 2).sum()))
    def top10(ev):
        idx = np.nonzero(ev["comp"])[0]
        order = sorted(idx.tolist(), key=lambda i: (-ev["ror"][i], pairs[i][0], pairs[i][1]))
        return order[:10]
    t1, t2 = top10(ev1), top10(ev2)
    inter = len(set(t1) & set(t2))
    return {"common_computable": int(both.sum()), "spearman": rho, "top10_overlap": inter,
            "top10_1": [pairs[i] for i in t1], "top10_2": [pairs[i] for i in t2]}

def q3_stats(evA, evB, pairs):
    cats = Counter(); n_strict = n_broad = n_common = n_common_comp = 0
    aA = evA["a"]; aB = evB["a"]
    for i in range(len(pairs)):
        ra3 = aA[i] >= 3; rb3 = aB[i] >= 3
        if ra3: n_strict += 1
        if rb3: n_broad += 1
        if ra3 and rb3 and evA["cells_min"][i] >= 0 and evB["cells_min"][i] >= 0:
            n_common += 1
            if evA["comp"][i] and evB["comp"][i]:
                n_common_comp += 1
            s, b = evA["pos"][i], evB["pos"][i]
            if s and b: cats["BOTH_POSITIVE"] += 1
            elif (not s) and (not b): cats["BOTH_NEGATIVE"] += 1
            elif s and not b: cats["STRICT_ONLY_POSITIVE"] += 1
            else: cats["BROAD_ONLY_POSITIVE"] += 1
    n_flip = cats["STRICT_ONLY_POSITIVE"] + cats["BROAD_ONLY_POSITIVE"]
    return {"n_observed_pairs": len(pairs), "n_strict_evaluable_pairs": n_strict,
            "n_broad_evaluable_pairs": n_broad, "n_common": n_common,
            "n_common_both_computable": n_common_comp,
            "BOTH_POSITIVE": cats["BOTH_POSITIVE"], "BOTH_NEGATIVE": cats["BOTH_NEGATIVE"],
            "STRICT_ONLY_POSITIVE": cats["STRICT_ONLY_POSITIVE"],
            "BROAD_ONLY_POSITIVE": cats["BROAD_ONLY_POSITIVE"],
            "N_flip": n_flip, "P_flip_pct": round(100.0 * n_flip / n_common, 4) if n_common else None}

def main():
    data, meta = scan()
    pairs = meta["pairs"]
    P = len(pairs)
    print("scan done; computing scopes ...", flush=True)
    EV = {"orig": {}, "corr": {}}
    for m in ("orig", "corr"):
        for sc in SCOPES:
            EV[m][sc] = evaluate(data[m], sc, meta)
    WEL = {"orig": {}, "corr": {}}
    for w in WINS:
        for m, blk in (("orig", data["worig"][w]), ("corr", data["wcorr"][w])):
            WEL[m][w] = {sc: evaluate(blk, sc, meta) for sc in ("A", "B", "C", "D")}

    res = {"meta_stat": meta["stat"], "pairs_count": P,
           "scopes": {}, "transitions_allcomp": {}, "transitions_common": {},
           "decomp": {}, "rank": {}, "q3": {}, "diagnostics": {}}
    for m in ("orig", "corr"):
        res["scopes"][m] = {sc: scope_summary(EV[m][sc]) for sc in SCOPES}
    # validation helpers
    for m in ("orig", "corr"):
        res["transitions_allcomp"][m] = {}
        res["transitions_common"][m] = {}
        res["decomp"][m] = {}
        res["rank"][m] = {}
        for a, b in (("A", "B"), ("A", "C"), ("B", "D"), ("C", "D"), ("A", "A2"), ("B", "B2")):
            res["transitions_allcomp"][m][f"{a}->{b}"] = transitions(EV[m][a], EV[m][b], "allcomp")
            res["transitions_common"][m][f"{a}->{b}"] = transitions(EV[m][a], EV[m][b], "common_elig")
        for a, b in (("A", "B"), ("A", "C"), ("B", "D"), ("C", "D")):
            res["decomp"][m][f"{a}->{b}"] = decomp(EV[m][a], EV[m][b])
            res["rank"][m][f"{a}->{b}"] = rank_stats(EV[m][a], EV[m][b], pairs)
    # overlap newly eligible (A->B vs A->C etc.)
    for m in ("orig", "corr"):
        EA, EB, EC, ED = (EV[m][s]["elig"] for s in "ABCD")
        d = {}
        d["B_not_A"] = int((EB & ~EA).sum()); d["C_not_A"] = int((EC & ~EA).sum())
        d["both_not_A"] = int((EB & EC & ~EA).sum())
        d["B_only"] = int((EB & ~EA & ~EC).sum()); d["C_only"] = int((EC & ~EA & ~EB).sum())
        d["D_only"] = int((ED & ~EA & ~EB & ~EC).sum())
        d["D_not_A"] = int((ED & ~EA).sum())
        res["diagnostics"][m] = d
    # per-window Q3
    for m in ("orig", "corr"):
        res["q3"][m] = {w:
            q3_stats(WEL[m][w]["A"], WEL[m][w]["B"], pairs) for w in WINS}
        # add N_A / N_B
        for w in WINS:
            res["q3"][m][w]["N_A"] = WEL[m][w]["A"]["N"]
            res["q3"][m][w]["N_B"] = WEL[m][w]["B"]["N"]
        res["q3"][m]["POOLED"] = q3_stats(EV[m]["A"], EV[m]["B"], pairs)
        res["q3"][m]["POOLED"]["N_A"] = EV[m]["A"]["N"]
        res["q3"][m]["POOLED"]["N_B"] = EV[m]["B"]["N"]

    # core 108 per-window rows
    p2rows = list(csv.DictReader(open(P2PAIRS, encoding="utf-8-sig")))
    core_pairs = [(r["ingredient"], r["reaction"]) for r in p2rows]
    pidx = {p: i for i, p in enumerate(pairs)}
    crows = {}
    for m in ("orig", "corr"):
        out = []
        for r in p2rows:
            p = (r["ingredient"], r["reaction"]); i = pidx[p]
            row = {"core_id": r["core_id"], "ingredient": r["ingredient"], "reaction": r["reaction"]}
            bits = {};
            for w in WINS:
                for sc in "ABCD":
                    row[f"{w}_a_{sc}"] = int(WEL[m][w][sc]["a"][i])
                comps = "".join("1" if WEL[m][w][sc]["comp"][i] else "0" for sc in "ABCD")
                eligs = "".join("1" if WEL[m][w][sc]["elig"][i] else "0" for sc in "ABCD")
                pat = "".join("1" if WEL[m][w][sc]["pos"][i] else "0" for sc in "ABCD")
                dec = all(WEL[m][w][sc]["comp"][i] and WEL[m][w][sc]["elig"][i] for sc in "ABCD")
                state = "not_decidable" if not dec else ("constant_0000" if pat == "0000" else ("constant_1111" if pat == "1111" else "flipped"))
                row[f"{w}_computable_ABCD"] = comps; row[f"{w}_eligible_ABCD"] = eligs
                row[f"{w}_decidable"] = int(dec); row[f"{w}_pattern_ABCD"] = pat
                row[f"{w}_internal_state"] = state
                row[f"{w}_matches_pooled"] = int(dec and pat == r["pattern_ABCD_pooled"])
            out.append(row)
        crows[m] = out
    # P1d 30 pairs a values
    p1d = list(csv.DictReader(open(P1D, encoding="utf-8-sig")))
    drows = {}
    for m in ("orig", "corr"):
        out = []
        for r in p1d:
            p = (r["ingredient"], r["reaction"]); i = pidx[p]
            row = {"pair_id": r.get("pair_id"), "ingredient": r["ingredient"], "reaction": r["reaction"]}
            for sc in "ABCD":
                row[f"a_{sc}"] = int(EV[m][sc]["a"][i])
                row[f"SDR_{sc}"] = int(EV[m][sc]["pos"][i])
                row[f"elig_{sc}"] = int(EV[m][sc]["elig"][i])
            out.append(row)
        drows[m] = out

    # LEE class breakdown for A->C common eligible (and transitions)
    clsmap = {}
    for r in csv.DictReader(open(TERMCLASS, encoding="utf-8-sig")):
        names = [r["reaction_name"].strip()]
        if r.get("name_variants"):
            names += [x.strip() for x in r["name_variants"].split(" | ")]
        for n in names:
            if n:
                clsmap.setdefault(n, r["classification"])
    unmapped = sorted({p[1] for p in pairs if p[1] not in clsmap})
    print("unmapped reaction names for class:", len(unmapped), unmapped[:10], flush=True)
    lee_stats = {}
    for m in ("orig", "corr"):
        EA, EC = EV[m]["A"]["elig"], EV[m]["C"]["elig"]
        base = EA & EC
        trans_p2n = EV[m]["A"]["pos"] & ~EV[m]["C"]["pos"] & base
        trans_n2p = ~EV[m]["A"]["pos"] & EV[m]["C"]["pos"] & base
        cnt = Counter(); den = Counter(); p2n = Counter(); n2p = Counter()
        for i, p in enumerate(pairs):
            if not base[i]:
                continue
            cl = clsmap.get(p[1], "UNMAPPED")
            den[cl] += 1
            if trans_p2n[i]: p2n[cl] += 1; cnt[cl] += 1
            if trans_n2p[i]: n2p[cl] += 1; cnt[cl] += 1
        lee_stats[m] = {"common": int(base.sum()), "den": dict(den), "p2n": dict(p2n), "n2p": dict(n2p),
                        "net": {k: n2p[k] - p2n[k] for k in den}}
    res["lee_ac_common"] = lee_stats
    res["clsmap_unmapped"] = unmapped
    # placeholders so json keys exist; window_diffs filled later below

    with open(os.path.join(OUT, "recompute_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "p2_core_rows_v13.json"), "w", encoding="utf-8") as fh:
        json.dump(crows, fh, ensure_ascii=False)
    with open(os.path.join(OUT, "p1d_30_rows_v13.json"), "w", encoding="utf-8") as fh:
        json.dump(drows, fh, ensure_ascii=False)

    # dump arrays for later checks
    extra = {f"{m}_{sc}_{k}": EV[m][sc][k] for m in EV for sc in SCOPES for k in ("a", "comp", "elig", "pos", "ror")}
    for m in ("orig", "corr"):
        for w in WINS:
            for sc in ("A", "B", "C", "D"):
                for k in ("a", "comp", "elig", "pos", "ror"):
                    extra[f"W_{m}_{w}_{sc}_{k}"] = WEL[m][w][sc][k]
    np.savez_compressed(os.path.join(OUT, "pair_status.npz"), **extra)

    # window-level differences between orig and corr
    wdiff = {"W1": {}, "W2": {}}
    for w in WINS:
        for sc in ("A", "B", "C", "D"):
            a1, a2 = WEL["orig"][w][sc], WEL["corr"][w][sc]
            out = []
            for i, pr in enumerate(pairs):
                if (bool(a1["pos"][i]) != bool(a2["pos"][i])) or (bool(a1["elig"][i]) != bool(a2["elig"][i])) or (bool(a1["comp"][i]) != bool(a2["comp"][i])):
                    out.append({"pair": list(pr), "a": [int(a1["a"][i]), int(a2["a"][i])],
                                "comp": [bool(a1["comp"][i]), bool(a2["comp"][i])],
                                "elig": [bool(a1["elig"][i]), bool(a2["elig"][i])],
                                "pos": [bool(a1["pos"][i]), bool(a2["pos"][i])],
                                "lo": [None if not math.isfinite(a1["lo"][i]) else round(float(a1["lo"][i]), 4),
                                       None if not math.isfinite(a2["lo"][i]) else round(float(a2["lo"][i]), 4)],
                                "ror": [None if not math.isfinite(a1["ror"][i]) else round(float(a1["ror"][i]), 4),
                                        None if not math.isfinite(a2["ror"][i]) else round(float(a2["ror"][i]), 4)]})
            wdiff[w][sc] = out
    res["window_diffs"] = wdiff

    with open(os.path.join(OUT, "recompute_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)

    # ---------- concise console report ----------
    print("\n=== SCOPE SUMMARY (orig vs corr) ===")
    for sc in SCOPES:
        o = res["scopes"]["orig"][sc]; c = res["scopes"]["corr"][sc]
        print(f"{sc:10s} N {o['N']:>9,} | comp {o['computable']:>6,} -> {c['computable']:>6,} | elig {o['eligible']:>6,} -> {c['eligible']:>6,} | pos {o['positive']:>6,} -> {c['positive']:>6,} | p/c {o['pct_pos_comp']:.2f}->{c['pct_pos_comp']:.2f} | p/e {o['pct_pos_elig']:.2f}->{c['pct_pos_elig']:.2f}")
    print("\n=== S1 all-comp transitions ===")
    for k in res["transitions_allcomp"]["orig"]:
        print(k, "orig", res["transitions_allcomp"]["orig"][k])
        print(" "*len(k), "corr", res["transitions_allcomp"]["corr"][k])
    print("\n=== S4 common-eligible transitions ===")
    for k in res["transitions_common"]["orig"]:
        print(k, "orig", res["transitions_common"]["orig"][k])
        print(" "*len(k), "corr", res["transitions_common"]["corr"][k])
    print("\n=== DECOMP ===")
    for k in res["decomp"]["orig"]:
        print(k, "orig", res["decomp"]["orig"][k])
        print(" "*len(k), "corr", res["decomp"]["corr"][k])
    print("\n=== RANK ===")
    for k in res["rank"]["orig"]:
        print(k, "orig", {x: res["rank"]["orig"][k][x] for x in ("common_computable", "spearman", "top10_overlap")})
        print(" "*len(k), "corr", {x: res["rank"]["corr"][k][x] for x in ("common_computable", "spearman", "top10_overlap")})
    print("\n=== Q3 ===")
    for m in ("orig", "corr"):
        for w in ("W1", "W2", "POOLED"):
            print(m, w, res["q3"][m][w])
    print("\n=== overlap diagnostics ===")
    print("orig", res["diagnostics"]["orig"])
    print("corr", res["diagnostics"]["corr"])
    print("\n=== LEE A->C common ===")
    for m in ("orig", "corr"):
        print(m, res["lee_ac_common"][m])
    # P2 validation: orig crows vs frozen CSV
    bad = 0
    for r, o in zip(p2rows, crows["orig"]):
        for sc in "ABCD":
            for w in WINS:
                if str(o[f"{w}_a_{sc}"]) != r[f"{w}_a_{sc}"]:
                    bad += 1
                    if bad < 15: print("A-MISMATCH", r["core_id"], w, sc, r[f"{w}_a_{sc}"], o[f"{w}_a_{sc}"])
        for w in WINS:
            if o[f"{w}_computable_ABCD"] != r[f"{w}_computable_ABCD"] or o[f"{w}_eligible_ABCD"] != r[f"{w}_eligible_ABCD"] or o[f"{w}_pattern_ABCD"] != r[f"{w}_pattern_ABCD"]:
                bad += 1
                if bad < 25: print("MISMATCH", r["core_id"], w, o[f"{w}_a_A"], r[f"{w}_a_A"])
    print("P2 orig mismatch cells:", bad, flush=True)
    # D1 orig validation
    d1 = list(csv.DictReader(open(D1, encoding="utf-8-sig")))
    bad = 0
    for i, r in enumerate(d1):
        for sc in "ABCD":
            if int(r[f"{sc}_a"]) != int(EV["orig"][sc]["a"][i]): bad += 1
            if (r[f"{sc}_computable"] == "1") != bool(EV["orig"][sc]["comp"][i]): bad += 1
            if (r[f"{sc}_eligible"] == "1") != bool(EV["orig"][sc]["elig"][i]): bad += 1
            if (r[f"{sc}_SDR"] == "1") != bool(EV["orig"][sc]["pos"][i]): bad += 1
    print("D1 orig mismatches:", bad, flush=True)
    # P1d orig validation
    bad = 0
    for r, o in zip(p1d, drows["orig"]):
        for sc in "ABCD":
            if str(o[f"a_{sc}"]) != r[f"a_{sc}"]:
                bad += 1; print("P1D MISMATCH", r["pair_id"], sc, r[f"a_{sc}"], o[f"a_{sc}"])
    print("P1d orig mismatch:", bad, "| P1d corr diffs:")
    for ro, rc in zip(drows["orig"], drows["corr"]):
        if any(ro[f"a_{sc}"] != rc[f"a_{sc}"] for sc in "ABCD"):
            print("  ", ro["pair_id"], ro["ingredient"], ro["reaction"], [ro[f"a_{sc}"] for sc in "ABCD"], "->", [rc[f"a_{sc}"] for sc in "ABCD"])
    print("\n=== WINDOW DIFFS orig->corr ===")
    for w in WINS:
        for sc in ("A", "B", "C", "D"):
            print(w, sc, len(wdiff[w][sc]))
            for x in wdiff[w][sc]:
                print("   ", x)
    print("DONE")

if __name__ == "__main__":
    main()
