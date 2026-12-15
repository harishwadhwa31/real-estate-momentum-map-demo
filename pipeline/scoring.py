"""Deterministic zone scoring. No randomness, no model calls."""
import math

from . import config as C
from .geo import dist_m


def pct_rank(values):
    """Mid-rank percentile, 0 to 100. Ties share a rank."""
    s = sorted(values)
    n = len(s)
    if n < 2:
        return [50.0] * n
    return [100 * (sum(1 for v in s if v < x) + 0.5 * (s.count(x) - 1)) / (n - 1) for x in values]


def active_weights(has_projects):
    """Drop components with no input and rescale the rest to sum to 1."""
    comps = {k: v for k, v in C.WEIGHTS.items() if has_projects or k == "infrastructure"}
    total = sum(comps.values())
    return {k: round(v / total, 4) for k, v in comps.items()}


def infra_score(lat, lon, infra):
    total, contrib = 0.0, []
    for p in infra:
        d = dist_m(lat, lon, p["lat"], p["lon"])
        if d > C.INFRA_CUTOFF_M:
            continue
        v = C.STAGE_WEIGHTS[p["stage"]] * math.exp(-d / C.INFRA_DECAY_M)
        total += v
        if v > 0.05:
            contrib.append((v, p["name"], int(d)))
    top = [f"{n} ({d} m)" for _, n, d in sorted(contrib, reverse=True)[:3]]
    return total, top


def score_cells(cells, infra, projects, villages, places):
    placed = [p for p in projects if p["geo"] in ("ok", "outside_city")]
    weights = active_weights(bool(placed))
    for c in cells:
        infra_v, top = infra_score(c["lat"], c["lon"], infra)
        near = [p for p in placed if dist_m(c["lat"], c["lon"], p["lat"], p["lon"]) <= C.NEIGHBOURHOOD_M]
        c["raw"] = {"infrastructure": round(infra_v, 4)}
        if "new_supply" in weights:
            c["raw"]["new_supply"] = sum(1 for p in near if p["recent"])
            c["raw"]["recent_filings"] = sum(1 for p in near if p["last_modified"] >= C.RECENT_FILING_SINCE)
        c["top_infra"] = top
        name, plat, plon = min(places, key=lambda p: dist_m(c["lat"], c["lon"], p[1], p[2]))
        c["place"], c["place_m"] = name, int(dist_m(c["lat"], c["lon"], plat, plon))
        c["rr"] = nearest_rate(c, villages)
    for comp in weights:
        for c, rk in zip(cells, pct_rank([c["raw"][comp] for c in cells])):
            c.setdefault("pct", {})[comp] = round(rk, 1)
    for c in cells:
        c["momentum"] = round(sum(weights[k] * c["pct"][k] for k in weights), 1)
    return weights


def nearest_rate(cell, villages):
    best = None
    for v, x in villages.items():
        d = dist_m(cell["lat"], cell["lon"], x["lat"], x["lon"])
        if best is None or d < best[0]:
            best = (d, v)
    if not best or best[0] > C.RATE_MAX_ANCHOR_KM * 1000:
        return None
    x = villages[best[1]]
    return {"village": best[1], "anchor": x["anchor"], "km": round(best[0] / 1000, 2),
            "median_sqft": round(x["median_sqm"] / C.SQM_PER_SQFT), "min_sqft": round(x["min_sqm"] / C.SQM_PER_SQFT),
            "max_sqft": round(x["max_sqm"] / C.SQM_PER_SQFT), "subzones": x["subzones"]}
