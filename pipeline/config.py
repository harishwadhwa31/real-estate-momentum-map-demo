"""Every tunable setting for the momentum map, in one place.

Change a value here, rerun `python -m pipeline.build`, and the map data and run report update.
"""

AS_OF = "2026-11-29"  # date the inputs describe; written into the output

# Hexagon grid
HEX_SIZE_M = 300  # centre-to-corner distance

# Score components and their weights (sum to 1). A component with no input data
# is dropped for the run and the remaining weights are rescaled; the run report says so.
WEIGHTS = {
    "infrastructure": 0.5,
    "new_supply": 0.3,
    "recent_filings": 0.2,
}

# Infrastructure: momentum is about change ahead, so long-operational assets count for little.
STAGE_WEIGHTS = {
    "testing": 1.0,
    "near_completion": 0.9,
    "under_construction": 0.7,
    "approved": 0.4,
    "proposed": 0.2,
    "operational_existing": 0.15,
}
INFRA_DECAY_M = 900    # influence falls to about 37% at this distance
INFRA_CUTOFF_M = 3000  # ignored beyond this

# Project registrations (optional input)
NEIGHBOURHOOD_M = 1000          # radius for counting projects around a zone
SERIAL_PREFIX = "P517"          # serials are only comparable within one district series
NEW_REG_MIN_SERIAL = 50000      # old-format serial at or above this counts as a recent registration
# MahaRERA switched to numbers like PR1330002601142 in 2024-25; digits 9-10 are the financial year.
# These are all recent; a collector that matches only the old format silently drops them.
NEW_FORMAT_RECENT_FROM_FY = 2024
RECENT_FILING_SINCE = "2025-12-01"
PLACEHOLDER_MIN_PROMOTERS = 4   # a point shared by this many unrelated promoters is a default, not a location

# Ready reckoner rates (optional input)
RATE_MAX_ANCHOR_KM = 2.5
SQM_PER_SQFT = 10.7639

# Coordinate sanity box (Thane city and surroundings)
LAT_RANGE = (19.10, 19.33)
LON_RANGE = (72.88, 73.13)
