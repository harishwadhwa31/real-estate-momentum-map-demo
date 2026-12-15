import json
from pathlib import Path

import pytest

from pipeline import config as C
from pipeline.build import build
from pipeline.geo import dist_m, hex_grid, point_in_ring
from pipeline.inputs import load_boundary, load_projects
from pipeline.scoring import active_weights, pct_rank
from pipeline.trace import Run

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "data" / "sample"
FIX = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture(scope="module")
def ring():
    return load_boundary(SAMPLE / "boundary.json", {})


def test_distance_one_km_north():
    assert dist_m(19.20, 72.97, 19.20 + 1000 / 110_574, 72.97) == pytest.approx(1000, abs=1)


def test_point_in_ring_square():
    sq = [[0, 0], [1, 0], [1, 1], [0, 1]]
    assert point_in_ring(0.5, 0.5, sq) and not point_in_ring(1.5, 0.5, sq)


def test_grid_is_stable(ring):
    # Regression: the published map has 602 zones of 300 m.
    assert len(hex_grid(ring, 300)) == 602


def test_pct_rank_handles_ties():
    assert pct_rank([0, 0, 10]) == [25.0, 25.0, 100.0]
    assert pct_rank([5]) == [50.0]


def test_weights_rescale_without_projects():
    assert active_weights(False) == {"infrastructure": 1.0}
    assert sum(active_weights(True).values()) == pytest.approx(1)


def test_project_locations_are_checked_not_guessed(ring):
    info = {}
    rows = load_projects(FIX / "projects.csv", ring, info, Run(verbose=False))
    geo = {p["reg"]: p["geo"] for p in rows}
    assert info["bad_reg"] == 1
    # missing, far away and four shared default points: 6 with no usable location
    assert info["no_usable_location"] == 6
    assert geo["P51700060004"] == "missing"
    assert geo["P51700060005"] == "outside_box"
    assert all(geo[f"P5170006000{i}"] == "placeholder" for i in (6, 7, 8, 9))
    assert geo["P51700060001"] == "ok"
    # serials from another district series never count as new supply
    assert next(p for p in rows if p["reg"] == "P52100000003")["recent"] is False
    # new-format numbers are accepted, not dropped, and always count as recent
    assert info["new_format"] == 2
    assert all(next(p for p in rows if p["reg"] == r)["recent"] for r in ("PR1330002601142", "PM1331012500618"))


def test_sample_build_is_osm_only(tmp_path):
    data, report = build(SAMPLE, None, tmp_path / "m.json", tmp_path / "logs", verbose=False)
    assert len(data["cells"]) == 602
    assert data["projects"] == [] and data["projects_unplaced"] == [] and data["villages"] == {}
    assert data["meta"]["weights"] == {"infrastructure": 1.0}
    assert any("no project data" in w for w in report["warnings"])
    assert (tmp_path / "logs" / "run_report.json").exists()


def test_build_with_extra_inputs(tmp_path):
    data, report = build(SAMPLE, FIX, tmp_path / "m.json", tmp_path / "logs", verbose=False)
    assert set(data["meta"]["weights"]) == set(C.WEIGHTS)
    assert [p["reg"] for p in data["projects"]] == ["P51700060001", "P51700010002", "P52100000003", "PR1330002601142", "PM1331012500618"]
    assert data["villages"]["Majivade"]["median_sqm"] == 120000
    assert report["stages"]["rates"]["duplicates_dropped"] == 1
    assert report["stages"]["rates"]["unmapped"] == ["Nowhere"]


def test_build_is_deterministic(tmp_path):
    a, _ = build(SAMPLE, FIX, tmp_path / "a.json", tmp_path / "la", verbose=False)
    b, _ = build(SAMPLE, FIX, tmp_path / "b.json", tmp_path / "lb", verbose=False)
    a["meta"].pop("run_id"), b["meta"].pop("run_id")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_public_sample_holds_no_registration_data():
    assert not (SAMPLE / "projects.csv").exists() and not (SAMPLE / "rates.csv").exists()
    published = json.loads((ROOT / "site" / "map_data.json").read_text(encoding="utf-8"))
    assert published["projects"] == [] and published["villages"] == {}


def test_infra_score_weights_stage_and_distance():
    from pipeline.scoring import infra_score
    near = {"name": "A", "stage": "testing", "lat": 19.2, "lon": 72.97}
    far = {"name": "B", "stage": "testing", "lat": 19.2 + 2000 / 110_574, "lon": 72.97}
    beyond = {"name": "C", "stage": "testing", "lat": 19.2 + 3500 / 110_574, "lon": 72.97}
    v, top = infra_score(19.2, 72.97, [near, far, beyond])
    assert v == pytest.approx(1.0 + 2.718281828 ** (-2000 / C.INFRA_DECAY_M), rel=1e-3)
    assert top[0].startswith("A (0 m)") and not any(t.startswith("C") for t in top)
    old, _ = infra_score(19.2, 72.97, [dict(near, stage="operational_existing")])
    assert old == pytest.approx(C.STAGE_WEIGHTS["operational_existing"])


def test_rate_lookup_respects_max_distance():
    from pipeline.scoring import nearest_rate
    villages = {"V": {"lat": 19.2, "lon": 72.97, "anchor": "X", "median_sqm": 107639, "min_sqm": 107639,
                      "max_sqm": 107639, "subzones": 1}}
    assert nearest_rate({"lat": 19.2, "lon": 72.97}, villages)["median_sqft"] == 10000
    assert nearest_rate({"lat": 19.3, "lon": 72.97}, villages) is None
