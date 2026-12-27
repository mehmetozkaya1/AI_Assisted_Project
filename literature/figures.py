"""Figures for the IEEE paper (Fig. 1-4), drawn from results/analysis/main/*.csv.

    python literature/figures.py        -> literature/figures/fig1_pipeline.png ... fig4_validation.png

One-column figures (88 mm wide), 600 dpi PNG, Arial 7-8 pt. Colours: the first four slots of the validated
categorical palette (blue, orange, aqua, yellow; adjacent CVD dE >= 11.8) plus a neutral grey for "alive /
other". Every segment carries a direct value label, so print in greyscale stays readable.
"""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "results" / "analysis" / "main"
OUT = ROOT / "literature" / "figures"

BLUE, ORANGE, AQUA, YELLOW, GREY = "#257de0", "#f47230", "#00b894", "#f2a600", "#c9c9c9"
INK, INK2, AXIS = "#191919", "#666666", "#c2c2c2"
MM = 1 / 25.4
COL_W = 88 * MM

plt.rcParams.update({
    "font.family": "Arial", "font.size": 7.5, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 600, "legend.frameon": False,
})


def _csv(name):
    with (ANALYSIS / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _label_color(fill):
    return INK if fill in (YELLOW, GREY, AQUA) else "white"


def stacked(ax, rows, segments, colors, total_label=None, min_label=4.0):
    """rows: list of (name, [values in %]); horizontal 100 % bars with a 1 pt white gap between segments."""
    for i, (name, vals) in enumerate(rows):
        left = 0.0
        for v, c in zip(vals, colors):
            if v <= 0:
                continue
            ax.barh(i, v, left=left, color=c, height=0.62, edgecolor="white", linewidth=1.0)
            if v >= min_label:
                ax.text(left + v / 2, i, f"{v:.0f}", ha="center", va="center", fontsize=6.8,
                        color=_label_color(c))
            left += v
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color="#e7e7e7", linewidth=0.5)
    ax.set_axisbelow(True)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors]
    ax.legend(handles, segments, ncol=len(segments), loc="lower left", bbox_to_anchor=(-0.02, 1.0),
              fontsize=6.8, handlelength=1.0, columnspacing=0.9, handletextpad=0.4)


