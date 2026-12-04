"""Verify the local StreetSeekr panorama catalog and its storage."""

import argparse
import hashlib
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from prepare_review import distance_meters
from stage_by_location import COUNTRY_CAP, SPACING_METERS, TARGETS


def verify(base, require_complete):
    manifest = json.loads((base / "manifest.json").read_text())
    assert len({row["id"] for row in manifest}) == len(manifest), "Duplicate panorama IDs"
    countries = Counter(row["country"] for row in manifest if row["pool"] == "world")
    assert "IN" not in countries and max(countries.values(), default=0) <= COUNTRY_CAP
    for pool, target in TARGETS.items():
        rows = [row for row in manifest if row["pool"] == pool]
        catalog = json.loads((base / f"{pool}.json").read_text())
        expected = {row["id"]: (row["localPath"], row["location"]) for row in rows}
        actual = {row["id"]: (row["localPath"], row["location"]) for row in catalog}
        assert expected == actual and len(catalog) == len(rows), f"{pool} catalog inconsistent"
        assert len(rows) == target if require_complete else len(rows) <= target
        print(f"{pool}: {len(rows)}/{target}, {sum(row['bytes'] for row in rows):,} bytes")
    for first, second in combinations(manifest, 2):
        lat1, lat2 = first["location"][1], second["location"][1]
        if abs(lat1 - lat2) > 0.001:
            continue
        if distance_meters(first["location"], second["location"]) < SPACING_METERS:
            raise ValueError(f"Locations too close: {first['id']} and {second['id']}")
    for row in manifest:
        content = (base / row["localPath"]).read_bytes()
        assert len(content) == row["bytes"], f"Incorrect image length: {row['id']}"
        assert hashlib.sha256(content).hexdigest() == row["sha256"], f"Bad image checksum: {row['id']}"
        assert row.get("attribution") and row.get("licenseUrl"), f"Missing image credit: {row['id']}"
        if row["pool"] == "india":
            assert row["country"] == "IN", f"Invalid India entry: {row['id']}"
    print("Worldwide country counts:", dict(sorted(countries.items())))
    print(f"Verified {len(manifest)} file checksums and {SPACING_METERS} m spacing.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    verify(args.library, args.require_complete)
