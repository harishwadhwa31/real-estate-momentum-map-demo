# Thane Momentum Map

[![tests](https://github.com/harishwadhwa31/real-estate-momentum-map-demo/actions/workflows/test.yml/badge.svg)](https://github.com/harishwadhwa31/real-estate-momentum-map-demo/actions/workflows/test.yml)

A map of Thane city that scores every 300 m zone on how much development is happening nearby, so a home buyer can see in a minute where the city is changing and why.

![The map, shaded by momentum, with the zone card open](docs/screenshot.png)

## West Pune follow-up (December 2026)

The same collection and checks, run on 4,269 MahaRERA projects across 15 West Pune pin codes after a reader asked for it. The result is the opposite of Thane: registrations are moving outward from Hinjewadi, not back into the established city.

Read it here: [West Pune: growth has moved to the edges of Hinjewadi](https://harishwadhwa31.github.io/real-estate-momentum-map-demo/pune/). Analysis code is in [`pune/analysis`](pune/analysis); only aggregate counts are published, not project records.

## Why

The facts a buyer needs are public: project registrations, metro and road timelines, government rates. They sit on separate portals, one record at a time, and they are not built for software to read. This project joins them into one picture. Tap a zone and it shows how its score was worked out.

## What it shows

- **Momentum score, 0 to 100.** A zone's percentile rank across the city, blended from up to three components:
  - **Infrastructure** (weight 0.5): metro, road and rail projects within 3 km, weighted by stage (trial runs count most, long-operating rail least) and decaying with distance.
  - **New supply** (0.3): project registrations within 1 km that are recent.
  - **Recent filings** (0.2): registered projects within 1 km whose record changed recently.
- **Ready reckoner rate**, when rate data is supplied: the village's median government rate, shown beside the score, not inside it.

A component with no input data is dropped for that build and the other weights are rescaled. The run report and the page both say so.

## What is in this repository

The **public sample builds the infrastructure component only.** It contains:

- OpenStreetMap geography: the city boundary, place names and village anchor points.
- A hand-curated list of 23 metro, road and rail points with their stage as of November 2026, from public reports. Six locations are approximate. Treat stages as illustrative.

Project registrations and rates are **not** included. The pipeline accepts them as optional CSV files in the format described in [`data/SCHEMA.md`](data/SCHEMA.md).

## Run it

Python 3.9 or later. No third-party packages are needed to build; `pytest` runs the tests. On Windows, use `py` in place of `python`.

```
python -m pipeline.build              # builds site/map_data.json from data/sample
python -m pipeline.build --extra data/private --as-of 2026-12-15   # adds your own projects.csv / rates.csv
python -m pytest -q                   # tests
cd site && python -m http.server 8000 # then open http://localhost:8000
```

Each build writes `logs/run_report.json` (stage timings, counts, warnings) and `logs/run.log` (one JSON line per event, tagged with run id and stage). Every setting lives in [`pipeline/config.py`](pipeline/config.py).

## How it was built

This is an AI-assisted build aimed at a real problem: public property filings that a buyer cannot read at a glance. An AI coding agent (Claude) did most of the engineering under my direction: reading the source portals, writing the pipeline and tests. I set the rules, the checks and what to trust. One of those checks exposed the 213 projects the first collection had silently missed (see Registration number formats below). The pipeline itself makes no model calls. The score is plain arithmetic, so the same inputs always give the same number, and every number can be traced back.

## How locations are handled

Registration records carry unreliable coordinates. The pipeline checks every point and never guesses:

- missing coordinates, or a point far outside Thane: left out
- a point just outside city limits: not drawn, but still counted for zones within 1 km of it
- a point shared by four or more unrelated promoters: treated as a portal default, left out

In the full private run (1,419 projects from 11 Thane pin codes, read 15 Dec 2026), 548 had no usable location, 840 are drawn, and 31 just outside the city count toward nearby zones. The ones left out are listed on the page with the reason, so nothing disappears silently.

## Registration number formats

MahaRERA changed its registration numbers in 2024-25, from `P51700080732` to forms like `PR1330002601142`, where characters 9 and 10 are the financial year. A collector that matched only the old format dropped every newer project without an error: 213 projects in these 11 pin codes, 15% of the 1,419 listed, and the most recent ones. The pipeline accepts both formats and counts every new-format project as a recent registration, with a test for each. Collection now also checks, pin code by pin code, that the number of projects read matches the count the portal itself reports.

## Limitations

- The score is relative to Thane. It is not a price forecast or investment advice.
- Infrastructure stages change; they need a manual check each quarter.
- Rates are published per village, so a zone's rate is a village median, not a plot valuation.
- The score is one snapshot. A separate year-on-year look at the same registrations (not in this repo) found activity moving into the older city, much of it housing-society redevelopment, while this score, with infrastructure at half the weight, leans toward the metro corridor. Treat the weights as a starting point, not a finding.
- Contributions are welcome, especially year-on-year history: open an issue or a pull request.

## Data and attribution

- Map data © OpenStreetMap contributors, available under the [Open Database Licence](https://www.openstreetmap.org/copyright). See [`data/NOTICE.md`](data/NOTICE.md).
- If you add project registrations from MahaRERA, its [Copyright Policy](https://maharera.maharashtra.gov.in/copyright-policy) requires the source to be prominently acknowledged and the material reproduced accurately. The page credits it automatically when that layer is present.
- Ready reckoner rates are published by IGR Maharashtra.

## Licences

- Code: [MIT](LICENSE).
- Sample data in `data/sample/` and the generated `site/map_data.json`: ODbL 1.0, kept separate from the code licence on purpose.

## Layout

```
pipeline/   config, inputs and validation, geometry, scoring, build, logging
data/       sample inputs (ODbL), schema for optional inputs
site/       the map page and its generated data
tests/      unit and end-to-end tests with invented fixtures
pune/       West Pune follow-up: page, analysis code, aggregate outputs
docs/       screenshot
```
