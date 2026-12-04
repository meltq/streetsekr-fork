"""Use coarse panoramic route coverage to identify promising image tiles."""

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

ZOOM = 14
SIDE = 2 ** ZOOM


def image_tile(lng, lat):
    return (math.floor((lng + 180) / 360 * SIDE),
            math.floor((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * SIDE))


def tile_center(x, y):
    lng = 360 * (x + 0.5) / SIDE - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 0.5) / SIDE))))
    return lng, lat


def waypoints(line):
    for (lng1, lat1), (lng2, lat2) in zip(line, line[1:]):
        count = max(1, math.ceil(max(abs(lng2 - lng1), abs(lat2 - lat1)) / 0.006))
        for offset in range(count):
            t = offset / count
            yield lng1 + (lng2 - lng1) * t, lat1 + (lat2 - lat1) * t
    if line:
        yield tuple(line[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cities", type=Path)
    parser.add_argument("route_tiles", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--per-city", type=int, default=20)
    args = parser.parse_args()
    cities = json.loads(args.cities.read_text())
    candidates = defaultdict(lambda: defaultdict(set))
    for path in sorted(args.route_tiles.glob("10-*.geojson")):
        for feature in json.loads(path.read_text())["features"]:
            geometry = feature["geometry"]
            lines = [geometry["coordinates"]] if geometry["type"] == "LineString" else geometry["coordinates"]
            for line in lines:
                for lng, lat in waypoints(line):
                    for city in cities:
                        west, south, east, north = city["bbox"]
                        if west <= lng <= east and south <= lat <= north:
                            tile = image_tile(lng, lat)
                            candidates[city["name"]][tile].add(feature["properties"]["id"])

    targets = []
    for city in cities:
        name = city["name"]
        route_counts = candidates[name]
        ranked = sorted(route_counts, key=lambda tile: (-len(route_counts[tile]), tile))[:args.per_city]
        for tile in ranked:
            lng, lat = tile_center(*tile)
            targets.append({"name": name, "bbox": [lng, lat, lng, lat], "tile": list(tile)})
        if ranked:
            print(f"{name}: {len(ranked)} of {len(route_counts)} route-bearing image tiles scheduled")
    args.output.write_text(json.dumps(targets, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
