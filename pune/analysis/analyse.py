"""Year-on-year view of MahaRERA project registrations in 15 West Pune pin codes.

Input:  data/private/pune/<pin>.json (not in this repo), one per pin code, from MahaRERA's public project search
        (list pages only), read 16 Dec 2026. Each file: {pin, headline, unique, rows[]}.
Method: same as the Thane analysis (dating.js):
  - New-format numbers (P + letter + 3-digit district + 3-digit series + 2-digit FY + 5-digit
    serial) carry the financial year. Within each series and year, a running minimum of
    last-modified dates from the newest serial back gives an upper-bound registration date.
  - Old-format Pune numbers (P521 + 8-digit serial) are dated the same way across the series.
  - Other series are too few to date and are left out of year counts.
  - FY2017-18 is RERA's launch backlog and is left out of trends.
  - Redevelopment: project name mentions a housing society; name-based, so a lower bound.
  - Locations: never guessed. Missing, outside the Pune box, or a point shared by 4+
    unrelated developers (a portal default) are counted as unmapped.
"""
import csv, json, math, re, statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "private" / "pune"   # project records: private, gitignored
OUT = ROOT / "pune" / "output"            # aggregates and charts only
OUT.mkdir(exist_ok=True)
READ = "2026-12-16"
WIN = {2025: ("2025-04-01", "2025-12-16"), 2026: ("2026-04-01", "2026-12-16")}
AREA = {
    "411057": "Hinjewadi, Wakad, Marunji", "411045": "Baner, Balewadi", "411033": "Tathawade, Punawale",
    "411021": "Bavdhan, Sus", "412101": "Ravet, Kiwale", "412115": "Pirangut, Bhugaon",
    "411038": "Kothrud", "411007": "Aundh", "411008": "Baner Road", "411027": "Sangvi, Aundh Camp",
    "411061": "Pimple Gurav", "411017": "Pimpri, Kalewadi", "411019": "Chinchwad East",
    "411035": "Akurdi", "411044": "Nigdi Pradhikaran",
}
CORE = ["411057", "411045", "411033"]
WEST = CORE + ["411021", "412101", "412115"]
ESTAB = [p for p in AREA if p not in WEST]
NEW = re.compile(r"^P[A-Z](\d{3})(\d{3})(\d{2})(\d{5})$")
OLD = re.compile(r"^P521(\d{8})$")
REDEV = re.compile(r"\b(c\.?h\.?s\.?l?|co[- .]?op|co[- ]?operative|society|soc\.?)\b", re.I)
fy_of = lambda d: int(d[:4]) if int(d[5:7]) >= 4 else int(d[:4]) - 1

rows, checks = [], []
for f in sorted(RAW.glob("*.json")):
    j = json.load(open(f))
    checks.append((j["pin"], j["headline"], j["unique"], len(j.get("failed", []))))
    rows += j["rows"]
# a project can appear under one pin only; keep the first
seen = {}
for r in rows:
    seen.setdefault(r["reg"], r)
rows = list(seen.values())


def upper_bound(lst, key):
    lst.sort(key=key)
    run = "9999-12-31"
    for r in reversed(lst):
        if r["last_modified"] and r["last_modified"] < run:
            run = r["last_modified"]
        r["est"] = run

old = [r for r in rows if OLD.match(r["reg"])]
upper_bound(old, lambda r: int(OLD.match(r["reg"])[1]))
for r in old:
    r["fy"], r["dating"] = fy_of(r["est"]), "serial"
groups = defaultdict(list)
for r in rows:
    m = NEW.match(r["reg"])
    if m:
        r["fy"], r["dating"] = 2000 + int(m[3]), "encoded"
        groups[(m[1], m[2], m[3])].append(r)
for g in groups.values():
    upper_bound(g, lambda r: int(NEW.match(r["reg"])[4]))
undated = [r for r in rows if "fy" not in r]


def win(r):
    if r.get("fy") == 2026:
        return 2026
    if r.get("fy") == 2025 and WIN[2025][0] <= r["est"] <= WIN[2025][1]:
        return 2025
    return None

for r in rows:
    r["win"] = win(r)
    r["redev"] = bool(REDEV.search(r["project"]))
    try:
        lat, lng = float(r["lat"]), float(r["lng"])
        r["geo"] = "ok" if (18.35 <= lat <= 18.80 and 73.55 <= lng <= 74.00) else "outside_box"
        r["latf"], r["lngf"] = lat, lng
    except ValueError:
        r["geo"] = "missing"
pt = defaultdict(set)
for r in rows:
    if r["geo"] == "ok":
        pt[(r["latf"], r["lngf"])].add(r["promoter"].strip().lower())
for r in rows:
    if r["geo"] == "ok" and len(pt[(r["latf"], r["lngf"])]) >= 4:
        r["geo"] = "placeholder"

FYS = list(range(2018, 2027))
fy_lbl = lambda y: f"{y}-{str(y+1)[2:]}"
grp = lambda p: "core" if p in CORE else ("west" if p in WEST else "estab")
dated = [r for r in rows if r.get("fy") in FYS]

# 1. per pin per FY
with open(OUT / "pin_fy.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["pin", "area"] + [fy_lbl(y) for y in FYS] + ["win_2025", "win_2026", "total_listed"])
    for p in AREA:
        c = Counter(r["fy"] for r in dated if r["pin"] == p)
        wc = Counter(r["win"] for r in rows if r["pin"] == p)
        w.writerow([p, AREA[p]] + [c[y] for y in FYS] + [wc[2025], wc[2026], sum(1 for r in rows if r["pin"] == p)])

# 2. city totals, shares, redevelopment, developers by FY
summ = []
for y in FYS:
    ys = [r for r in dated if r["fy"] == y]
    n = len(ys)
    summ.append({
        "fy": fy_lbl(y), "n": n,
        "core": sum(grp(r["pin"]) == "core" for r in ys), "west_other": sum(grp(r["pin"]) == "west" for r in ys),
        "estab": sum(grp(r["pin"]) == "estab" for r in ys),
        "redev": sum(r["redev"] for r in ys),
        "redev_estab": sum(r["redev"] for r in ys if grp(r["pin"]) == "estab"),
        "redev_west": sum(r["redev"] for r in ys if grp(r["pin"]) != "estab"),
        "developers": len({r["promoter"].strip().lower() for r in ys}),
    })
with open(OUT / "by_fy.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)

wc = Counter((r["win"], grp(r["pin"])) for r in rows if r["win"])
geo = Counter(r["geo"] for r in rows)
res = {
    "read": READ, "projects": len(rows), "undated_other_series": len(undated),
    "backlog_2017": sum(1 for r in rows if r.get("fy") == 2017), "pre_2017": sum(1 for r in rows if r.get("fy", 9999) < 2017),
    "checks": checks, "geo": dict(geo),
    "window": {y: {g: wc[(y, g)] for g in ("core", "west", "estab")} | {"all": sum(wc[(y, g)] for g in ("core", "west", "estab"))} for y in (2025, 2026)},
    "window_dating": dict(Counter(r["dating"] for r in rows if r["win"] == 2025)),
    "by_fy": summ,
}
json.dump(res, open(OUT / "summary.json", "w"), indent=1, default=str)
with open(RAW / "projects_dated.csv", "w", newline="") as fh:
    keys = ["reg", "project", "promoter", "pin", "taluka", "lat", "lng", "last_modified", "fy", "dating", "est", "win", "redev", "geo"]
    w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
if __name__ == "__main__":
    print(json.dumps({k: v for k, v in res.items() if k != "by_fy"}, indent=1, default=str))
    for s in summ:
        print(s)
