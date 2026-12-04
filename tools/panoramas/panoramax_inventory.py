"""Collect licensed, full-sphere Panoramax candidates by city."""

import argparse
import json
from collections import deque
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

API = "https://api.panoramax.xyz/api/search"
LIMIT = 100
LICENSES = {
    "cc-by-sa-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "cc-by-4.0": "https://creativecommons.org/licenses/by/4.0/",
}


def candidate(feature, city, country):
    props = feature.get("properties", {})
    exif = props.get("exif", {})
    projection = exif.get("Xmp.GPano.ProjectionType") or props.get("geovisio:projection_type")
    asset = feature.get("assets", {}).get("hd", {})
    url = asset.get("href", "")
    point = feature.get("geometry", {})
    license_url = LICENSES.get(props.get("license", "").lower())
    creator = props.get("geovisio:producer")
    source = next((link["href"] for link in feature["links"] if link["rel"] == "self"), None)
    if (projection != "equirectangular" or asset.get("type") != "image/jpeg"
            or urlsplit(url).scheme != "https" or not license_url or not creator
            or not source or point.get("type") != "Point"):
        return None
    return {
        "id": f"panoramax-{feature['id']}",
        "sequence": feature.get("collection"),
        "city": city,
        "country": country,
        "pool": "india" if country == "IN" else "world",
        "sourceUrl": source,
        "downloadUrl": url,
        "location": point["coordinates"][:2],
        "attribution": f"{creator} via Panoramax",
        "licenseUrl": license_url,
        "review": "pending",
    }


def split_box(box):
    west, south, east, north = box
    if east - west >= north - south:
        middle = (west + east) / 2
        return (west, south, middle, north), (middle, south, east, north)
    middle = (south + north) / 2
    return (west, south, east, middle), (west, middle, east, north)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city")
    parser.add_argument("country", help="ISO alpha-2 code")
    parser.add_argument("bbox", help="west,south,east,north")
    parser.add_argument("output", type=Path)
    parser.add_argument("--requests", type=int, default=20)
    args = parser.parse_args()
    known = set()
    if args.output.exists():
        known = {json.loads(line)["id"] for line in args.output.read_text().splitlines()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    boxes = deque([tuple(map(float, args.bbox.split(",")))])
    with args.output.open("a", buffering=1) as output:
        for _ in range(args.requests):
            if not boxes:
                break
            box = boxes.popleft()
            params = urlencode({
                "bbox": ",".join(map(str, box)),
                "limit": LIMIT,
                "filter": "field_of_view = 360",
            })
            request = Request(f"{API}?{params}", headers={"User-Agent": "StreetSeekrCatalog/0.1"})
            with urlopen(request, timeout=30) as response:
                features = json.load(response)["features"]
            if len(features) >= LIMIT and max(box[2] - box[0], box[3] - box[1]) > 0.001:
                boxes.extend(split_box(box))
            added = 0
            for feature in features:
                row = candidate(feature, args.city, args.country)
                if row and row["id"] not in known:
                    output.write(json.dumps(row, ensure_ascii=False) + "\n")
                    known.add(row["id"])
                    added += 1
            print(f"{args.city} {box}: {len(features)} returned, {added} new, {len(boxes)} boxes pending",
                  flush=True)


if __name__ == "__main__":
    main()
