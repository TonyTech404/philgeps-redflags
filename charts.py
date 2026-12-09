"""Draw the article's charts from results.json and out/*.csv (run analysis.py first)."""

import csv
import json
import pathlib
import random

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = pathlib.Path(__file__).parent
R = json.loads((HERE / "results.json").read_text())
FIG = HERE / "charts"
FIG.mkdir(exist_ok=True)

BLUE, GRAY, LIGHT, INK, INK2 = "#257de0", "#b4b4b4", "#dcdcdc", "#191919", "#666666"
plt.rcParams.update({
    "font.size": 11, "axes.edgecolor": LIGHT, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.grid": True, "grid.color": "#eeeeee", "grid.linewidth": 0.8,
    "axes.axisbelow": True, "figure.dpi": 100, "savefig.dpi": 200,
})
SOURCE = "Source: PhilGEPS v2 (BetterGov.ph, CC0). Public bidding, 2016–2025, one row per award."


def finish(fig, ax, name, title, sub):
    fig.text(0.02, 0.97, title, fontsize=14, fontweight="bold", color=INK, va="top")
    fig.text(0.02, 0.905, sub, fontsize=10.5, color=INK2, va="top")
    fig.text(0.02, 0.02, SOURCE, fontsize=8.5, color=INK2)
    fig.subplots_adjust(top=0.80, bottom=0.16, left=0.08, right=0.97)
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"{name}.{ext}", facecolor="white")
    plt.close(fig)


# 1. Where winning bids land, 90-100% of budget ------------------------------
rows = list(csv.DictReader(open(HERE / "out/hist_90_100.csv")))
x = [float(r["pct_of_budget"]) for r in rows]
y = [int(r["awards"]) / 1000 for r in rows]
fig, ax = plt.subplots(figsize=(9, 5))
ax.bar(x, y, width=0.085, align="edge", color=[BLUE if v >= 99.5 else GRAY for v in x], linewidth=0)
ax.set_xlim(90, 100.1)
ax.set_xlabel("Winning bid as % of the approved budget")
ax.set_ylabel("Awards (thousands)")
ax.annotate(f"99.5–100% of budget:\n{R['near_budget_awards']:,} awards",
            xy=(99.6, max(y) * 0.8), xytext=(95.2, max(y) * 0.78), color=INK, fontsize=10.5,
            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
finish(fig, ax, "fig1-bid-to-budget",
       "A third of contracts are won within 0.5% of the budget",
       "Public-bidding awards by winning bid as a share of the approved budget (0.1-point bins)")

# 2. By year ----------------------------------------------------------------
yrs = sorted(R["near_budget_by_year"])
share = [100 * R["near_budget_by_year"][k]["share"] for k in yrs]
fig, ax = plt.subplots(figsize=(9, 5))
bars = ax.bar(yrs, share, width=0.7, color=[LIGHT if k == "2021" else BLUE for k in yrs], linewidth=0)
for b, v, k in zip(bars, share, yrs):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.8, f"{v:.0f}%", ha="center", fontsize=9.5,
            color=INK2 if k == "2021" else INK)
ax.text(yrs.index("2021"), share[yrs.index("2021")] / 2, "data\ngap", ha="center", va="center",
        fontsize=8.5, color=INK2)
ax.set_ylim(0, 50)
ax.set_ylabel("% of awards within 0.5% of budget")
finish(fig, ax, "fig2-by-year",
       "The share jumped in 2022 and has stayed up",
       "Public-bidding awards won at 99.5–100% of budget, by award year. 2021 is incomplete in the source.")

# 3. Every construction contractor, named firms highlighted -----------------
cs = list(csv.DictReader(open(HERE / "out/contractors.csv")))
random.seed(7)
fig, ax = plt.subplots(figsize=(9, 4.6))
others = [100 * float(c["near_budget_share"]) for c in cs if c["named"] == "0"]
named = [(c["name"], 100 * float(c["near_budget_share"])) for c in cs if c["named"] == "1"]
ax.scatter(others, [random.uniform(-0.35, 0.35) for _ in others], s=9, color=GRAY, alpha=0.45, linewidth=0)
ny = [random.uniform(-0.25, 0.25) for _ in named]
ax.scatter([v for _, v in named], ny, s=70, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
med = 100 * R["construction_contractors_median_near_share"]
ax.axvline(med, color=INK2, lw=1, ls=(0, (3, 3)))
ax.text(med + 1, 0.47, f"median contractor: {med:.0f}%", fontsize=9.5, color=INK2)
for nm, v in named:
    if nm.startswith("SUNWEST") or nm.startswith("EGB"):
        y0 = ny[[n for n, _ in named].index(nm)]
        ax.annotate("Sunwest" if nm.startswith("SUNWEST") else "EGB Construction", xy=(v, y0),
                    xytext=(v + 4, y0 - 0.28), fontsize=9.5, color=INK,
                    arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
ax.set_ylim(-0.55, 0.6)
ax.set_yticks([])
ax.grid(axis="y", visible=False)
ax.set_xlim(-1, 101)
ax.set_xlabel("% of the contractor's awards won within 0.5% of budget")
ax.legend(handles=[plt.Line2D([], [], marker="o", ls="", color=BLUE, ms=8, label="15 firms named Aug 11, 2025"),
                   plt.Line2D([], [], marker="o", ls="", color=GRAY, ms=5, label=f"Other contractors ({len(others):,})")],
          loc="upper right", bbox_to_anchor=(1, 1.02), frameon=False, fontsize=9.5)
finish(fig, ax, "fig3-contractors",
       "The red flag points away from the flood-control firms",
       f"Each dot is a contractor with 30+ public-bidding construction awards, 2016–2025")

# 4. How the named firms bid vs everyone else ------------------------------
B = R["construction_ratio_buckets_named_vs_others"]
keys = [k for k in B if not k.startswith("7")]
labels = ["under 70%", "70–90%", "90–98%", "98–99.5%", "99.5–99.99%", "exactly 100%"]
fig, ax = plt.subplots(figsize=(9, 5))
w = 0.38
xs = range(len(keys))
b1 = ax.bar([i - w / 2 - 0.01 for i in xs], [100 * B[k]["named"] for k in keys], w, color=BLUE, label="15 named firms")
b2 = ax.bar([i + w / 2 + 0.01 for i in xs], [100 * B[k]["others"] for k in keys], w, color=GRAY, label="All other construction awards")
for bs in (b1, b2):
    for b in bs:
        if b.get_height() >= 10:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, f"{b.get_height():.0f}%", ha="center", fontsize=9.5, color=INK)
ax.set_xticks(list(xs), labels)
ax.set_xlabel("Winning bid as % of the approved budget")
ax.set_ylabel("% of awards")
ax.legend(frameon=False, loc="upper left", fontsize=9.5)
finish(fig, ax, "fig4-named-vs-others",
       "The named firms bid a steady 2–10% under budget",
       "Public-bidding construction awards by winning bid as a share of budget")
print("charts written to", FIG)
