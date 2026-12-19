#!/usr/bin/env python3
"""WP4 figure redraw v11 — Figure 1-4, no in-figure titles or captions.

Layout is authored in INCH coordinates (1 data unit = 1 inch) so that every box
height is computed from the number of text lines it must hold; text can no longer
overflow a box. Data are read-only from frozen CSVs with run-time assertions.

v11 change: all figure-number titles and one-line explanations were removed from the
image itself; numbering and captions live only in the manuscript text, and the
panel letters (A/B, a/b) are kept because the captions refer to them.

Figure-specific design:
  F1  analytic flow, both branches fully arrowed, status legend.
  F2  6x18 core grid for the pooled and safety-domain analyses; changed cells are
      outlined; the 13 changed pairs are explained as a set relation (7 + 6 over an
      overlap of 25), not as a third parallel category.
  F3  domain sensitivity; the 13 / 40 bounds are attributed in-panel; denominators
      and the flip definition are stated in the note band.
  F4  nested classification tree carrying code counts and occurrence counts at every
      node, plus the occurrence distribution; tree and bars reconcile exactly.
"""
from pathlib import Path
import csv

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Ellipse
from matplotlib.ticker import FuncFormatter

ROOT = Path("D:/Workdata/Research project/3.Veterinary_Intelligence")
VAL = ROOT / "09_Full_Scope_Screening/09D_term_consistency/validation"
OUT = ROOT / "09_Full_Scope_Screening/09D_term_consistency/submission/5.Research in Veterinary Science（RVS）/_work/v13_figures/out"
OUT.mkdir(parents=True, exist_ok=True)

W1D = ROOT / "10_Manuscript_Decision/W1D_authoritative_table.csv"
SCOPE = ROOT / "09_Full_Scope_Screening/results/02_scope_counts.csv"
DOMAIN = ROOT / "08_Robustness_Analysis/08A_report_domain/08A_domain_comparison.csv"

plt.rcParams.update({
    "font.family": "Times New Roman",
    "font.size": 9.6,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "axes.linewidth": 1.0,
    "savefig.dpi": 600,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.06,
})

# Okabe-Ito colour-blind-safe palette (verified distinguishable for all
# common colour-vision deficiencies). Semantic assignment is consistent
# across all four figures:
#   BLUE   = eligible / denominator / completed analysis
#   VERM   = the key SDR-positive signal / primary comparison  (emphatic)
#   ORANGE = boundary, caveat, lower bound                     (cautionary)
#   TEAL   = LEE / secondary positive
#   GREY   = background, non-signal, structural
INK, SUB, MUTE, RULE = "#1B1F23", "#4A5259", "#767F88", "#C6CDD3"
BLUE_L, BLUE_M, BLUE_D = "#DCE9F5", "#7BA6CC", "#1F6FB2"   # Okabe-Ito sky blue family
VERM, VERM_L, VERM_D = "#D55E00", "#F6DDCB", "#A84800"     # Okabe-Ito vermilion
ORANGE, ORANGE_L, ORANGE_D = "#E69F00", "#FCF0D0", "#A87200"  # Okabe-Ito orange
TEAL, TEAL_L = "#009E73", "#CFE9E0"                         # Okabe-Ito bluish green
GRAY_L, GRAY_M, GRAY_D = "#EEF1F3", "#B7C0C7", "#87919A"

# Backward-compatible aliases used by the v6 geometry code.
RED, RED_L, RED_D = VERM, VERM_L, VERM_D
AMBER_L, AMBER_M, AMBER_D = ORANGE_L, ORANGE, ORANGE_D

# Frozen occurrence counts quoted verbatim from 09D0R_adjudication_report_v1.0 §2.2
# (not recalculated here); they are asserted to sum to the frozen grand total.
OCC = dict(total=3_419_273, lee=498_185, lee_pathogen=407_951, ambiguous=29_269,
           nonee=2_921_088, clinical_event=772_949, residual=2_118_870,
           nonee_strict=2_891_819)
