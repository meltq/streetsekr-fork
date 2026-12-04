"""Resolve spaced Mapillary image IDs into licensed panorama review candidates."""

import argparse
import json
import math
import os
import random
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request

from mapillary_inventory import ENDPOINT, FIELDS, candidate, fetch
from prepare_review import distance_meters


def read_rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]


class SpacingIndex:
    def __init__(self, meters, points):
        self.meters = meters
        self.cell_size = meters / 111_195
        self.cells = defaultdict(list)
        for point in points:
            self.add(point)

    def cell(self, point):
        return tuple(math.floor(value / self.cell_size) for value in point)

    def add(self, point):
        self.cells[self.cell(point)].append(point)

    def has_nearby(self, point):
        x, y = self.cell(point)
        longitude_reach = math.ceil(1.01 / math.cos(math.radians(point[1])))
        return any(
            distance_meters(point, other) < self.meters
            for i in range(x - longitude_reach, x + longitude_reach + 1)
            for j in range(y - 2, y + 3)
            for other in self.cells.get((i, j), ())
        )


def select_sites(tiles, cities, known, anchors, spacing, limit):
    by_city = defaultdict(list)
    for path in sorted(tiles.glob("14-*.geojson")):
        for feature in json.loads(path.read_text())["features"]:
            if feature["geometry"]["type"] != "Point":
                continue
            lng, lat = feature["geometry"]["coordinates"]
            ident = feature["properties"]["id"]
            if f"mapillary-{ident}" in known:
                continue
            city = next((
                entry for entry in cities
                if entry["bbox"][0] <= lng <= entry["bbox"][2]
                and entry["bbox"][1] <= lat <= entry["bbox"][3]
            ), None)
            if city:
                by_city[city["name"]].append((ident, (lng, lat)))

    for rows in by_city.values():
        random.Random(2026).shuffle(rows)
    queues = {city: deque(rows) for city, rows in by_city.items()}
    chosen = {}
    index = SpacingIndex(spacing, anchors)
    while queues and len(chosen) < limit:
        for city in list(queues):
            rows = queues[city]
            while rows:
                ident, point = rows.popleft()
                if ident in chosen or index.has_nearby(point):
                    continue
                chosen[ident] = city
                index.add(point)
                break
            if not rows:
                del queues[city]
            if len(chosen) == limit:
                break
    return chosen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tiles", type=Path)
    parser.add_argument("cities", type=Path)
    parser.add_argument("country", help="ISO alpha-2 code, or world to use the cities file country fields")
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--spacing", type=int, default=100)
    parser.add_argument("--exclude", type=Path, action="append", default=[])
    args = parser.parse_args()
    if args.spacing <= 0 or args.limit <= 0:
        parser.error("Spacing and limit must be positive")
    token = os.environ.get("MAPILLARY_ACCESS_TOKEN")
    if not token:
        parser.error("Set MAPILLARY_ACCESS_TOKEN locally")
    cities = json.loads(args.cities.read_text())
    country_by_city = {
        entry["name"]: entry.get("country") if args.country == "world" else args.country
        for entry in cities
    }
    if any(not country or len(country) != 2 for country in country_by_city.values()):
        parser.error("Each city needs an ISO alpha-2 country")
    prior = read_rows(args.output)
    previous = prior + [row for path in args.exclude for row in read_rows(path)]
    known = {row["id"] for row in previous}
    anchors = [row["location"] for row in previous if row.get("review") != "rejected"]
    chosen = select_sites(args.tiles, cities, known, anchors, args.spacing, args.limit)
    ids = list(chosen)
    print(f"{len(ids)} spaced candidate sites from {len(set(chosen.values()))} cities", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("a", buffering=1) as output:
        for offset in range(0, len(ids), 25):
            batch = ids[offset:offset + 25]
            parameters = {"image_ids": ",".join(batch), "fields": FIELDS}
            request = Request(f"{ENDPOINT}?{urlencode(parameters)}", headers={
                "Authorization": f"OAuth {token}",
                "User-Agent": "StreetSeekrCatalog/0.1",
            })
            result = fetch(request)
            count = 0
            for image in result.get("data", []):
                city = chosen.get(str(image["id"]))
                row = candidate(image, city, country_by_city[city]) if city else None
                if row:
                    output.write(json.dumps(row, ensure_ascii=False) + "\n")
                    count += 1
            print(f"{min(offset + 25, len(ids))}/{len(ids)} checked, {count} usable in this batch", flush=True)


if __name__ == "__main__":
    main()
