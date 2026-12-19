"""Charts for the West Pune year-on-year view. Reads out/summary.json, out/pin_fy.csv, out/projects_dated.csv."""
import csv, json, math
from collections import Counter, defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from analyse import AREA, CORE, WEST, OUT, RAW

S = json.load(open(OUT / "summary.json"))
fy = S["by_fy"]
lbl = [f["fy"][2:] for f in fy]; lbl[-1] = lbl[-1] + "\nso far"
n = [f["n"] for f in fy]
pace = round(n[-1] * 365 / 259)
SRC = "Source: MahaRERA public project search, read 16 Dec 2026. 15 West Pune pin codes. Older registration dates estimated from number sequence."

# 1. registrations by year + share by area group
fig, (a, b) = plt.subplots(1, 2, figsize=(16, 7), dpi=100, facecolor="white")
a.bar(range(len(n)), n, color=["#9fb6cf"] * (len(n) - 1) + ["#2166ac"], width=0.7)
a.bar([len(n) - 1], [pace - n[-1]], bottom=[n[-1]], color="none", edgecolor="#2166ac", hatch="//", lw=1.2, width=0.7)
top = max(n + [pace])
for i, v in enumerate(n):
    a.text(i, v + top * 0.02, str(v), ha="center", fontsize=13) if i < len(n) - 1 else a.text(i, v - top * 0.08, str(v), ha="center", fontsize=13, color="white", fontweight="bold")
a.text(len(n) - 1, pace + top * 0.02, f"pace ~{pace}", ha="center", fontsize=11.5, color="#2166ac")
a.set_xticks(range(len(n))); a.set_xticklabels(lbl, fontsize=12); a.set_ylim(0, top * 1.15); a.set_yticks([])
a.set_title("New project registrations per financial year", fontsize=17, fontweight="bold", loc="left", pad=14)
sh = lambda k: [round(100 * f[k] / f["n"]) if f["n"] else 0 for f in fy]
series = [("core", "Hinjewadi, Baner, Tathawade", "#b2182b"), ("west_other", "Bavdhan, Ravet, Pirangut", "#ef8a62"), ("estab", "Established areas", "#2166ac")]
for k, name, c in series:
    v = sh(k)
    b.plot(range(len(v)), v, "-o", color=c, lw=3, ms=7, label=name)
    for i in (0, len(v) - 1):
        b.text(i + (0.42 if i == len(v) - 1 else -0.42), v[i], f"{v[i]}%", ha="center", va="center", fontsize=12.5, color=c, fontweight="bold")
b.set_xticks(range(len(lbl))); b.set_xticklabels(lbl, fontsize=12); b.set_ylim(0, 75); b.set_yticks([])
b.set_title("Share of registrations by area", fontsize=17, fontweight="bold", loc="left", pad=14)
b.legend(frameon=False, fontsize=13, loc="upper left", ncol=1)
for ax in (a, b):
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
fig.text(0.01, 0.015, "Financial years run April to March; 2026-27 to 16 Dec. Established areas: Kothrud, Aundh, Baner Road, Sangvi, Pimple Gurav, Pimpri, Chinchwad, Akurdi, Nigdi.\n" + SRC, fontsize=11, color="#555")
fig.subplots_adjust(left=0.02, right=0.99, top=0.88, bottom=0.2, wspace=0.12)
fig.savefig(OUT / "pune-registrations-by-year.png", facecolor="white"); plt.close(fig)

# 2. same months, 2025 vs 2026, by pin code
pins = list(csv.DictReader(open(OUT / "pin_fy.csv")))
pins.sort(key=lambda r: -(int(r["win_2025"]) + int(r["win_2026"])))
fig, ax = plt.subplots(figsize=(14, 9), dpi=100, facecolor="white")
y = range(len(pins))
v25 = [int(r["win_2025"]) for r in pins]; v26 = [int(r["win_2026"]) for r in pins]
ax.barh([i + 0.2 for i in y], v25, height=0.38, color="#b8c7d9", label="1 Apr to 16 Dec 2025")
ax.barh([i - 0.2 for i in y], v26, height=0.38, color="#2166ac", label="1 Apr to 16 Dec 2026")
mx = max(v25 + v26)
for i, (p, q) in enumerate(zip(v25, v26)):
    ax.text(q + mx * 0.01, i - 0.2, str(q), va="center", fontsize=11.5, fontweight="bold", color="#2166ac")
    ax.text(p + mx * 0.01, i + 0.2, str(p), va="center", fontsize=11.5, color="#556")
ax.set_yticks(list(y)); ax.set_yticklabels([f'{r["area"]} ({r["pin"]})' for r in pins], fontsize=12.5)
for t, r in zip(ax.get_yticklabels(), pins):
    if r["pin"] in CORE: t.set_fontweight("bold")
ax.invert_yaxis(); ax.set_xticks([]); ax.set_xlim(0, mx * 1.12)
for s in ("top", "right", "bottom"): ax.spines[s].set_visible(False)
ax.legend(frameon=False, fontsize=13, loc="lower right")
ax.set_title("New project registrations, same months each year", fontsize=18, fontweight="bold", loc="left", pad=14)
fig.text(0.01, 0.01, "Bold: the three pin codes asked about. " + SRC, fontsize=10.5, color="#555")
fig.subplots_adjust(left=0.27, right=0.98, top=0.92, bottom=0.07)
fig.savefig(OUT / "pune-same-months-by-pin.png", facecolor="white"); plt.close(fig)
print("pace", pace)
