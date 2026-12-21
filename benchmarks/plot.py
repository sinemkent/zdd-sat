"""benchmarks/results.csv -> results/time_by_family.png, results/compression.png

    python benchmarks/plot.py
"""

import csv
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "results")

SOLVERS = [  # sabit renk sırası: varlığa bağlı, sıraya değil
    ("cadical", "CaDiCaL (CDCL)", "#257de0", "o"),
    ("zres-natural", "ZRes · natural sıra", "#f47230", "s"),
    ("zres-mincount", "ZRes · mincount sıra", "#00b894", "D"),
    ("zres-minnodes", "ZRes · minnodes sıra", "#f2a600", "^"),
]
TITLES = {
    "php": "Güvercin yuvası", "tseitin_grid": "Tseitin ızgara (n×n)",
    "urquhart": "Urquhart benzeri", "mutilated": "Kesik satranç tahtası",
    "parity": "Parite zincirleri", "random3sat": "Rastgele 3-SAT",
}
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"


def load(path):
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        r["n"] = int(r["n"])
        r["time"] = float(r["time"])
    return rows


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def time_plot(rows, timeout):
    fams = [f for f in TITLES if any(r["family"] == f for r in rows)]
    fig, axes = plt.subplots(2, 3, figsize=(12, 7), dpi=150)
    for ax, fam in zip(axes.flat, fams):
        style(ax)
        ns_all = sorted({r["n"] for r in rows if r["family"] == fam})
        span = (ns_all[-1] - ns_all[0]) or 1
        for i, (key, label, color, mk) in enumerate(SOLVERS):
            pts = sorted((r for r in rows if r["family"] == fam and r["solver"] == key),
                         key=lambda r: r["n"])
            ok = [(r["n"], max(r["time"], 1e-4)) for r in pts if r["result"] in ("SAT", "UNSAT")]
            fail = [r["n"] for r in pts if r["result"] not in ("SAT", "UNSAT")]
            if ok:
                ax.plot(*zip(*ok), color=color, lw=2, marker=mk, ms=5, label=label,
                        markeredgecolor="white", markeredgewidth=1)
            if fail:  # çözülemeyenler: zaman sınırında içi boş işaret
                fail = [x + (i - 1.5) * 0.025 * span for x in fail]
                ax.scatter(fail, [timeout] * len(fail), marker=mk, s=40,
                           facecolors="white", edgecolors=color, linewidths=1.5, zorder=3)
        ax.axhline(timeout, color=MUTED, lw=0.8, ls=(0, (3, 3)))
        ax.set_yscale("log")
        ax.set_ylim(1e-4, timeout * 4)
        ax.set_title(TITLES[fam], fontsize=10, color=TEXT, loc="left")
        ax.set_xlabel("n", fontsize=8, color=MUTED)
        ns = sorted({r["n"] for r in rows if r["family"] == fam})
        ax.set_xticks(ns)
    for ax in axes.flat[len(fams):]:
        ax.axis("off")
    axes.flat[0].set_ylabel("süre (sn, log)", fontsize=8, color=MUTED)
    axes.flat[3].set_ylabel("süre (sn, log)", fontsize=8, color=MUTED)
    h, l = axes.flat[0].get_legend_handles_labels()
    h.append(plt.Line2D([], [], marker="o", ls="", markerfacecolor="white",
                        markeredgecolor=MUTED, markersize=6))
    l.append(f"çözülemedi (≥{timeout:g} sn ya da bellek sınırı)")
    fig.legend(h, l, loc="upper center", ncol=5, frameon=False, fontsize=9,
               labelcolor=TEXT, bbox_to_anchor=(0.5, 0.995))
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(OUT, "time_by_family.png"), facecolor="white")
    plt.close(fig)


def _fmt(x):
    if x < 1e6:
        return f"{x:,.0f}".replace(",", ".")
    e = len(str(int(x))) - 1
    return f"≈ {x / 10**e:.1f}".replace(".", ",") + f" × $10^{{{e}}}$"


def compression_plot(rows):
    best = defaultdict(float)
    for r in rows:
        if r["solver"].startswith("zres") and r["peak_nodes"] and r["peak_clauses"]:
            ratio = float(r["peak_clauses"]) / float(r["peak_nodes"])
            best[r["family"]] = max(best[r["family"]], ratio)
    fams = sorted(best, key=best.get)
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ys = range(len(fams))
    ax.barh(ys, [best[f] for f in fams], color="#257de0", height=0.55)
    ax.set_xscale("log")
    ax.set_yticks(list(ys), [TITLES[f] for f in fams], fontsize=9, color=TEXT)
    for y, f in zip(ys, fams):
        ax.text(best[f] * 1.3, y, _fmt(best[f]), va="center", fontsize=8, color=TEXT)
    ax.set_xlim(right=max(best.values()) * 1e8)
    ax.set_xlabel("kloz sayısı / ZDD düğüm sayısı (en yüksek, log)", fontsize=8, color=MUTED)
    ax.set_title("ZDD bir düğümde kaç kloz taşıyor?", fontsize=10, color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "compression.png"), facecolor="white")
    plt.close(fig)


def subsumption_plot(rows):
    """natural strateji, her ailede çözülen en büyük örnek: üretilen
    rezolventlerin yüzde kaçı subsumption'dan sağ çıkıp formüle eklendi?"""
    pick = {}
    for r in rows:
        if r["solver"] == "zres-natural" and r["result"] in ("SAT", "UNSAT") \
                and r["resolvents"] and int(r["resolvents"]) > 0:
            if r["family"] not in pick or r["n"] > pick[r["family"]]["n"]:
                pick[r["family"]] = r
    share = {f: 100 * int(r["kept_resolvents"]) / int(r["resolvents"]) for f, r in pick.items()}
    fams = sorted(share, key=share.get)
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=150)
    style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ys = range(len(fams))
    ax.barh(ys, [share[f] for f in fams], color="#257de0", height=0.55)
    ax.set_yticks(list(ys), [f"{TITLES[f]} (n={pick[f]['n']})" for f in fams],
                  fontsize=9, color=TEXT)
    for y, f in zip(ys, fams):
        ax.text(share[f] + 1.5, y, f"%{share[f]:.1f}".replace(".", ","), va="center",
                fontsize=8, color=TEXT)
    ax.set_xlim(0, 112)
    ax.set_xlabel("formüle eklenen rezolvent / üretilen rezolvent (%)", fontsize=8, color=MUTED)
    ax.set_title("Binate elemelerde rezolventlerin ne kadarı kalıyor? (natural sıra)",
                 fontsize=10, color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "subsumption.png"), facecolor="white")
    plt.close(fig)


def main(timeout=30):
    os.makedirs(OUT, exist_ok=True)
    rows = load(os.path.join(HERE, "results.csv"))
    time_plot(rows, timeout)
    compression_plot(rows)
    subsumption_plot(rows)
    print("results/ altına 3 grafik yazıldı")


if __name__ == "__main__":
    main()