assert OCC["lee"] + OCC["ambiguous"] + OCC["clinical_event"] + OCC["residual"] == OCC["total"]
assert OCC["clinical_event"] + OCC["residual"] + OCC["ambiguous"] == OCC["nonee"]
assert OCC["clinical_event"] + OCC["residual"] == 2_891_819
assert OCC["lee"] + OCC["ambiguous"] + OCC["nonee_strict"] == OCC["total"]
assert OCC["clinical_event"] + OCC["residual"] == OCC["nonee_strict"]


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def save(fig, stem):
    """v8: 仅出 600 dpi LZW TIFF（Elsevier 组合线条图要求），数据链与 v7 完全一致。"""
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{stem}.{ext}", format=ext)
    fig.savefig(OUT / f"{stem}.tif", format="tiff", dpi=600,
                pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)
    print("written", stem, "(tif 600dpi/png/svg)")


class Canvas:
    """Axes whose data units are inches."""

    def __init__(self, fig, rect, pad=0.0):
        w = rect[2] * fig.get_figwidth()
        h = rect[3] * fig.get_figheight()
        self.ax = fig.add_axes(rect)
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(0, h)
        self.ax.axis("off")
        self.W, self.H = w, h

    def box(self, x0, y0, x1, y1, fc, ec, lw=1.0, ls="-", r=0.06):
        self.ax.add_patch(FancyBboxPatch(
            (x0, y0), x1 - x0, y1 - y0,
            boxstyle=f"round,pad=0,rounding_size={r}",
            linewidth=lw, edgecolor=ec, facecolor=fc, linestyle=ls, zorder=1))

    def node(self, x, ytop, w, title, lines, fs_t=7.6, fs_b=7.0,
             fc=BLUE_L, ec=BLUE_D, pad=0.11, gap=0.05, ls="-", lw=1.0):
        """Draw a box whose height follows its content. Returns the height."""
        lt = fs_t * 1.22 / 72
        lb = fs_b * 1.46 / 72
        h = pad + lt + gap + len(lines) * lb + pad
        self.box(x, ytop - h, x + w, ytop, fc, ec, lw=lw, ls=ls)
        xc = x + w / 2
        self.ax.text(xc, ytop - pad, title, ha="center", va="top",
                     fontsize=fs_t, fontweight="bold", color=INK, linespacing=1.2)
        self.ax.text(xc, ytop - pad - lt - gap, "\n".join(lines), ha="center",
                     va="top", fontsize=fs_b, color=SUB, linespacing=1.46)
        return h

    def band(self, ytop, h, title, lines, fs_t=7.5, fs_b=6.9,
             fc=AMBER_L, ec=AMBER_M, ls="-", lw=1.0):
        self.box(0, ytop - h, self.W, ytop, fc, ec, lw=lw, ls=ls)
        self.ax.text(self.W / 2, ytop - 0.10, title, ha="center", va="top",
                     fontsize=fs_t, fontweight="bold", color=ec if ec != RULE else INK)
        self.ax.text(self.W / 2, ytop - 0.10 - fs_t * 1.4 / 72, "\n".join(lines),
                     ha="center", va="top", fontsize=fs_b,
                     color=ec if ec != RULE else SUB, linespacing=1.5)

    def arrow(self, x0, y0, x1, y1, color="#5B7386"):
        self.ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>",
                                          mutation_scale=8, linewidth=1.1,
                                          color=color, shrinkA=0, shrinkB=0, zorder=3))


def note_band(fig, rect, text, fc="#F7F9FA", ec=RULE, fs=6.2):
    ax = fig.add_axes(rect)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.004, 0.04), 0.992, 0.92,
                                boxstyle="round,pad=0,rounding_size=0.02",
                                linewidth=0.8, edgecolor=ec, facecolor=fc))
    ax.text(0.016, 0.5, text, ha="left", va="center", fontsize=fs,
            color=SUB, linespacing=1.62)


