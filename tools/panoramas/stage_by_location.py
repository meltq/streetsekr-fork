"""Stage licensed city panoramas using spatial selection and no visual review."""

import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import tempfile
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mapillary_hydrate import SpacingIndex, read_rows
from prepare_review import download
from stage_approved import write_json

TARGETS = {"india": 2000, "world": 1000}
COUNTRY_CAP = 100
SPACING_METERS = 100


def save_image(row, output):
    relative = Path("images") / row["pool"] / f"{row['id']}.jpg"
    destination = output / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        original = Path(temp) / "source.jpg"
        resized = Path(temp) / "staged.jpg"
        download(row, original, "StreetSeekrCatalog/0.1 (offline panorama collection)")
        result = subprocess.run([
            "magick", "-limit", "thread", "1", str(original), "-resize", "4096x2048>",
            "-strip", "-sampling-factor", "4:2:0", "-quality", "88",
            "-write", str(resized), "-format", "%w %h", "info:",
        ], capture_output=True, text=True)
        if result.returncode:
            # Some 360° originals exceed ImageMagick's configured input width.
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "1",
                "-i", str(original), "-filter_threads", "1",
                "-vf", "scale='min(4096,iw)':-2", "-frames:v", "1",
                "-map_metadata", "-1", "-q:v", "3", "-threads", "1", str(resized),
            ], check=True, capture_output=True)
            result = subprocess.run([
                "ffprobe", "-v", "error", "-show_entries", "stream=width,height",
                "-of", "csv=p=0", str(resized),
            ], check=True, capture_output=True, text=True)
        width, height = map(int, result.stdout.replace(",", " ").split())
        if width < 2048 or abs(width / height - 2) > 0.02:
            raise ValueError("Image dimensions are unsuitable for a full panorama")
        content = resized.read_bytes()
        os.replace(resized, destination)
    return {
        **{key: value for key, value in row.items() if key != "downloadUrl"},
        "localPath": str(relative),
        "review": "location-selected",
        "difficultyProxy": "Documented full sphere inside the selected city coverage area",
        "width": width,
        "height": height,
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "modifications": "Resized as needed, metadata removed, JPEG re-encoded",
    }


def publish(base, manifest):
    for pool in TARGETS:
        catalog = [{
            "id": row["id"], "location": row["location"], "localPath": row["localPath"],
            "attribution": row["attribution"] + " (resized/re-encoded)",
            "licenseUrl": row["licenseUrl"],
        } for row in manifest if row["pool"] == pool]
        write_json(base / f"{pool}.json", catalog)
    write_json(base / "manifest.json", manifest)


def groups(paths, pool, known):
    grouped = defaultdict(list)
    for path in paths:
        for row in read_rows(path):
            ident = row["id"]
            country = row.get("country")
            if ident in known or row.get("pool") != pool:
                continue
            if not re.fullmatch(r"[A-Za-z0-9_-]+", ident) or not country or not row.get("city"):
                continue
            if not re.fullmatch(r"[A-Z]{2}", country) or (country == "IN") != (pool == "india"):
                continue
            known.add(ident)
            key = row["city"] if pool == "india" else country
            grouped[key].append(row)
    rng = random.Random(2026)
    for rows in grouped.values():
        rng.shuffle(rows)
    return {key: deque(rows) for key, rows in grouped.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("pool", choices=TARGETS)
    parser.add_argument("candidate_files", type=Path, nargs="+")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    base = args.output
    base.mkdir(parents=True, exist_ok=True)
    manifest_path = base / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else []
    if args.workers < 1:
        parser.error("workers must be positive")
    pool = args.pool
    count = sum(row["pool"] == pool for row in manifest)
    group_counts = Counter(
        row["city"] if pool == "india" else row["country"] for row in manifest if row["pool"] == pool
    )
    queues = groups(args.candidate_files, pool, {row["id"] for row in manifest})

    with ThreadPoolExecutor(args.workers) as workers:
        while queues and count < TARGETS[pool]:
            spacing = SpacingIndex(SPACING_METERS, [row["location"] for row in manifest])
            batch = []
            batch_counts = Counter()
            for _ in range(min(args.workers * 4, TARGETS[pool] - count)):
                while queues:
                    key = min(queues, key=lambda value: (group_counts[value] + batch_counts[value], value))
                    if pool == "world" and group_counts[key] + batch_counts[key] >= COUNTRY_CAP:
                        del queues[key]
                        continue
                    queue = queues[key]
                    row = queue.popleft()
                    if not queue:
                        del queues[key]
                    if spacing.has_nearby(row["location"]):
                        continue
                    spacing.add(row["location"])
                    batch.append((key, row))
                    batch_counts[key] += 1
                    break
                if not queues:
                    break
            jobs = [(key, row, workers.submit(save_image, row, base)) for key, row in batch]
            for key, row, job in jobs:
                try:
                    saved = job.result()
                except (OSError, ValueError, subprocess.CalledProcessError) as error:
                    detail = f"HTTP {error.code}" if hasattr(error, "code") else type(error).__name__
                    print(f"Skipped {row['id']}: {detail}", flush=True)
                    continue
                manifest.append(saved)
                count += 1
                group_counts[key] += 1
            publish(base, manifest)
            print(f"{pool}: {count}/{TARGETS[pool]} panoramas saved", flush=True)

    print(f"{pool}: {count}/{TARGETS[pool]} total; group counts {dict(sorted(group_counts.items()))}", flush=True)


if __name__ == "__main__":
    main()
