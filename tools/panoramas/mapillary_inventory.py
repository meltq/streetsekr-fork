"""Collect Mapillary 360° candidates using a locally configured read token."""

import argparse
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

ENDPOINT = "https://graph.mapillary.com/images"
FIELDS = "id,computed_geometry,geometry,creator,is_pano,sequence,width,height,thumb_original_url,thumb_2048_url"


def candidate(image, city, country):
    point = image.get("computed_geometry") or image.get("geometry") or {}
    creator = (image.get("creator") or {}).get("username")
    image_url = image.get("thumb_original_url") or image.get("thumb_2048_url")
    if not (image.get("is_pano") and point.get("type") == "Point" and creator and image_url):
        return None
    image_id = image["id"]
    return {
        "id": f"mapillary-{image_id}",
        "sequence": image.get("sequence"),
        "city": city,
        "country": country,
        "pool": "india" if country == "IN" else "world",
        "sourceUrl": f"https://www.mapillary.com/app/?pKey={image_id}&focus=photo",
        "downloadUrl": image_url,
        "location": point["coordinates"][:2],
        "attribution": f"{creator} via Mapillary",
        "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
        "review": "pending",
    }


def fetch(request):
    for attempt in range(4):
        try:
            with urlopen(request, timeout=35) as response:
                return json.load(response)
        except HTTPError as error:
            if attempt == 3 or error.code not in {429, 500, 502, 503, 504}:
                raise
            wait = error.headers.get("Retry-After", "")
            time.sleep(int(wait) if wait.isdigit() else 3 * 2**attempt)
        except (TimeoutError, URLError):
            if attempt == 3:
                raise
            time.sleep(3 * 2**attempt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("city")
    parser.add_argument("country", help="ISO alpha-2 code")
    parser.add_argument("bbox", help="Small west,south,east,north bounding box")
    parser.add_argument("output", type=Path)
    parser.add_argument("--pages", type=int, default=3)
    args = parser.parse_args()
    token = os.environ.get("MAPILLARY_ACCESS_TOKEN")
    if not token:
        parser.error("Set MAPILLARY_ACCESS_TOKEN locally")
    known = set()
    if args.output.exists():
        known = {json.loads(line)["id"] for line in args.output.read_text().splitlines()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    parameters = {"bbox": args.bbox, "fields": FIELDS, "is_pano": "true", "limit": 250}
    with args.output.open("a", buffering=1) as output:
        for _ in range(args.pages):
            request = Request(f"{ENDPOINT}?{urlencode(parameters)}", headers={
                "Authorization": f"OAuth {token}",
                "User-Agent": "StreetSeekrCatalog/0.1",
            })
            result = fetch(request)
            images = result["data"]
            added = 0
            for image in images:
                row = candidate(image, args.city, args.country)
                if row and urlsplit(row["downloadUrl"]).scheme == "https" and row["id"] not in known:
                    output.write(json.dumps(row, ensure_ascii=False) + "\n")
                    known.add(row["id"])
                    added += 1
            print(f"{args.city}: {len(images)} returned, {added} new review candidates", flush=True)
            paging = result.get("paging", {})
            cursor = paging.get("cursors", {}).get("after")
            if not paging.get("next") or not cursor:
                break
            parameters["after"] = cursor


if __name__ == "__main__":
    main()