# ---------------------------------------------------------------------------
# Figure 1
# ---------------------------------------------------------------------------
def fig1():
    fig = plt.figure(figsize=(7.2, 8.4))
    c = Canvas(fig, [0.015, 0.012, 0.97, 0.945])
    W, H = c.W, c.H

    col_w = 3.16
    xl, xr = 0.02, W - col_w - 0.02

    stages = [
        ("Data source",
         ["openFDA Animal and Veterinary adverse-event reports",
          "159 ZIP files  ·  export date 2026-11-18  ·  1,378,854 reports"], None),
        ("Report-level identity",
         ["unique_aer_id_number, de-duplicated",
          "report_id is not used as a key"],
         ("Reporting-domain classification",
          ["12 raw report types  →  6 domains",
           "Safety 889,642  ·  LOEE 261,264  ·  Defect 166,340",
           "Both 61,385  ·  Other 217  ·  Missing 6"])),
        ("Module A  ·  disproportionality screening",
         ["term key: veddra_term_name",
          "10,996 candidate ingredient–reaction pairs",
          "full-database layer"],
         ("Module B  ·  terminology classification",
          ["term key: veddra_term_code",
           "3,123 reaction codes",
           "LEE / Ambiguous / Non-LEE"])),
        ("Core grid",
         ["6 ingredients × 18 reactions = 108 pairs",
          "SDR+ defined as a ≥ 3 and ROR lower bound > 1"],
         ("Classification result",
          ["LEE 147  ·  Ambiguous 2  ·  Non-LEE 2,974",
           "2,961 = no evidence of LEE (residual)"])),
        ("Results  ·  sensitivity layer",
         ["core grid: 32 pooled / 31 Safety-only",
          "13 pairs changed status",
          "full database: 249 of 6,998 = 3.5582%"],
         ("Results  ·  terminology layer",
          ["498,185 LEE term–report occurrences",
           "= 14.5699% of 3,419,273"])),
    ]

    # pre-compute heights
    def hgt(lines, fs_t=7.6, fs_b=7.0):
        return 0.11 + fs_t * 1.22 / 72 + 0.05 + len(lines) * fs_b * 1.46 / 72 + 0.11

    heights = []
    for left, right in [(s[0], s[1:]) for s in stages]:
        h = hgt(right[0])
        if right[1] is not None:
            h = max(h, hgt(right[1][1]))
        heights.append(h)

    fixed = 0.56 + 0.56 + 0.60 + 0.20        # boundary, verification, red, legend
    n_gap = 8
    gap = (H - 0.10 - sum(heights) - fixed) / n_gap
    assert gap > 0.18, f"vertical space insufficient (gap={gap:.2f})"

    y = H
    ys = []
    for i, ((head, lines, right), h) in enumerate(zip(stages, heights)):
        if i:
            y -= gap
        ys.append((y, h))
        if right is None:
            c.node(0.02, y, W - 0.04, head, lines, fc=BLUE_L, ec=BLUE_D)
        else:
            c.node(xl, y, col_w, head, lines, fc=BLUE_L, ec=BLUE_D)
            c.node(xr, y, col_w, right[0], right[1], fc=BLUE_L, ec=BLUE_D)
        y -= h

    for i in range(4):
        y_from = ys[i][0] - ys[i][1]
        y_to = ys[i + 1][0]
        for x in (xl + col_w / 2, xr + col_w / 2):
            c.arrow(x, y_from, x, y_to + 0.02)

    # boundary
    y -= gap
    c.band(y, 0.56, "Boundary between the two modules",
           ["Modules A and B use different term-identity keys (reaction name vs reaction code).",
            "A frozen crosswalk gives every observed name a unique LEE status; full cell-by-cell reconciliation is not performed."],
           fs_t=7.4, fs_b=6.9)
    for x in (xl + col_w / 2, xr + col_w / 2):
        c.arrow(x, ys[-1][0] - ys[-1][1], x, y, "#B07A1E")
    y -= 0.56

    # verification
    y -= gap
    hver = c.node(xl, y, 4.30, "Internal verification",
                  ["independent ROR recomputation, max difference 0.0005  ·  15/15 table check",
                   "20/20 synthetic  ·  78/78 independent re-implementation",
                   "internal consistency, not external validity"], fc=BLUE_L, ec=BLUE_D)
    c.node(W - 2.32, y, 2.30, "No external clinical gold standard", [],
           fc=AMBER_L, ec=AMBER_M)
    y -= max(hver, 0.56)

    # legend
    y -= gap * 0.8
    lx = 0.02
    for fc, ec, ls, lab in [(BLUE_L, BLUE_D, "-", "Analysis completed"),
                            (AMBER_L, AMBER_M, "-", "Boundary / limitation")]:
        c.box(lx, y - 0.11, lx + 0.13, y, fc, ec, ls=ls, r=0.02)
        c.ax.text(lx + 0.19, y - 0.055, lab, ha="left", va="center",
                  fontsize=6.6, color=SUB)
        lx += 0.19 + len(lab) * 0.047 + 0.34

    save(fig, "Figure1_flow_v7")


