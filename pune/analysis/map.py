"""Shift map: change in each zone's share of new registrations within 1.5 km, same months 2025 vs 2026."""
import csv, math, statistics
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import RegularPolygon
from analyse import AREA, CORE, OUT, RAW

rows = [r for r in csv.DictReader(open(RAW / "projects_dated.csv")) if r["geo"] == "ok"]
K = math.cos(math.radians(18.55)); M = 111320.0
xy = lambda lat, lng: (float(lng) * K * M, float(lat) * M)
# a point more than 4 km from its own pin code's median location is treated as a wrong location
med = {}
for p in {r["pin"] for r in rows}:
    ps = [xy(r["lat"], r["lng"]) for r in rows if r["pin"] == p]
    med[p] = (statistics.median(a for a, _ in ps), statistics.median(b for _, b in ps))
far = [r for r in rows if math.dist(xy(r["lat"], r["lng"]), med[r["pin"]]) > 4000]
rows = [r for r in rows if r not in far]
print("dropped far from own pin:", len(far))
pts = {y: [xy(r["lat"], r["lng"]) for r in rows if r["win"] == str(y)] for y in (2025, 2026)}
m25, m26 = len(pts[2025]), len(pts[2026])
allp = [xy(r["lat"], r["lng"]) for r in rows]
xs, ys = sorted(a for a, _ in allp), sorted(b for _, b in allp)
q = lambda v, f: v[int(f * (len(v) - 1))]
x0, x1, y0, y1 = q(xs, .01), q(xs, .99), q(ys, .01), q(ys, .99)
H, R = 500.0, 1500.0
cells = []
dy = H * 1.5 / math.sqrt(3) * math.sqrt(3) / 2 * 2 / math.sqrt(3)
row = 0
yy = y0 - R
while yy < y1 + R:
    xx = x0 - R + (H / 2 if row % 2 else 0)
    while xx < x1 + R:
        c25 = sum(1 for (a, b) in pts[2025] if (a - xx) ** 2 + (b - yy) ** 2 <= R * R)
        c26 = sum(1 for (a, b) in pts[2026] if (a - xx) ** 2 + (b - yy) ** 2 <= R * R)
        if c25 or c26:
            cells.append((xx, yy, 100 * (c26 / m26 - c25 / m25)))
        xx += H
    yy += H * math.sqrt(3) / 2
    row += 1
mx = max(abs(c[2]) for c in cells)
cmap = matplotlib.colormaps["RdBu_r"]; norm = matplotlib.colors.Normalize(-mx, mx)
fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor="white")
ax = fig.add_axes([0.02, 0.03, 0.58, 0.94]); ax.set_aspect("equal"); ax.axis("off")
for x, y, s in cells:
    ax.add_patch(RegularPolygon((x, y), 6, radius=H / math.sqrt(3), orientation=0, fc=cmap(norm(s)), ec="white", lw=0.3, alpha=0.95))
for y, style in ((2025, dict(mfc="none", mec="#111", mew=1.0)), (2026, dict(mfc="#111", mec="#111"))):
    for (a, b) in pts[y]:
        ax.plot(a, b, "o", ms=3.8, alpha=0.8, **style)
by_pin = defaultdict(list)
for r in rows:
    by_pin[r["pin"]].append(xy(r["lat"], r["lng"]))
NUDGE = {"411057": (-1500, 0), "411045": (0, 600), "411033": (-900, 200), "412101": (-1200, 600), "411021": (-600, -700),
         "412115": (0, -900), "411038": (900, -700), "411017": (1600, 300), "411007": (1600, -300)}
NAME = {"411057": "Hinjewadi, Wakad", "411045": "Baner, Balewadi", "411033": "Tathawade, Punawale", "412101": "Ravet, Kiwale",
        "411021": "Bavdhan, Sus", "412115": "Pirangut", "411038": "Kothrud", "411017": "Pimpri", "411007": "Aundh"}
for p, ps in by_pin.items():
    if p not in NAME: continue
    cx, cy = statistics.median(a for a, _ in ps) + NUDGE[p][0], statistics.median(b for _, b in ps) + NUDGE[p][1]
    ax.text(cx, cy, NAME[p], fontsize=12.5, fontweight="bold" if p in CORE else "normal", ha="center", va="center",
            color="#111", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#888", lw=0.5, alpha=0.9))
ax.set_xlim(x0 - 2500, x1 + 2500); ax.set_ylim(y0 - 1500, y1 + 1500)
t = fig.add_axes([0.62, 0.03, 0.36, 0.94]); t.axis("off"); t.set_xlim(0, 1); t.set_ylim(0, 1)
t.text(0, 0.97, "Where West Pune's new projects\nmoved, 2025 to 2026", fontsize=26, fontweight="bold", va="top")
t.text(0, 0.80, "Change in each area's share of new MahaRERA\nregistrations within 1.5 km, comparing\n1 April to 16 December 2025 with the same\nmonths of 2026.", fontsize=14.5, va="top", color="#333", linespacing=1.4)
cb = fig.add_axes([0.62, 0.56, 0.3, 0.025])
fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cb, orientation="horizontal")
cb.set_xticks([-mx, 0, mx]); cb.set_xticklabels(["smaller share", "no change", "larger share"], fontsize=13)
t.plot([0.01], [0.47], "o", ms=8, mfc="#111", mec="#111"); t.text(0.05, 0.47, "project registered in 2026 window", fontsize=13.5, va="center", color="#333")
t.plot([0.01], [0.42], "o", ms=8, mfc="none", mec="#111", mew=1.3); t.text(0.05, 0.42, "project registered in 2025 window", fontsize=13.5, va="center", color="#333")
t.text(0, 0.34, f"Mapped (usable location): {m25} in 2025 and {m26} in 2026,\nso each year is compared as shares, not raw counts.\nBold labels: the three pin codes asked about.", fontsize=13, va="top", color="#333", linespacing=1.45)
t.text(0, 0.06, "Source: MahaRERA public project search, read 16 Dec 2026.\n15 West Pune pin codes. Project counts, not homes.\nNot investment advice.", fontsize=11.5, va="bottom", color="#555", linespacing=1.45)
fig.savefig(OUT / "pune-shift-map.png", facecolor="white")
top = sorted(cells, key=lambda c: c[2])
print("mapped", m25, m26, "cells", len(cells), "max", round(mx, 1))
