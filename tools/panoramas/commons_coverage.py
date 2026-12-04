"""Measure Commons coverage before requesting costly license metadata."""

import argparse
import json
from pathlib import Path

from commons_inventory import file_pages
from commons_shortlist import sphere_dimensions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("survey", type=Path, help="Resumable output JSONL")
    parser.add_argument("--user-agent", required=True)
    parser.add_argument("--limit", type=int, default=250, help="Maximum new records to check")
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text())
    checked = set()
    if args.survey.exists():
        checked = {str(json.loads(line)["pageid"]) for line in args.survey.read_text().splitlines()}
    pending = [pageid for pageid in inventory if pageid not in checked][:args.limit]
    args.survey.parent.mkdir(parents=True, exist_ok=True)
    with args.survey.open("a", buffering=1) as output:
        for offset in range(0, len(pending), 50):
            for page in file_pages({
                "pageids": "|".join(pending[offset:offset + 50]),
                "prop": "coordinates|imageinfo",
                "iiprop": "size",
            }, args.user_agent):
                images = page.get("imageinfo", [])
                coords = page.get("coordinates", [])
                evidence = {"pageid": page["pageid"], "title": page["title"], "sphere": False}
                if images:
                    evidence.update(
                        width=images[0]["width"], height=images[0]["height"],
                        sphere=sphere_dimensions(images[0]),
                    )
                if coords:
                    evidence["location"] = [coords[0]["lon"], coords[0]["lat"]]
                output.write(json.dumps(evidence, ensure_ascii=False) + "\n")
            print(f"Surveyed {min(offset + 50, len(pending))}/{len(pending)} new files", flush=True)


if __name__ == "__main__":
    main()