# ---------------------------------------------------------------------------
# Figure 2
# ---------------------------------------------------------------------------
def fig2():
    data = rows(W1D)
    ings = list(dict.fromkeys(r["ingredient"] for r in data))
    rx = list(dict.fromkeys(r["reaction"] for r in data))
    assert len(data) == 108 and len(ings) == 6 and len(rx) == 18
    idx = {(r["ingredient"], r["reaction"]): r for r in data}
    pooled = np.array([[int(idx[(i, r)]["pooled_SDR"]) for i in ings] for r in rx])
    safety = np.array([[int(idx[(i, r)]["safety_SDR"]) for i in ings] for r in rx])
    assert pooled.sum() == 32 and safety.sum() == 31
    assert int((pooled != safety).sum()) == 13
    P = {(i, r) for r in rx for i in ings if idx[(i, r)]["pooled_SDR"] == "1"}
    S = {(i, r) for r in rx for i in ings if idx[(i, r)]["safety_SDR"] == "1"}
    assert (len(P), len(S), len(P & S), len(P - S), len(S - P)) == (32, 31, 25, 7, 6)

    short = ["R01  Vomiting", "R02  Diarrhoea", "R03  Lethargy", "R04  Emesis",
             "R05  Ineffective, heartworm larvae", "R06  Lack of efficacy — flea",
             "R07  Anorexia", "R08  Lack of efficacy — NOS",
             "R09  Lack of efficacy — heartworm", "R10  Death",
             "R11  Lack of efficacy — hookworm", "R12  Depression",
             "R13  Seizure NOS", "R14  Ataxia", "R15  Accidental exposure",
             "R16  Death by euthanasia", "R17  Unpalatable", "R18  Elevated ALT"]
    xlab = [i.capitalize() for i in ings]

    fig = plt.figure(figsize=(7.4, 6.3))

    ax1 = fig.add_axes([0.215, 0.360, 0.315, 0.495])
    ax2 = fig.add_axes([0.575, 0.360, 0.315, 0.495])

    for ax, mat, is_b in ((ax1, pooled, False), (ax2, safety, True)):
        ax.set_xlim(-0.5, 5.5); ax.set_ylim(17.5, -0.5)
        ax.set_xticks(range(6)); ax.set_yticks(range(18))
        ax.set_xticklabels(xlab, rotation=90, ha="center", va="top",
                           fontsize=7.0, color=INK)
        ax.tick_params(axis="x", length=0, pad=4)
        ax.tick_params(axis="y", length=0, pad=4)
        for s in ax.spines.values():
            s.set_color(RULE); s.set_linewidth(0.9)
        for y in range(18):
            for x in range(6):
                hit = mat[y, x] == 1
                ax.add_patch(Rectangle((x - 0.5, y - 0.5), 1, 1,
                                       facecolor=VERM if hit else GRAY_L,
                                       edgecolor="white", linewidth=1.0, zorder=1))
                if hit:
                    ax.text(x, y, "+", ha="center", va="center", color="white",
                            fontsize=9.0, fontweight="bold", zorder=2)
                if is_b and pooled[y, x] != safety[y, x]:
                    ax.add_patch(Rectangle((x - 0.5, y - 0.5), 1, 1, facecolor="none",
                                           edgecolor="#0B1220", linewidth=2.2, zorder=4))

    ax1.set_yticklabels(short, fontsize=6.9, color=INK)
    ax2.set_yticklabels([])
    ax1.set_title("A   Pooled (all reports)  ·  32 SDR+", fontsize=9.6, fontweight="bold",
                  color=INK, pad=7, loc="left")
    ax2.set_title("B   Safety domain only  ·  31 SDR+  (outlined = changed)", fontsize=9.6,
                  fontweight="bold", color=INK, pad=7, loc="left")
    
    # set relation — the narrative centre of the figure
    axv = fig.add_axes([0.060, 0.045, 0.46, 0.215])
    axv.set_xlim(0, 1); axv.set_ylim(0, 1); axv.axis("off")
    axv.add_patch(Ellipse((0.375, 0.52), 0.40, 0.52, facecolor=VERM_L, edgecolor=VERM,
                          lw=1.4, alpha=0.9))
    axv.add_patch(Ellipse((0.615, 0.52), 0.38, 0.52, facecolor=TEAL_L, edgecolor=TEAL,
                          lw=1.4, alpha=0.85))
    axv.text(0.235, 0.88, "Pooled", ha="center", va="top", fontsize=7.4,
             fontweight="bold", color=VERM)
    axv.text(0.765, 0.88, "Safety-only", ha="center", va="top", fontsize=7.4,
             fontweight="bold", color=TEAL)
    axv.text(0.245, 0.52, "7\nlost", ha="center", va="center", fontsize=8.2,
             fontweight="bold", color=VERM_D)
    axv.text(0.495, 0.52, "25", ha="center", va="center", fontsize=11.0,
             fontweight="bold", color=INK)
    axv.text(0.495, 0.22, "shared", ha="center", va="center", fontsize=6.4, color=SUB)
    axv.text(0.745, 0.52, "6\ngained", ha="center", va="center", fontsize=8.2,
             fontweight="bold", color=TEAL)

    # reading key
    axk = fig.add_axes([0.585, 0.045, 0.30, 0.215])
    axk.set_xlim(0, 1); axk.set_ylim(0, 1); axk.axis("off")
    axk.text(0.02, 0.96, "HOW TO READ THE GRID", fontsize=7.6, fontweight="bold",
             color=INK, va="top")
    keys = [(VERM, "SDR+ in that domain"),
            (GRAY_L, "not SDR+ (or not computable)"),
            ("#0B1220", "status changed between A and B")]
    for j, (fc, lab) in enumerate(keys):
        yy = 0.74 - j * 0.21
        if fc == "#0B1220":
            axk.add_patch(Rectangle((0.03, yy - 0.055), 0.11, 0.11, facecolor="none",
                                    edgecolor=fc, linewidth=1.8))
        else:
            axk.add_patch(Rectangle((0.03, yy - 0.055), 0.11, 0.11, facecolor=fc,
                                    edgecolor="white", linewidth=0.8))
        axk.text(0.19, yy, lab, ha="left", va="center", fontsize=6.8, color=SUB)
    axk.text(0.02, 0.04, "Rows: 18 reaction terms · Columns: 6 ingredients",
             ha="left", va="bottom", fontsize=6.4, color=MUTE)
    save(fig, "Figure2_core108_heatmap_v7")


