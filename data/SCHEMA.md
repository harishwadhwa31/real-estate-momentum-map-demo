# Input files

All files are UTF-8 CSV with a header row, except `boundary.json`. Coordinates are WGS84 decimal degrees.

## Required (in `data/sample/`)

**boundary.json**: `{"source": "...", "ring_lon_lat": [[lon, lat], ...]}`, one closed outer ring.

**places.csv**: `name, name_en, place, lat, lon`. Used to label zones with the nearest place name; `name_en` is used when present.

**infrastructure.csv**: `name, kind, line, stage, lat, lon, approx`
- `kind`: `metro`, `road` or `rail`
- `stage`: one of `testing`, `near_completion`, `under_construction`, `approved`, `proposed`, `operational_existing`
- `approx`: `yes` if the point is placed at a nearby locality rather than the exact site

**village_anchors.csv**: `village, anchor, lat, lon`. One map point per rate village. Only used when `rates.csv` is present.

## Optional (pass the folder with `--extra`)

**projects.csv**: `reg, name, promoter, pin, lat, lon, last_modified`
- `reg`: either the old format, `P` plus 11 digits (`P51700080732`), or the format used since 2024-25, `P`, a letter and 13 digits (`PR1330002601142`, characters 9 and 10 being the financial year). New-format numbers always count as new supply; old-format ones count when their serial, under the prefix in `config.SERIAL_PREFIX`, reaches `config.NEW_REG_MIN_SERIAL`. Anything else is counted as a bad number and reported.
- `lat`, `lon`: may be blank. Bad or shared default points are reported, not guessed.
- `last_modified`: `YYYY-MM-DD`

**rates.csv**: `village, subzone, residential_per_sqm` (extra columns are kept for duplicate checks and otherwise ignored). Rates in rupees per square metre. Villages without an anchor are listed in the run report.

Keep private inputs out of git. `data/private/` is already in `.gitignore`.
