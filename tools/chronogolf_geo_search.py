#!/usr/bin/env python3
"""
Discover Chronogolf/Lightspeed courses by searching their marketplace API
across a grid of US coordinates.

The Chronogolf marketplace API supports location-based searches. By querying
across a grid of coordinates covering the US, we can find all public courses.

Usage:
    python3 chronogolf_geo_search.py              # Full US scan
    python3 chronogolf_geo_search.py --resume     # Resume from checkpoint
    python3 chronogolf_geo_search.py --generate   # Generate output from checkpoint
"""

import httpx
import asyncio
import json
import os
import argparse
from datetime import datetime, timedelta

CHECKPOINT_FILE = "chronogolf_scan_checkpoint.json"
OUTPUT_FILE = "chronogolf_courses_found.json"

# Chronogolf marketplace search API
SEARCH_URL = "https://www.chronogolf.com/marketplace/v2/clubs"

# Grid of coordinates covering the continental US + Hawaii + Alaska
# Each point searches ~100mi radius, so ~2 degree spacing covers the US
US_GRID = []

# Continental US: lat 25-49, lon -125 to -67
for lat in range(25, 50, 2):
    for lon in range(-125, -66, 2):
        US_GRID.append((lat, lon))

# Hawaii
US_GRID.append((21.3, -157.8))  # Oahu
US_GRID.append((20.8, -156.3))  # Maui
US_GRID.append((19.7, -155.5))  # Big Island

# Alaska (major cities)
US_GRID.append((61.2, -149.9))  # Anchorage
US_GRID.append((64.8, -147.7))  # Fairbanks

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
    'Accept': 'application/json',
    'Referer': 'https://www.chronogolf.com/',
}


def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE) as f:
            return json.load(f)
    return {"searched_coords": [], "courses": {}}


def save_checkpoint(data):
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump(data, f)


async def search_location(client, lat, lon):
    """Search Chronogolf marketplace near a coordinate."""
    courses = []
    page = 1

    while True:
        params = {
            "lat": lat,
            "lng": lon,
            "radius": 200,  # km - ~125 miles
            "page": page,
            "per_page": 50,
        }

        try:
            resp = await client.get(SEARCH_URL, params=params, timeout=15.0)
            if resp.status_code != 200:
                break

            data = resp.json()
            clubs = data if isinstance(data, list) else data.get("clubs", [])

            if not clubs:
                break

            for club in clubs:
                courses.append({
                    "course_id": club.get("id") or club.get("uuid", ""),
                    "name": club.get("name", ""),
                    "city": club.get("city", ""),
                    "state": club.get("state", "") or club.get("province", ""),
                    "country": club.get("country", ""),
                    "latitude": club.get("latitude"),
                    "longitude": club.get("longitude"),
                    "booking_slug": club.get("slug", ""),
                    "phone": club.get("phone", ""),
                    "address": club.get("address", ""),
                    "zip": club.get("postal_code", ""),
                    "holes": club.get("holes"),
                })

            if len(clubs) < 50:
                break
            page += 1
            if page > 20:
                break

        except Exception as e:
            print(f"  Error at ({lat}, {lon}) page {page}: {e}")
            break

    return courses


async def scan_grid(resume=False):
    """Search across the US coordinate grid."""
    checkpoint = load_checkpoint() if resume else {"searched_coords": [], "courses": {}}
    searched = set(tuple(c) for c in checkpoint["searched_coords"])

    remaining = [(lat, lon) for lat, lon in US_GRID if (lat, lon) not in searched]
    print(f"Grid points: {len(US_GRID)} total, {len(remaining)} remaining")
    print(f"Courses found so far: {len(checkpoint['courses'])}")
    print()

    async with httpx.AsyncClient(headers=HEADERS) as client:
        for i, (lat, lon) in enumerate(remaining):
            courses = await search_location(client, lat, lon)

            new_count = 0
            for course in courses:
                cid = str(course.get("course_id", ""))
                if cid and cid not in checkpoint["courses"]:
                    # Only include US courses
                    country = (course.get("country") or "").upper()
                    if country in ("US", "USA", "UNITED STATES", ""):
                        checkpoint["courses"][cid] = course
                        new_count += 1

            checkpoint["searched_coords"].append([lat, lon])
            searched.add((lat, lon))

            total = len(checkpoint["courses"])
            print(f"[{i+1}/{len(remaining)}] ({lat}, {lon}): {len(courses)} nearby, {new_count} new → {total} total")

            if (i + 1) % 10 == 0:
                save_checkpoint(checkpoint)

            await asyncio.sleep(0.3)

    save_checkpoint(checkpoint)
    return checkpoint


def generate_courses_file(checkpoint, existing_ids=None):
    """Generate courses_chronogolf_expanded.py from scan results."""
    courses = []
    for cid, data in checkpoint["courses"].items():
        if existing_ids and cid in existing_ids:
            continue

        if not data.get("name"):
            continue

        # Ensure state is 2-letter code
        state = data.get("state", "")
        if len(state) > 2:
            # Try to convert full state name to abbreviation
            state = state[:2].upper()  # Rough fallback

        courses.append(data)

    courses.sort(key=lambda c: (c.get("state", "ZZ"), c.get("name", "")))

    lines = ["CHRONOGOLF_NEW_COURSES = ["]
    for c in courses:
        parts = [
            f"'course_id': {repr(str(c['course_id']))}",
            f"'name': {repr(c['name'])}",
            f"'booking_slug': {repr(c.get('booking_slug', ''))}",
        ]
        if c.get('state'):
            parts.append(f"'state': {repr(c['state'])}")
        if c.get('city'):
            parts.append(f"'city': {repr(c['city'])}")

        lines.append(f"    {{{', '.join(parts)}}},")

    lines.append("]")

    outfile = 'courses_chronogolf_new.py'
    with open(outfile, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(f"\nWrote {outfile} with {len(courses)} NEW courses")

    with open(OUTPUT_FILE, 'w') as f:
        json.dump(courses, f, indent=2)
    print(f"Wrote {OUTPUT_FILE}")


def load_existing_ids():
    """Load existing Chronogolf course IDs."""
    for path in ['backend/courses_chronogolf.py', 'courses_chronogolf.py', '../backend/courses_chronogolf.py']:
        if os.path.exists(path):
            with open(path) as f:
                content = f.read()
            import re
            ids = set(re.findall(r"'course_id':\s*'([^']+)'", content))
            print(f"Loaded {len(ids)} existing Chronogolf course IDs from {path}")
            return ids
    print("No existing courses_chronogolf.py found")
    return set()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--generate', action='store_true')
    args = parser.parse_args()

    if args.generate:
        checkpoint = load_checkpoint()
        if not checkpoint["courses"]:
            print("No checkpoint data found.")
            return
        existing = load_existing_ids()
        generate_courses_file(checkpoint, existing)
        return

    print(f"Scanning Chronogolf marketplace across {len(US_GRID)} US grid points")
    print(f"ETA: ~{len(US_GRID) * 0.5 / 60:.0f} min\n")

    checkpoint = asyncio.run(scan_grid(resume=args.resume))
    found = len(checkpoint["courses"])
    print(f"\nDone! Found {found} total Chronogolf courses")

    existing = load_existing_ids()
    generate_courses_file(checkpoint, existing)


if __name__ == '__main__':
    main()