# ---------------------------------------------------------------------------------------------- Fig. 1
def fig_pipeline():
    fig, ax = plt.subplots(figsize=(COL_W, 92 * MM))
    ax.set_xlim(-5, 100)
    ax.set_ylim(8, 110)
    ax.axis("off")
    boxes = [  # (y, title, detail, fill)
        (102, "1  Mutate", "Cosmic Ray: operator, line, diff", "#eef4fc"),
        (87, "2  Run the existing suite", "killed or surviving", "#eef4fc"),
        (72, "3  Edge-case hypothesis (LLM)", "JSON: verdict, category, input, outputs", "#fff1e8"),
        (57, "4  Test generation (LLM)", "one pytest function for that input", "#fff1e8"),
        (42, "5  Validate in a sandbox", "static checks, original, reruns, mutant", "#e6f7f2"),
        (27, "6  Add test, cross-kill", "next round: at most 2 per subject", "#e6f7f2"),
    ]
    w, h, x0 = 62, 11, 3
    for y, title, detail, fill in boxes:
        ax.add_patch(FancyBboxPatch((x0, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=1.6",
                                    facecolor=fill, edgecolor="#9a9a9a", linewidth=0.6))
        ax.text(x0 + 2.2, y + 1.6, title, fontsize=7.0, fontweight="bold", color=INK, va="center")
        ax.text(x0 + 2.2, y - 2.4, detail, fontsize=6.3, color=INK2, va="center")

    def arrow(p, q, style="-|>", color="#555555", rad=0.0, ls="-"):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=7, color=color, linewidth=0.7,
                                     connectionstyle=f"arc3,rad={rad}", linestyle=ls))

    cx = x0 + w / 2
    for (y1, *_), (y2, *_) in zip(boxes, boxes[1:]):
        arrow((cx, y1 - h / 2), (cx, y2 + h / 2))
    # side boxes
    side = [(72, "Triage list", "two \u201cequivalent\u201d\nverdicts (C3)"),
            (42, "Repair prompt", "error message,\n\u2264 3 attempts")]
    sx, sw, sh = 72, 27, 14
    for y, title, detail in side:
        ax.add_patch(FancyBboxPatch((sx, y - sh / 2), sw, sh, boxstyle="round,pad=0,rounding_size=1.6",
                                    facecolor="#f4f4f4", edgecolor="#9a9a9a", linewidth=0.6, linestyle="--"))
        ax.text(sx + 1.8, y + 3.6, title, fontsize=6.6, fontweight="bold", color=INK, va="center")
        ax.text(sx + 1.8, y - 2.2, detail, fontsize=6.1, color=INK2, va="center", linespacing=1.1)
    arrow((x0 + w, 72), (sx, 72))
    arrow((sx + sw / 2, 42 + sh / 2), (x0 + w - 3, 57 - h / 2 + 0.2), rad=0.3)
    arrow((x0 + w, 42), (sx, 42))
    # loop back from step 6 to step 3, drawn as a bracket on the left
    lx = -1.0
    ax.plot([x0, lx, lx], [27, 27, 72], color=BLUE, linewidth=0.8, solid_capstyle="butt")
    arrow((lx, 72), (x0, 72), color=BLUE)
    ax.text(lx - 2.2, 49.5, "remaining survivors", rotation=90, fontsize=6.0, color=BLUE,
            va="center", ha="center")
    ax.text(x0, 14, "C1 skips step 3 and asks for the test from the diff.\n"
                    "C0 and Pynguin write one suite per subject; step 5 measures it.",
            fontsize=6.1, color=INK2, va="center", linespacing=1.15)
    fig.savefig(OUT / "fig1_pipeline.png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------- Fig. 2
def fig_outcomes():
    rows_csv = _csv("rq1_scores.csv")
    names = {"C0": "C0 (coverage)", "B1": "B1 (Pynguin)", "C1": "C0+C1 (diff)", "C2": "C0+C2 (hypothesis)",
             "C3": "C0+C3 (+triage)"}
    rows = []
    for st in ("B1", "C0", "C1", "C2", "C3"):
        rs = [r for r in rows_csv if r["strategy"] == st]
        n = sum(int(r["targets"]) for r in rs)
        killed = sum(int(r["killed"]) for r in rs)
        triaged = sum(int(r["triaged"]) for r in rs)
        if st in ("C1", "C2", "C3"):
            c0 = sum(int(r["targets"]) - int(r["c0_left"]) for r in rs)
            vals = [c0, killed - c0, triaged, n - killed - triaged]
        else:
            vals = [killed, 0, 0, n - killed]
        rows.append((names[st], [100 * v / n for v in vals]))
    fig, ax = plt.subplots(figsize=(COL_W, 46 * MM))
    stacked(ax, rows, ["killed by suite / C0", "killed in rounds", "triaged", "alive"],
            [BLUE, ORANGE, YELLOW, GREY])
    ax.set_xlabel("Share of the 410 target instances (%)")
    fig.savefig(OUT / "fig2_outcomes.png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------- Fig. 3
def fig_verdicts():
    rows = []
    label = {"killable": "\u201ckillable\u201d", "likely_equivalent": "\u201clikely equivalent\u201d"}
    for r in _csv("rq2_verdicts.csv"):
        n, direct, final = int(r["targets"]), int(r["killed_by_its_test"]), int(r["killed_finally"])
        rows.append((f"{label.get(r['verdict'], r['verdict'])}\n(n = {n})",
                     [100 * direct / n, 100 * (final - direct) / n, 100 * (n - final) / n]))
    rows.sort(key=lambda r: "equivalent" in r[0])
    fig, ax = plt.subplots(figsize=(COL_W, 30 * MM))
    stacked(ax, rows, ["killed by its test", "killed later", "not killed"], [BLUE, ORANGE, GREY])
    ax.set_xlabel("Share of targets (%), by verdict of the first C2 hypothesis")
    fig.savefig(OUT / "fig3_verdicts.png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------- Fig. 4
def fig_validation():
    rows = []
    for r in _csv("rq3_validity.csv"):
        if r["strategy"] not in ("C1", "C2", "C3"):
            continue
        get = lambda k: float(r.get(k) or 0)
        killed, survives, nocode = get("killed_%"), get("mutant_survives_%"), get("no_code_%")
        rejected = 100 - killed - survives - nocode
        rows.append((f"{r['strategy']} (n = {r['attempts']})", [killed, survives, nocode, rejected]))
    fig, ax = plt.subplots(figsize=(COL_W, 34 * MM))
    stacked(ax, rows, ["kills mutant", "valid, mutant survives", "no code (cut off)", "rejected"],
            [BLUE, ORANGE, AQUA, YELLOW])
    ax.set_xlabel("Share of test-generation attempts (%)")
    fig.savefig(OUT / "fig4_validation.png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig_pipeline()
    fig_outcomes()
    fig_verdicts()
    fig_validation()
    print("figures written to", OUT)


if __name__ == "__main__":
    main()
