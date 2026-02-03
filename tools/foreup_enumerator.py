#!/usr/bin/env python3
"""
Discover ForeUP courses by enumerating course IDs.

ForeUP uses numeric course_ids (observed range ~18000-30000+).
The API at foreupsoftware.com/index.php/api/booking/times accepts
any course_id and returns tee times if valid, or an error/empty if not.

We also hit the course info endpoint to get name, city, state, etc.

Usage:
    python3 foreup_enumerator.py                    # Scan default range
    python3 foreup_enumerator.py --start 18000 --end 30000
    python3 foreup_enumerator.py --resume           # Resume from checkpoint
    python3 foreup_enumerator.py --generate         # Generate output from checkpoint
"""

import httpx
import asyncio
import json
import os
import argparse
from datetime import datetime, timedelta

CHECKPOINT_FILE = "foreup_scan_checkpoint.json"
OUTPUT_FILE = "foreup_courses_found.json"

# Known ForeUP API
FOREUP_TIMES_API = "https://foreupsoftware.com/index.php/api/booking/times"
FOREUP_COURSE_API = "https://foreupsoftware.com/index.php/api/booking/course"

# We'll test with a date 3 days from now to maximize chance of seeing tee times
TEST_DATE = (datetime.now() + timedelta(days=3)).strftime("%m-%d-%Y")

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
    'Accept': 'application/json',
    'Referer': 'https://foreupsoftware.com/index.php/booking/',
}


def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE) as f:
            return json.load(f)
    return {"scanned": {}, "found": {}}


def save_checkpoint(data):
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump(data, f)


