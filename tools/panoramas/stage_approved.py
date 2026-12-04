"""Build a local StreetSeekr image library from visually approved picks."""

import argparse
from collections import Counter
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path


def write_json(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        json.dump(data, output, ensure_ascii=False, indent=2)
        output.write("\n")
    os.replace(temporary, path)


def stage_image(source, destination):
    with tempfile.NamedTemporaryFile(suffix=".jpg", dir=destination.parent) as output:
        subprocess.run([
            "magick", str(source), "-resize", "4096x2048>", "-strip",
            "-sampling-factor", "4:2:0", "-quality", "88", f"jpeg:{output.name}",
        ], check=True)
        image = Path(output.name).read_bytes()
    destination.write_bytes(image)
    return {"bytes": len(image), "sha256": hashlib.sha256(image).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("review_files", type=Path, nargs="+")
    args = parser.parse_args()
    approved = {}
    worldwide = Counter()
    for filename in args.review_files:
        for line in filename.read_text().splitlines():
            row = json.loads(line)
            if row.get("review") != "approved":
                continue
            ident = row["id"]
            if not re.fullmatch(r"[A-Za-z0-9_-]+", ident) or ident in approved:
                raise ValueError(f"Duplicate or invalid panorama ID: {ident}")
            if row.get("pool") not in {"india", "world"} or not row.get("clues"):
                raise ValueError(f"Approved item lacks pool or clue notes: {ident}")
            country = row.get("country")
            if row["pool"] == "world":
                if not isinstance(country, str) or not re.fullmatch(r"[A-Z]{2}", country) or country == "IN":
                    raise ValueError(f"Worldwide item needs a non-India ISO alpha-2 country: {ident}")
                worldwide[country] += 1
                if worldwide[country] > 100:
                    raise ValueError(f"Worldwide country cap exceeded for {country}")
            elif country != "IN":
                raise ValueError(f"India pool item must be marked IN: {ident}")
            approved[ident] = (row, filename.parent / row["localPath"])

    if not approved:
        parser.error("No approved panoramas in the supplied reviews")

    args.output.mkdir(parents=True, exist_ok=True)
    manifest = []
    for ident, (row, source) in approved.items():
        relative = Path("images") / row["pool"] / f"{ident}.jpg"
        destination = args.output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        checksum = stage_image(source, destination)
        manifest.append({**row, "localPath": str(relative), **checksum,
                         "modifications": "Resized as needed, metadata removed, JPEG re-encoded"})

    for pool in ("india", "world"):
        rows = [row for row in manifest if row["pool"] == pool]
        catalog = [
            {
                "id": row["id"], "location": row["location"], "localPath": row["localPath"],
                "attribution": row["attribution"] + " (resized/re-encoded)",
                "licenseUrl": row["licenseUrl"],
            }
            for row in rows
        ]
        if catalog:
            write_json(args.output / f"{pool}.json", catalog)
        print(f"{pool}: {len(rows)} files, {sum(row['bytes'] for row in rows):,} bytes")

    for country, count in sorted(worldwide.items()):
        print(f"  {country}: {count}")
    write_json(args.output / "manifest.json", manifest)


if __name__ == "__main__":
    main()
