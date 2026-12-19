"""Build map data for the Thane momentum map.

    python -m pipeline.build                       # public sample -> site/map_data.json
    python -m pipeline.build --extra data/private  # add your own projects.csv / rates.csv

Writes the map data, a run report (stage timings, counts, warnings) and a JSON-lines log.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

from . import config as C
from . import inputs
from .geo import hex_grid
from .scoring import score_cells
from .trace import Run

ROOT = Path(__file__).resolve().parent.parent


def build(data_dir, extra_dir, out_path, logs_dir, verbose=True, as_of=None):
    data_dir, extra_dir = Path(data_dir), Path(extra_dir) if extra_dir else None
    logs_dir.mkdir(parents=True, exist_ok=True)
    run = Run(logs_dir / "run.log", verbose=verbose)
    opt = extra_dir or data_dir

    with run.stage("boundary") as i:
        ring = inputs.load_boundary(data_dir / "boundary.json", i)
    with run.stage("places") as i:
        places = inputs.load_places(data_dir / "places.csv", i)
    with run.stage("infra") as i:
        infra = inputs.load_infrastructure(data_dir / "infrastructure.csv", i, run)
    with run.stage("projects") as i:
        projects = inputs.load_projects(opt / "projects.csv", ring, i, run)
    with run.stage("rates") as i:
        villages = inputs.load_rates(opt / "rates.csv", data_dir / "village_anchors.csv", i, run)
    with run.stage("grid") as i:
        cells = hex_grid(ring, C.HEX_SIZE_M)
        i.update(cells=len(cells))
    with run.stage("score") as i:
        weights = score_cells(cells, infra, projects, villages, places)
        i.update(weights=weights, cells_with_rate=sum(1 for c in cells if c["rr"]),
                 momentum_quartiles=[round(q, 1) for q in statistics.quantiles([c["momentum"] for c in cells], n=4)])
        if set(weights) != set(C.WEIGHTS):
            run.warn("score", f"no project data: score uses {sorted(weights)} only")

    with run.stage("write") as i:
        placed = [p for p in projects if p["geo"] == "ok"]
        data = {
            "meta": {"run_id": run.run_id, "as_of": as_of or C.AS_OF, "weights": weights,
                     "configured_weights": C.WEIGHTS, "stage_weights": C.STAGE_WEIGHTS,
                     "hex_size_m": C.HEX_SIZE_M, "neighbourhood_m": C.NEIGHBOURHOOD_M,
                     "infra_decay_m": C.INFRA_DECAY_M, "infra_cutoff_m": C.INFRA_CUTOFF_M,
                     "new_reg_min_serial": C.NEW_REG_MIN_SERIAL, "new_format_recent_from_fy": C.NEW_FORMAT_RECENT_FROM_FY, "recent_filing_since": C.RECENT_FILING_SINCE,
                     "layers": {"projects": bool(projects), "rates": bool(villages)}},
            "boundary": ring,
            "cells": cells,
            "infra": infra,
            "projects": [{k: p[k] for k in ("reg", "name", "promoter", "pin", "lat", "lon", "last_modified")}
                         | {"new": p["recent"]} for p in placed],
            "projects_unplaced": [{k: p[k] for k in ("reg", "name", "promoter", "pin", "last_modified")}
                                  | {"why": p["geo"]} for p in projects if p["geo"] != "ok"],
            "villages": villages,
            "project_stats": {k: v for k, v in run.report["stages"]["projects"].items() if k != "seconds"},
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        i.update(file=out_path.name, bytes=out_path.stat().st_size)

    (logs_dir / "run_report.json").write_text(json.dumps(run.report, ensure_ascii=False, indent=2), encoding="utf-8")
    run.log("main", "%s zones, %s projects placed, %s warnings", len(cells), len(placed), len(run.report["warnings"]))
    return data, run.report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=ROOT / "data" / "sample", type=Path, help="folder with the required inputs")
    ap.add_argument("--extra", default=None, type=Path, help="folder with optional projects.csv / rates.csv")
    ap.add_argument("--out", default=ROOT / "site" / "map_data.json", type=Path)
    ap.add_argument("--logs", default=ROOT / "logs", type=Path)
    ap.add_argument("--as-of", default=None, help="date the inputs describe, YYYY-MM-DD (default: config.AS_OF)")
    a = ap.parse_args(argv)
    try:
        build(a.data, a.extra, a.out, a.logs, as_of=a.as_of)
    except inputs.InputError as e:
        print(f"Input error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
