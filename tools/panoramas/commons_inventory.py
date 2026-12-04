"""Inventory public Commons panorama candidates without downloading imagery."""

import argparse
import json
import re
import sys
import time
from collections import deque
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://commons.wikimedia.org/w/api.php"
JPEG = re.compile(r"\.jpe?g$", re.IGNORECASE)


def query(params, user_agent):
    request = Request(
        API + "?" + urlencode({"action": "query", "format": "json",
                              "formatversion": 2, "maxlag": 5, **params}),
        headers={"User-Agent": user_agent},
    )
    for attempt in range(5):
        try:
            with urlopen(request, timeout=30) as response:
                result = json.load(response)
            if result.get("error", {}).get("code") == "maxlag":
                time.sleep(2 ** (attempt + 1))
                continue
            if "error" in result:
                raise RuntimeError(result["error"])
            return result
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 4:
                raise
            delay = error.headers.get("Retry-After", "")
            time.sleep(int(delay) if delay.isdigit() else 2 ** (attempt + 1))
        except URLError:
            if attempt == 4:
                raise
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("Commons stayed unavailable")


def pages(params, user_agent):
    continuation = {}
    while True:
        result = query({**params, **continuation}, user_agent)
        yield result.get("query", {})
        continuation = result.get("continue")
        if not continuation:
            break


def file_pages(params, user_agent):
    """Merge file properties returned across independent API continuations."""
    by_id = {}
    for result in pages(params, user_agent):
        for page in result.get("pages", []):
            accumulated = by_id.setdefault(page["pageid"], {})
            for field, value in page.items():
                if value or field not in accumulated:
                    accumulated[field] = value
    return by_id.values()


def crawl(root, user_agent):
    pending = deque([root])
    seen = {root}
    files = {}
    while pending:
        category = pending.popleft()
        for batch in pages({"list": "categorymembers", "cmtitle": category,
                            "cmtype": "subcat|file", "cmlimit": 500}, user_agent):
            for member in batch.get("categorymembers", []):
                title = member["title"]
                if member["ns"] == 14 and title not in seen:
                    pending.append(title)
                    seen.add(title)
                elif member["ns"] == 6 and JPEG.search(title):
                    files[member["pageid"]] = title
        print(f"{len(seen)} categories, {len(files)} JPEG candidates after {category}",
              file=sys.stderr, flush=True)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="Full Commons category title including Category:")
    parser.add_argument("output", type=Path)
    parser.add_argument("--user-agent", required=True, help="Application name and contact")
    args = parser.parse_args()
    candidates = crawl(args.root, args.user_agent)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(candidates, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
