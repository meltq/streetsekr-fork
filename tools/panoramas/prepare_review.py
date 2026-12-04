"""Download spaced candidate spheres and produce four-heading review sheets."""

import argparse
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

MAX_BYTES = 32 * 1024 * 1024


def distance_meters(first, second):
    lon1, lat1, lon2, lat2 = map(math.radians, (*first, *second))
    a = math.sin((lat2 - lat1) / 2) ** 2
    a += math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 12_742_000 * math.asin(min(1, math.sqrt(a)))


def download(row, destination, user_agent):
    url = row["downloadUrl"]
    host = urlsplit(url).hostname
    known_host = host in {
        "upload.wikimedia.org", "panoramax.openstreetmap.fr", "panoramax.ign.fr",
        "images.panoramax.basi.re", "images.panoramax.osm.be",
        "nl.panoramax.xyz", "panoramax.osm.tw",
        "bikespace-panoramax-public.s3.bhs.io.cloud.ovh.net",
    }
    mapillary_cdn = row["id"].startswith("mapillary-") and host and host.endswith(".fbcdn.net")
    if not (known_host or mapillary_cdn):
        raise ValueError(f"Unexpected panorama image host: {host}")
    with urlopen(Request(url, headers={"User-Agent": user_agent}), timeout=30) as response:
        if response.headers.get_content_type() != "image/jpeg":
            raise ValueError(f"Unexpected image type for {row['id']}")
        with tempfile.TemporaryFile() as body:
            remaining = MAX_BYTES
            while chunk := response.read(64 * 1024):
                remaining -= len(chunk)
                if remaining < 0:
                    raise ValueError(f"Image exceeds download limit: {row['id']}")
                body.write(chunk)
            body.seek(0)
            with destination.open("wb") as output:
                shutil.copyfileobj(body, output)


def contact_sheet(source, destination):
    filters = ["[0:v]split=4[a][b][c][d]"]
    for source_pad, output_pad, yaw in zip("abcd", "efgh", (0, 90, 180, -90)):
        filters.append(
            f"[{source_pad}]v360=equirect:flat:yaw={yaw}:h_fov=95:v_fov=65:"
            f"w=640:h=400[{output_pad}]"
        )
    filters.append("[e][f][g][h]xstack=inputs=4:layout=0_0|640_0|0_400|640_400[sheet]")
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(source),
         "-filter_complex_threads", "1", "-filter_complex", ";".join(filters), "-map", "[sheet]",
         "-frames:v", "1", "-q:v", "3", str(destination)],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shortlist", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--spacing-metres", type=float, default=100)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--user-agent", required=True)
    args = parser.parse_args()
    if args.limit < 1 or args.spacing_metres < 0:
        parser.error("limit must be positive and spacing must be nonnegative")
    images = args.output / "images"
    sheets = args.output / "sheets"
    images.mkdir(parents=True, exist_ok=True)
    sheets.mkdir(parents=True, exist_ok=True)
    candidates = [json.loads(line) for line in args.shortlist.read_text().splitlines() if line]
    random.Random(args.seed).shuffle(candidates)
    review_path = args.output / "review.jsonl"
    selected = [json.loads(line) for line in review_path.read_text().splitlines()] if review_path.exists() else []
    selected_ids = {row["id"] for row in selected}
    for row in candidates:
        if len(selected) >= args.limit:
            break
        if row["id"] in selected_ids:
            continue
        if any(distance_meters(row["location"], other["location"]) < args.spacing_metres
               for other in selected):
            continue
        filename = f"{row['id']}.jpg"
        original = images / filename
        sheet = sheets / filename
        try:
            if not original.exists():
                download(row, original, args.user_agent)
            if not sheet.exists():
                contact_sheet(original, sheet)
        except (OSError, URLError, ValueError, subprocess.CalledProcessError) as error:
            status = getattr(error, "code", None)
            detail = f"HTTP {status}" if status else type(error).__name__
            print(f"Skipped {row['id']}: {detail}", file=sys.stderr, flush=True)
            continue
        selected.append({**row, "localPath": f"images/{filename}", "reviewSheet": f"sheets/{filename}"})
        selected_ids.add(row["id"])
        with review_path.open("a") as output:
            output.write(json.dumps(selected[-1], ensure_ascii=False) + "\n")
        print(f"{len(selected)}/{args.limit} {row['id']}", flush=True)


if __name__ == "__main__":
    main()