# ---------------------------------------------------------------------------
# Figure 3
# ---------------------------------------------------------------------------
def fig3():
    scope = {r["category"]: int(r["count"]) for r in rows(SCOPE)}
    n_cand = scope["all_candidate_pairs"]
    # frozen 02_scope_counts.csv holds the pre-specified substring-rule values;
    # v1.3 primary = boundary-aware matching: strict 6,998; broad 7,334; common 6,998
    assert (scope["strict_evaluable_pairs"], scope["broad_evaluable_pairs"],
            scope["common_evaluable_pairs"], n_cand) == (7000, 7336, 7000, 10996)
    n_strict, n_broad, n_common = 6998, 7334, 6998

    dom = rows(DOMAIN)
    by = {}
    for r in dom:
        by.setdefault(r["domain"], []).append(r)
    order = ["POOLED", "STRICT_SAFETY", "BROAD_SAFETY", "DEFECT_SAFETY", "LOEE_EXCLUDED"]
    sdr = {d: sum(1 for r in by[d] if r["SDR"] == "1") for d in order}
    assert [sdr[d] for d in order] == [32, 31, 33, 13, 40]
    N = {d: int(by[d][0]["reports_N"]) for d in order}
    assert sum(1 for r in by["DEFECT_SAFETY"] if r["insufficient"] == "1") == 28

    fig = plt.figure(figsize=(8.2, 5.4))

    # Panel A
    axA = fig.add_axes([0.115, 0.240, 0.365, 0.630])
    names = ["Candidate pairs", "Strict SDR-eligible", "Broad SDR-eligible", "Common SDR-eligible"]
    vals = [n_cand, n_strict, n_broad, n_common]
    yy = np.arange(4)[::-1]
    axA.barh(yy, vals, height=0.60, color=[GRAY_M, BLUE_M, BLUE_M, BLUE_D],
             edgecolor="white", linewidth=0.8)
    for y, v in zip(yy, vals):
        axA.text(v + 200, y, f"{v:,}", va="center", ha="left", fontsize=8.2,
                 fontweight="bold", color=INK)
    axA.set_yticks(yy); axA.set_yticklabels(names, fontsize=8.0, color=INK)
    axA.set_xlim(0, 13500); axA.set_ylim(-0.7, 3.7)
    axA.set_xticks([0, 4000, 8000, 12000])
    axA.set_xlabel("Ingredient–reaction pairs", fontsize=8.0, color=SUB, labelpad=5)
    axA.tick_params(axis="x", labelsize=7.4, length=2, colors=SUB)
    axA.tick_params(axis="y", length=0)
    for s in ("top", "right"):
        axA.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        axA.spines[s].set_color(RULE)
    axA.xaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{int(v):,}"))
    axA.set_title("A   Full-database layer", fontsize=9.6, fontweight="bold",
                  color=INK, loc="left", pad=10)

    # Panel B
    axB = fig.add_axes([0.600, 0.240, 0.365, 0.630])
    labels = ["Pooled\n1,378,854", "Strict\nSafety\n889,642", "Broad\nSafety\n951,027",
              "Defect–\nSafety\n12,073", "LOEE-\nexcluded\n1,056,205"]
    y = [sdr[d] for d in order]
    # primary scopes = vermilion, bound scopes = orange, comparison = blue
    cols = [VERM, VERM, BLUE_M, ORANGE, VERM]
    bars = axB.bar(range(5), y, width=0.62, color=cols,
                   edgecolor="white", linewidth=0.8)
    for b, v in zip(bars, y):
        axB.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v}", ha="center",
                 va="bottom", fontsize=9.2, fontweight="bold", color=INK)
    axB.set_xticks(range(5))
    axB.set_xticklabels(labels, fontsize=6.9, color=INK, linespacing=1.15)
    axB.set_ylim(0, 52); axB.set_xlim(-0.62, 4.62)
    axB.set_ylabel("SDR-positive pairs", fontsize=8.0, color=SUB)
    axB.tick_params(axis="y", labelsize=7.4, length=2, colors=SUB)
    axB.tick_params(axis="x", length=0, pad=3)
    for s in ("top", "right"):
        axB.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        axB.spines[s].set_color(RULE)
    axB.set_title("B   Report-domain layer", fontsize=9.6, fontweight="bold",
                  color=INK, loc="left", pad=10)

    save(fig, "Figure3_domain_sensitivity_v7")


