# Beginner panorama collection

The target is 2,000 distinct Indian panoramas and 1,000 from recognizable cities outside India. Track discovered candidates separately from the verified local JPEGs in the playable catalogs. The target counts refer to those local JPEGs.

## Current selection rules

Save the collection locally. The bulk collection uses a location-based difficulty proxy: licensed, documented 360° panoramas within the selected cities. It does not inspect image content, so individual rounds may still vary in difficulty. Keep at least 100 metres between accepted camera locations across the collection. Aim for roughly 50 panoramas per country in the worldwide pool and enforce a hard cap of 100. Balance India across covered cities as far as the available source inventory permits.

`stage_by_location.py OUTPUT POOL CANDIDATE_JSONL [CANDIDATE_JSONL ...]` adds catalog entries after successfully writing their JPEGs. It saves the partial catalogs after each batch and can resume from the same output directory. Run only one writer per output directory.

The earlier visual-review workflow is retained below for reference.

## Sourcing and selection

1. Start with the Wikimedia Commons Mapillary city categories and their sequence subcategories. Inventory JPEG page IDs before requesting image metadata. Supplement areas with sparse Commons coverage using the official Mapillary API with an access token and small city bounding boxes. Select `is_pano=true` and retain original source IDs, author, camera position, and license. Use Panoramax only where a source instance has reusable imagery and enough city coverage.
2. Require a geotag, a reusable license and credited author, and an approximately 2:1 image at least 2,048 pixels wide. The ratio is a candidate filter. Verify full spherical coverage and outdoor suitability on review. Deduplicate source IDs and near-identical shots, including photos imported from Mapillary into Commons. Apply an initial 100 m separation within each city and keep one shot per junction or nearly identical stretch.
3. Prefer visible clues over geographic proxies. Accept a sphere with at least two independently useful cues, including one that helps identify the city or subregion. Examples include a legible local business or transit sign, a street sign with a place name, characteristic transit liveries, recognizable architecture, or road markings that reinforce the location. Reject generic roads, tunnels, unreadable shots, and scenes dominated by an iconic landmark. Inspect multiple headings per sphere to check legibility, exposure, privacy blur, and stitching. City centers and commercial corridors are candidate sources; their location alone does not qualify an image as easy.
4. Build the Indian pool across metro areas such as Delhi NCR, Mumbai, Bengaluru, Chennai, Hyderabad, Kolkata, Pune and Ahmedabad and add cities such as Jaipur, Lucknow, Surat, Kochi, Chandigarh, Indore, Nagpur, Varanasi and Agra as usable coverage permits. Build the worldwide pool across recognizable cities in about 20 countries, aiming for around 50 panoramas per country. Cap each country at 100 approved panoramas total across all its cities. Count countries by the panorama’s camera coordinates. Add another country if the existing countries have too few qualifying scenes. For India, start with a per-city cap of 200 and adjust based on coverage. Keep the clue and spacing requirements in both pools.
5. Calibrate a random sample with beginners in no-move play, using separate India-only and worldwide rounds. Record median distance and the percentage of players who got within 50 km, separately for each pool. Revise the clue rubric from these results before expanding. These are internal measurements, since the source metadata does not publish a GeoGuessr difficulty score.

## Storage and verification

Store selected files locally as equirectangular JPEGs, downscaled to at most 4,096 × 2,048. The staging tool strips embedded metadata and records scoring coordinates, source URLs, attribution, license, file size, and checksums in the local manifest. The game catalogs reference relative image paths.

Run `python3 verify_library.py LIBRARY --require-complete` to check the pool counts, country cap, pairwise spacing, and file checksums. The images can be served by StreetSeekr directly from the local filesystem.

## Commons inventory

```sh
python3 commons_inventory.py 'Category:Photographs of India from Mapillary' inventory-india.json --user-agent 'StreetSeekrCatalog/0.1 (your contact)'
python3 commons_shortlist.py inventory-india.json india-candidates.jsonl --user-agent 'StreetSeekrCatalog/0.1 (your contact)'
```

The shortlist records metadata eligibility only. Every row starts with review pending.

For a locally stored collection, run `prepare_review.py` on each shortlist to save original images and four-heading review sheets. In its review JSONL, use `review: "approved"`, `pool: "india"` or `"world"`, and a `clues` field when you verify an image against the rubric. Then run `python3 stage_approved.py OUTPUT REVIEW_JSONL [REVIEW_JSONL ...]`. It writes the compressed JPEGs, checksum manifest, and local StreetSeekr catalogs. Save the library on disk and point `STREETSEEKR_PANORAMA_CATALOG` at the desired catalog.

## Panoramax inventory

```sh
python3 panoramax_inventory.py Bengaluru IN 77.35,12.75,77.85,13.22 bengaluru-candidates.jsonl
```

The Panoramax inventory checks the source projection, asset, contributor and license, then subdivides the bounding box when a search reaches its result limit. Use `--requests` to bound a coverage probe. High frame counts on a single sequence do not establish useful coverage. Run the spacing filter and inspect review sheets before selecting any frames. Record each approved row’s ISO country code. The staging tool enforces the 100-per-country cap across the entire worldwide export.

For the Mapillary API alternative, configure `MAPILLARY_ACCESS_TOKEN` in the process environment and run `mapillary_inventory.py` with a small city bounding box. Terms and image availability should be checked against the account and returned API results before running a bulk collection.