async def probe_course_id(client, course_id):
    """Try to get course info for a given ID. Returns course dict or None."""
    # First try the course info endpoint
    try:
        resp = await client.get(
            FOREUP_COURSE_API,
            params={"id": course_id, "api_key": "no_limits"},
            timeout=8.0
        )
        if resp.status_code == 200:
            data = resp.json()
            # Valid course returns object with name, city, state, etc.
            if isinstance(data, dict) and data.get("name"):
                return {
                    "course_id": course_id,
                    "name": data.get("name", ""),
                    "city": data.get("city", ""),
                    "state": data.get("state", ""),
                    "zip": data.get("zip", ""),
                    "phone": data.get("phone", ""),
                    "latitude": data.get("latitude"),
                    "longitude": data.get("longitude"),
                    "holes": data.get("holes", 18),
                    "schedule_id": data.get("schedule_id", 0),
                    "booking_class": data.get("booking_class", 0),
                }
    except Exception:
        pass

    # Fallback: try the tee times endpoint - if it returns data, course exists
    try:
        resp = await client.get(
            FOREUP_TIMES_API,
            params={
                "time": "all",
                "date": TEST_DATE,
                "holes": "all",
                "players": 0,
                "booking_class": 0,
                "schedule_id": 0,
                "specials_only": 0,
                "api_key": "no_limits",
                "course_id": course_id,
            },
            timeout=8.0
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                # Extract what we can from the tee time data
                first = data[0]
                return {
                    "course_id": course_id,
                    "name": first.get("course_name", f"ForeUP Course {course_id}"),
                    "city": "",
                    "state": "",
                    "schedule_id": first.get("schedule_id", 0),
                    "booking_class": first.get("booking_class", 0),
                }
    except Exception:
        pass

    return None


async def scan_range(start, end, concurrency=10, resume=False):
    """Scan a range of course IDs with concurrent requests."""
    checkpoint = load_checkpoint() if resume else {"scanned": {}, "found": {}}
    found_count = len(checkpoint["found"])
    total = end - start

    sem = asyncio.Semaphore(concurrency)

    async with httpx.AsyncClient(headers=HEADERS) as client:
        batch_size = 100
        for batch_start in range(start, end, batch_size):
            batch_end = min(batch_start + batch_size, end)
            tasks = []

            for cid in range(batch_start, batch_end):
                if str(cid) in checkpoint["scanned"]:
                    continue

                async def probe_with_sem(course_id=cid):
                    async with sem:
                        return course_id, await probe_course_id(client, course_id)

                tasks.append(probe_with_sem())

            if not tasks:
                continue

            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    continue
                cid, course = result
                checkpoint["scanned"][str(cid)] = True
                if course:
                    checkpoint["found"][str(cid)] = course
                    found_count += 1
                    name = course.get("name", "?")
                    state = course.get("state", "?")
                    city = course.get("city", "?")
                    print(f"  ✓ [{cid}] {name} ({city}, {state})")

            scanned = len(checkpoint["scanned"])
            pct = scanned / total * 100
            print(f"[{scanned}/{total}] ({pct:.1f}%) - {found_count} courses found", end='\r')

            save_checkpoint(checkpoint)

            # Small delay between batches to be respectful
            await asyncio.sleep(0.2)

    save_checkpoint(checkpoint)
    return checkpoint


def generate_courses_file(checkpoint, existing_ids=None):
    """Generate courses_foreup_expanded.py from scan results."""
    courses = []
    for cid_str, data in sorted(checkpoint["found"].items(), key=lambda x: x[0]):
        cid = int(cid_str)
        if existing_ids and cid in existing_ids:
            continue  # Skip already-known courses

        if not data.get("name") or not data.get("schedule_id"):
            continue

        courses.append(data)

    # Sort by state then name
    courses.sort(key=lambda c: (c.get("state", "ZZ"), c.get("name", "")))

    lines = ["FOREUP_NEW_COURSES = ["]
    for c in courses:
        parts = [
            f"'course_id': {c['course_id']}",
            f"'name': {repr(c['name'])}",
            f"'schedule_id': {c.get('schedule_id', 0)}",
            f"'booking_class': {c.get('booking_class', 0)}",
        ]
        if c.get('state'):
            parts.append(f"'state': {repr(c['state'])}")
        if c.get('city'):
            parts.append(f"'city': {repr(c['city'])}")

        lines.append(f"    {{{', '.join(parts)}}},")

    lines.append("]")

    outfile = 'courses_foreup_new.py'
    with open(outfile, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(f"\nWrote {outfile} with {len(courses)} NEW courses (not in existing list)")

    with open(OUTPUT_FILE, 'w') as f:
        json.dump(courses, f, indent=2)
    print(f"Wrote {OUTPUT_FILE}")


def load_existing_ids():
    """Load existing ForeUP course IDs to avoid duplicates."""
    try:
        import sys
        # Try to find courses_foreup.py in common locations
        for path in ['backend/courses_foreup.py', 'courses_foreup.py', '../backend/courses_foreup.py']:
            if os.path.exists(path):
                # Read and extract course_ids
                with open(path) as f:
                    content = f.read()
                import re
                ids = set(int(m) for m in re.findall(r"'course_id':\s*(\d+)", content))
                print(f"Loaded {len(ids)} existing ForeUP course IDs from {path}")
                return ids
        print("No existing courses_foreup.py found - will include all discovered courses")
        return set()
    except Exception as e:
        print(f"Warning: couldn't load existing IDs: {e}")
        return set()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', type=int, default=3000, help='Start of ID range')
    parser.add_argument('--end', type=int, default=35000, help='End of ID range')
    parser.add_argument('--concurrency', type=int, default=10, help='Concurrent requests')
    parser.add_argument('--resume', action='store_true', help='Resume from checkpoint')
    parser.add_argument('--generate', action='store_true', help='Just generate output')
    args = parser.parse_args()

    if args.generate:
        checkpoint = load_checkpoint()
        if not checkpoint["found"]:
            print("No checkpoint data found.")
            return
        existing = load_existing_ids()
        generate_courses_file(checkpoint, existing)
        return

    total = args.end - args.start
    print(f"Scanning ForeUP course IDs {args.start}-{args.end} ({total} IDs)")
    print(f"Test date: {TEST_DATE}")
    print(f"Concurrency: {args.concurrency}")
    if args.resume:
        print("Resuming from checkpoint...")
    print()

    checkpoint = asyncio.run(scan_range(args.start, args.end, args.concurrency, args.resume))
    found = len(checkpoint["found"])
    print(f"\n\nDone! Found {found} active ForeUP courses")

    existing = load_existing_ids()
    generate_courses_file(checkpoint, existing)


if __name__ == '__main__':
    main()
