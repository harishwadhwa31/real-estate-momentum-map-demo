"""Small, dependency-free geometry helpers. Accurate enough at city scale."""
import math

LAT0 = 19.22
M_PER_DEG_LAT = 110_574
M_PER_DEG_LON = 111_320 * math.cos(math.radians(LAT0))


def to_xy(lat, lon):
    return lon * M_PER_DEG_LON, lat * M_PER_DEG_LAT


def to_ll(x, y):
    return y / M_PER_DEG_LAT, x / M_PER_DEG_LON


def dist_m(lat1, lon1, lat2, lon2):
    x1, y1 = to_xy(lat1, lon1)
    x2, y2 = to_xy(lat2, lon2)
    return math.hypot(x1 - x2, y1 - y2)


def point_in_ring(lat, lon, ring):
    """Ray casting. `ring` is a list of [lon, lat] pairs."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi + 1e-15) + xi:
            inside = not inside
        j = i
    return inside


def hex_grid(ring, size_m):
    """Pointy-top hexagons over the ring's bounding box, keeping those whose centre is inside."""
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    x0, y0 = to_xy(min(lats), min(lons))
    x1, y1 = to_xy(max(lats), max(lons))
    w = math.sqrt(3) * size_m
    h = 1.5 * size_m
    cells, row, y = [], 0, y0
    while y <= y1 + h:
        x = x0 + (w / 2 if row % 2 else 0)
        while x <= x1 + w:
            lat, lon = to_ll(x, y)
            if point_in_ring(lat, lon, ring):
                corners = []
                for k in range(6):
                    ang = math.radians(60 * k - 30)
                    clat, clon = to_ll(x + size_m * math.cos(ang), y + size_m * math.sin(ang))
                    corners.append([round(clon, 5), round(clat, 5)])
                cells.append({"id": f"h{row}_{int((x - x0) // w)}", "lat": round(lat, 5),
                              "lon": round(lon, 5), "poly": corners})
            x += w
        y += h
        row += 1
    return cells
