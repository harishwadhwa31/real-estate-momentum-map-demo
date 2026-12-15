"""Load and validate inputs. See data/SCHEMA.md for every file's columns.

Required: boundary.json, places.csv, infrastructure.csv
Optional: projects.csv, rates.csv, village_anchors.csv
Bad rows are counted and reported, never silently dropped.
"""
import csv
import json
import re
import statistics
from pathlib import Path

from . import config as C
from .geo import point_in_ring


class InputError(ValueError):
    pass


OLD_REG = re.compile(r"^P5\d{10}$")             # P517 + 8-digit serial, used until 2025
NEW_REG = re.compile(r"^P[A-Z]\d{3}\d{3}(\d{2})\d{5}$")  # since 2024-25; digits 9-10 are the financial year


def is_recent(reg):
    """Recent registration: an old-format serial at or above the cut-off, or any new-format number."""
    m = NEW_REG.match(reg)
    if m:
        return 2000 + int(m.group(1)) >= C.NEW_FORMAT_RECENT_FROM_FY
    return reg.startswith(C.SERIAL_PREFIX) and int(reg[-6:]) >= C.NEW_REG_MIN_SERIAL


def _read_csv(path, required_cols):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if rows:
        missing = set(required_cols) - set(rows[0])
        if missing:
            raise InputError(f"{Path(path).name}: missing columns {sorted(missing)}")
    return rows


def _float(v):
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def load_boundary(path, info):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    ring = d.get("ring_lon_lat")
    if not ring or len(ring) < 4:
        raise InputError("boundary.json: ring_lon_lat must have at least 4 [lon, lat] points")
    info.update(points=len(ring))
    return ring


def load_places(path, info):
    rows = _read_csv(path, ["name", "name_en", "lat", "lon"])
    out = [(r["name_en"] or r["name"], float(r["lat"]), float(r["lon"])) for r in rows]
    if not out:
        raise InputError("places.csv is empty")
    info.update(places=len(out))
    return out


def load_infrastructure(path, info, run):
    rows = _read_csv(path, ["name", "kind", "line", "stage", "lat", "lon", "approx"])
    out = []
    for r in rows:
        if r["stage"] not in C.STAGE_WEIGHTS:
            run.warn("infra", f"unknown stage '{r['stage']}' for {r['name']}; row skipped")
            continue
        out.append({"name": r["name"], "kind": r["kind"], "line": r["line"], "stage": r["stage"],
                    "lat": float(r["lat"]), "lon": float(r["lon"]),
                    "approx": r["approx"].strip().lower() in ("yes", "true", "1")})
    info.update(points=len(out), approximate=sum(p["approx"] for p in out))
    return out


def load_projects(path, ring, info, run):
    """Project registrations. Locations are checked, never guessed."""
    if not Path(path).exists():
        info.update(present=False)
        return []
    rows = _read_csv(path, ["reg", "name", "promoter", "pin", "lat", "lon", "last_modified"])
    stats = {"present": True, "rows": len(rows), "ok": 0, "missing_coords": 0, "outside_box": 0,
             "outside_city": 0, "placeholder": 0, "bad_reg": 0, "new_format": 0}
    clean = []
    for r in rows:
        reg = r["reg"].strip()
        if not (OLD_REG.match(reg) or NEW_REG.match(reg)):
            stats["bad_reg"] += 1
            continue
        if NEW_REG.match(reg):
            stats["new_format"] += 1
        p = {"reg": reg, "name": r["name"].strip(), "promoter": r["promoter"].strip(), "pin": r["pin"].strip(),
             "last_modified": r["last_modified"].strip(), "recent": is_recent(reg)}
        lat, lon = _float(r["lat"]), _float(r["lon"])
        if lat is None or lon is None:
            p["geo"] = "missing"
        elif not (C.LAT_RANGE[0] <= lat <= C.LAT_RANGE[1] and C.LON_RANGE[0] <= lon <= C.LON_RANGE[1]):
            p["geo"] = "outside_box"
        else:
            p["lat"], p["lon"] = lat, lon
            p["geo"] = "ok" if point_in_ring(lat, lon, ring) else "outside_city"
        clean.append(p)

    # A point shared by several unrelated promoters is a portal default, not a location.
    promoters_at = {}
    for p in clean:
        if p["geo"] in ("ok", "outside_city"):
            promoters_at.setdefault((p["lat"], p["lon"]), set()).add(p["promoter"].lower())
    defaults = {k for k, v in promoters_at.items() if len(v) >= C.PLACEHOLDER_MIN_PROMOTERS}
    for p in clean:
        if p["geo"] in ("ok", "outside_city") and (p["lat"], p["lon"]) in defaults:
            p["geo"] = "placeholder"
    for p in clean:
        key = {"missing": "missing_coords"}.get(p["geo"], p["geo"])
        stats[key] += 1
    stats["placeholder_points"] = len(defaults)
    info.update(stats)
    unusable = stats["missing_coords"] + stats["outside_box"] + stats["placeholder"]
    stats["no_usable_location"] = unusable
    info["no_usable_location"] = unusable
    if stats["rows"] and unusable / stats["rows"] > 0.25:
        run.warn("projects", f"{unusable} of {stats['rows']} projects have no usable location and are left out; "
                             f"{stats['outside_city']} just outside the city count toward nearby zones but are not drawn")
    return clean


def load_rates(rates_path, anchors_path, info, run):
    """Ready reckoner rates per village -> median per sq m, plus the village's map anchor."""
    if not Path(rates_path).exists():
        info.update(present=False)
        return {}
    rows = _read_csv(rates_path, ["village", "subzone", "residential_per_sqm"])
    anchors = {}
    if Path(anchors_path).exists():
        for a in _read_csv(anchors_path, ["village", "anchor", "lat", "lon"]):
            anchors[a["village"]] = (a["anchor"], float(a["lat"]), float(a["lon"]))
    seen, by_village, dupes = set(), {}, 0
    for r in rows:
        key = tuple(r.values())
        if key in seen:  # zone codes repeat across sub-areas, so only exact duplicates are dropped
            dupes += 1
            continue
        seen.add(key)
        v = _float(r["residential_per_sqm"])
        if v:
            by_village.setdefault(r["village"].split("(")[0].strip(), []).append(v)
    villages, unmapped = {}, []
    for v, vals in sorted(by_village.items()):
        if v not in anchors:
            unmapped.append(v)
            continue
        a = anchors[v]
        villages[v] = {"subzones": len(vals), "median_sqm": statistics.median(vals), "min_sqm": min(vals),
                       "max_sqm": max(vals), "anchor": a[0], "lat": a[1], "lon": a[2]}
    if unmapped:
        run.warn("rates", f"{len(unmapped)} villages have rates but no map anchor: {', '.join(unmapped)}")
    info.update(present=True, rows=len(rows), duplicates_dropped=dupes, villages=len(villages),
                unmapped=unmapped)
    return villages