# ---------------------------------------------------------------------------
# Figure 4
# ---------------------------------------------------------------------------
def fig4():
    fig = plt.figure(figsize=(8.2, 5.4))

    c = Canvas(fig, [0.015, 0.200, 0.600, 0.690])
    W, H = c.W, c.H
    ax = c.ax
    ax.text(0, H, "(a)  Classification tree", fontsize=9.6, fontweight="bold",
            color=INK, va="top")

    x_code, x_occ, x_pct = 3.05, 3.95, 4.55
    # lvl, name, codes, occurrences, %, fill, edge, emphasis
    rows = [
        (0, "3,123 reaction codes  (veddra_term_code)", "3,123", "3,419,273", "100%", GRAY_L, GRAY_M, True),
        (1, "LEE", "147", "498,185", "14.57%", VERM_L, VERM, True),
        (1, "Ambiguous", "2", "29,269", "0.86%", ORANGE_L, ORANGE, False),
        (1, "Non-LEE", "2,974", "2,891,819", "84.57%", BLUE_L, BLUE_D, True),
        (2, "Clinical event (confirmed)", "13", "772,949", "22.60%", "#FFFFFF", GRAY_D, False),
        (2, "Residual (no evidence of LEE)", "2,961", "2,118,870", "61.97%", "#FFFFFF", GRAY_D, False),
    ]

    ytop = H - 0.34
    ax.text(x_code, ytop, "Codes", ha="right", va="bottom", fontsize=7.0,
            fontweight="bold", color=SUB)
    ax.text(x_occ, ytop, "Occurrences", ha="right", va="bottom",
            fontsize=7.0, fontweight="bold", color=SUB)
    ax.text(x_pct, ytop, "% of all", ha="right", va="bottom", fontsize=7.0,
            fontweight="bold", color=SUB)
    ax.plot([0, x_pct], [ytop - 0.05, ytop - 0.05], color=RULE, lw=0.8)

    row_h = 0.36
    y = ytop - 0.12
    centres = {}
    for lvl, name, code, occ, pct, fc, ec, emph in rows:
        y -= row_h
        if lvl == 0:
            ax.add_patch(Rectangle((0.0, y + 0.03), x_pct, row_h - 0.06,
                                   facecolor=fc, edgecolor="none", zorder=0))
        indent = 0.10 + 0.42 * lvl
        centres[name] = (indent + 0.04, y + 0.16)
        ax.add_patch(FancyBboxPatch((indent - 0.10, y + 0.07), 0.11, 0.18,
                     boxstyle="round,pad=0,rounding_size=0.02",
                     facecolor=fc, edgecolor=ec, lw=1.0, zorder=2))
        ax.text(indent + 0.08, y + 0.16, name, ha="left", va="center",
                fontsize=7.8 if lvl < 2 else 7.2,
                fontweight="bold" if emph else "normal", color=INK, zorder=3)
        ax.text(x_code, y + 0.16, code, ha="right", va="center", fontsize=7.8,
                fontweight="bold" if lvl <= 1 else "normal", color=INK)
        ax.text(x_occ, y + 0.16, occ, ha="right", va="center", fontsize=7.8,
                fontweight="bold" if lvl <= 1 else "normal", color=INK)
        ax.text(x_pct, y + 0.16, pct, ha="right", va="center", fontsize=7.8,
                fontweight="bold" if emph else "normal",
                color=(ec if lvl == 1 else (SUB if lvl else INK)))
    ax.plot([0, x_pct], [y + 0.02, y + 0.02], color=RULE, lw=0.8)

    # real connector lines: parent spine -> each child
    def connect(parent, child, col):
        px, py = centres[parent]
        cx, cy = centres[child]
        ax.plot([px - 0.02, px - 0.02], [py - 0.18, cy + 0.16],
                color=col, lw=1.0, zorder=1)
        ax.plot([px - 0.02, cx - 0.11], [cy + 0.16, cy + 0.16],
                color=col, lw=1.0, zorder=1)
    root = "3,123 reaction codes  (veddra_term_code)"
    connect(root, "LEE", VERM)
    connect(root, "Ambiguous", ORANGE)
    connect(root, "Non-LEE", BLUE_D)
    connect("Non-LEE", "Clinical event (confirmed)", GRAY_D)
    connect("Non-LEE", "Residual (no evidence of LEE)", GRAY_D)


    # (b) occurrence distribution
    axb = fig.add_axes([0.650, 0.285, 0.335, 0.570])
    axb.bar([0, 1], [OCC["lee"], OCC["nonee_strict"]], width=0.5,
            color=[VERM, BLUE_M], edgecolor="white", linewidth=0.8)
    axb.set_xticks([0, 1])
    axb.set_xticklabels(["147 LEE codes\n498,185 (14.57%)",
                         "2,974 Non-LEE codes\n2,891,819 (84.57%)"], fontsize=7.6, color=INK)
    axb.set_ylim(0, 3_900_000); axb.set_xlim(-0.55, 1.55)
    axb.set_yticks([0, 1_000_000, 2_000_000, 3_000_000])
    axb.yaxis.set_major_formatter(FuncFormatter(lambda v, p: "0" if v == 0 else f"{int(v/1e6)}M"))
    axb.tick_params(axis="y", labelsize=7.4, length=2, colors=SUB)
    axb.tick_params(axis="x", length=0, pad=4)
    for sp in ("top", "right"):
        axb.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        axb.spines[sp].set_color(RULE)
    axb.set_title("(b)  Occurrence distribution", fontsize=9.6, fontweight="bold",
                  color=INK, loc="left", pad=10)
    axb.axhline(OCC["total"], color=VERM, lw=1.0, ls=(0, (4, 3)), xmin=0.02, xmax=0.98)
    axb.text(1.5, OCC["total"] + 70000, "total 3,419,273", ha="right", va="bottom",
             fontsize=7.0, color=VERM_D)
    axb.text(0.5, 0.96, "2 Ambiguous codes (29,269; 0.86%) are in (a), not drawn here",
             transform=axb.transAxes, ha="center", va="top", fontsize=6.4, color=MUTE)
    save(fig, "Figure4_LEE_classification_v7")


if __name__ == "__main__":
    fig1(); fig3()   # only the two figures whose numbers changed under the primary matching
    print("done ->", OUT)
