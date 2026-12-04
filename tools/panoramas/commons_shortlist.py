"""Resolve Commons candidates to geotagged 2:1 JPEGs with reusable licenses."""

import argparse
import html
import json
import re
import sys
from pathlib import Path

from commons_inventory import file_pages


def sphere_dimensions(image):
    width, height = image.get("width", 0), image.get("height", 0)
    return width >= 2048 and height > 0 and abs(width / height - 2) <= 0.02


def metadata(page):
    coords = page.get("coordinates", [])
    images = page.get("imageinfo", [])
    if not coords or not images:
        return None
    image = images[0]
    point = coords[0]
    width, height = image.get("width", 0), image.get("height", 0)
    if not sphere_dimensions(image):
        return None
    fields = image.get("extmetadata", {})
    license_name = fields.get("License", {}).get("value", "").lower()
    license_url = fields.get("LicenseUrl", {}).get("value", "")
    artist_html = fields.get("Artist", {}).get("value", "")
    artist = html.unescape(re.sub(r"<[^>]*>", "", artist_html)).strip()
    if license_name not in {"cc-by-sa-4.0", "cc-by-4.0"} or not license_url or not artist:
        return None
    return {
        "id": f"commons-{page['pageid']}",
        "title": page["title"],
        "sourceUrl": image["descriptionurl"],
        "downloadUrl": image["url"],
        "location": [point["lon"], point["lat"]],
        "attribution": artist,
        "licenseUrl": license_url,
        "width": width,
        "height": height,
        "sourceBytes": image["size"],
        "review": "pending",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--user-agent", required=True)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text())
    resolved = set()
    if args.output.exists():
        resolved = {json.loads(line)["id"] for line in args.output.read_text().splitlines() if line}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    ids = [pageid for pageid in inventory if f"commons-{pageid}" not in resolved]

    with args.output.open("a", buffering=1) as output:
        for offset in range(0, len(ids), 50):
            batch = ids[offset:offset + 50]
            possible_spheres = []
            for page in file_pages({"pageids": "|".join(batch), "prop": "coordinates|imageinfo",
                                 "iiprop": "size"}, args.user_agent):
                images = page.get("imageinfo", [])
                if page.get("coordinates") and images and sphere_dimensions(images[0]):
                    possible_spheres.append(str(page["pageid"]))
            for start in range(0, len(possible_spheres), 10):
                group = possible_spheres[start:start + 10]
                for page in file_pages({
                    "pageids": "|".join(group), "prop": "coordinates|imageinfo",
                    "iiprop": "url|size|extmetadata", "iiextmetadatafilter": "Artist|License|LicenseUrl",
                }, args.user_agent):
                    record = metadata(page)
                    if record and record["id"] not in resolved:
                        output.write(json.dumps(record, ensure_ascii=False) + "\n")
                        resolved.add(record["id"])
            print(f"Checked {min(offset + 50, len(ids))}/{len(ids)}; {len(resolved)} passed metadata checks",
                  file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
