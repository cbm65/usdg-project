#!/usr/bin/env python3
"""
Chronogolf Course Name Enricher
Queries each duplicate course UUID to get the real course name (e.g. "Blue", "Gold", "Par 3").
Appends the course name to the club name: "Wigwam Golf - Blue"

Usage:
  python3 chronogolf_enrich.py
  
Reads: courses_output.json (raw scraper output)
Writes: courses_chronogolf.py (enriched, ready for backend)
"""

import json
import re
import time
import requests
from collections import defaultdict
from datetime import datetime, timedelta

API_URL = "https://www.chronogolf.com/marketplace/v2/teetimes"

def get_course_name(course_id, dates):
    """Fetch tee times for a course UUID across multiple dates and extract the course name."""
    for date in dates:
        try:
            resp = requests.get(API_URL, params={
                "course_ids": course_id,
                "start_date": date,
                "page": 1,
            }, timeout=10)
            data = resp.json()
            teetimes = data.get("teetimes", [])
            if teetimes:
                return teetimes[0].get("course", {}).get("name", "")
        except Exception as e:
            print(f"  Error fetching {course_id} on {date}: {e}")
        time.sleep(0.15)
    return ""


def main():
    with open("courses_output.json") as f:
        data = json.load(f)

    # Remove junk
    skip = re.compile(r'\b(demo|test|deleted|sandbox|staging|sample|closed|inactive|defunct|template|placeholder|do not use|security test)\b', re.IGNORECASE)
    data = [c for c in data if not skip.search(c.get('name', ''))]

    # Find duplicates (same name+city+state)
    by_key = defaultdict(list)
    for c in data:
        by_key[(c['name'], c.get('city', ''), c['state'])].append(c)

    dupe_ids = set()
    for k, entries in by_key.items():
        if len(entries) > 1:
            for e in entries:
                dupe_ids.add(e['course_id'])

    print(f"Total courses: {len(data)}")
    print(f"Courses needing enrichment: {len(dupe_ids)}")

    # Try next 7 days to maximize hit rate
    today = datetime.now()
    search_dates = [(today + timedelta(days=d)).strftime("%Y-%m-%d") for d in range(1, 8)]
    print(f"Using dates: {search_dates[0]} through {search_dates[-1]}")

    # Enrich duplicate courses
    enriched = 0
    for i, c in enumerate(data):
        if c['course_id'] not in dupe_ids:
            continue

        course_name = get_course_name(c['course_id'], search_dates)
        if course_name and course_name.lower() != c['name'].lower():
            c['name'] = f"{c['name']} - {course_name}"
            enriched += 1

        if (enriched % 20 == 0 and enriched > 0):
            print(f"  Enriched {enriched} so far...")

        time.sleep(0.3)

    print(f"\nEnriched {enriched} course names")

    # Write output
    data.sort(key=lambda c: (c.get('state') or 'ZZ', c.get('city') or '', c.get('name') or ''))

    with open("courses_chronogolf.py", "w") as f:
        f.write("CHRONOGOLF_COURSES = [\n")
        for c in data:
            city = (c.get('city') or '').replace('"', '\\"')
            name = (c.get('name') or '').replace('"', '\\"')
            f.write(f'{{"course_id": "{c["course_id"]}", "name": "{name}", "booking_slug": "{c["booking_slug"]}", "state": "{c["state"]}", "city": "{city}"}},\n')
        f.write("]\n")

    print(f"Wrote courses_chronogolf.py with {len(data)} courses")


if __name__ == "__main__":
    main()
