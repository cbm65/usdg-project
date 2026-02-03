#!/usr/bin/env python3
"""
GolfNow Course Scanner v2
Discovers ALL GolfNow courses via two methods:
  1. Sequential facility ID enumeration (primary - catches everything)
  2. Improved geo search with pagination (fallback/supplement)

Usage:
  python golfnow_scanner.py                  # Enumerate IDs 1-25000
  python golfnow_scanner.py --start 5000     # Resume from ID 5000
  python golfnow_scanner.py --geo            # Run geo search instead
  python golfnow_scanner.py --geo --dates 5  # Geo search with 5 Saturday dates
"""

import httpx
import json
import re
import time
import argparse
from datetime import datetime, timedelta
from pathlib import Path

BASE_URL = "https://www.golfnow.com"
API_URL = "https://www.golfnow.com/api/tee-times/tee-time-results"
CHECKPOINT_FILE = "golfnow_checkpoint.json"
OUTPUT_FILE = "golfnow_courses.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "DC",
}

def get_token():
    """Fetch CSRF token from GolfNow."""
    try:
        resp = httpx.get(f"{BASE_URL}/tee-times/search", headers=HEADERS, timeout=15.0, follow_redirects=True)
        match = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', resp.text)
        if match:
            return match.group(1)
    except Exception as e:
        print(f"Error getting token: {e}")
    return None


# ─── Method 1: Facility page enumeration ───

def scan_facility(client, facility_id):
    """Hit a facility page and extract course info from HTML."""
    url = f"{BASE_URL}/tee-times/facility/{facility_id}/search"
    try:
        resp = client.get(url, timeout=12.0, follow_redirects=True)
        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            return "retry"

        html = resp.text

        # Get title — used for both name and not-found detection
        title = ""
        m = re.search(r'property="og:title"\s+content="([^"]+)"', html)
        if m:
            title = m.group(1).strip()
        if not title:
            m = re.search(r'<title[^>]*>([^<]+)</title>', html)
            if m:
                title = m.group(1).strip()

        # Filter out not-found and error pages (return 200 but aren't real)
        if not title or title in ("Page Not Found", "Error"):
            return None

        # Title format: "Course Name Tee Times - City ST"
        name, city, state = title, "", ""
        m = re.match(r'(.+?)\s+Tee Times\s*-\s*(.+?)\s+([A-Z]{2})$', title)
        if m:
            name = m.group(1).strip()
            city = m.group(2).strip()
            state = m.group(3)
        else:
            # Fallback: "Name - City ST" without "Tee Times"
            name = title.replace(" Tee Times", "").strip()
            m2 = re.match(r'(.+?)\s+-\s+(.+?)\s+([A-Z]{2})$', name)
            if m2:
                name = m2.group(1).strip()
                city = m2.group(2).strip()
                state = m2.group(3)

        # Extract the canonical facility ID (in case of redirect)
        actual_id = facility_id
        m = re.search(r'/facility/(\d+)-', str(resp.url))
        if m:
            actual_id = int(m.group(1))

        return {
            "facility_id": actual_id,
            "name": name,
            "city": city,
            "state": state,
        }

    except httpx.TimeoutException:
        return "retry"
    except Exception as e:
        print(f"  Error on ID {facility_id}: {e}")
        return "retry"


def load_checkpoint():
    """Load checkpoint from previous run."""
    if Path(CHECKPOINT_FILE).exists():
        with open(CHECKPOINT_FILE) as f:
            return json.load(f)
    return {"last_id": 0, "courses": {}}


def save_checkpoint(last_id, courses):
    """Save progress."""
    with open(CHECKPOINT_FILE, "w") as f:
        json.dump({"last_id": last_id, "courses": courses}, f)


def run_enumeration(start_id=1, max_id=25000):
    """Enumerate facility IDs to discover all courses."""
    checkpoint = load_checkpoint()
    courses = checkpoint.get("courses", {})
    if start_id <= 1 and checkpoint.get("last_id", 0) > 0:
        start_id = checkpoint["last_id"] + 1
        print(f"Resuming from ID {start_id} ({len(courses)} courses found so far)")

    consecutive_misses = 0
    batch_found = 0

    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=12.0) as client:
        for fid in range(start_id, max_id + 1):
            result = scan_facility(client, fid)

            if result == "retry":
                # Retry once after a pause
                time.sleep(3)
                result = scan_facility(client, fid)
                if result == "retry":
                    print(f"  Skipping ID {fid} after retry failure")
                    result = None

            if result and result != "retry":
                key = str(result["facility_id"])
                if key not in courses:
                    courses[key] = result
                    batch_found += 1
                    consecutive_misses = 0
                    if batch_found % 10 == 0:
                        print(f"  [{fid}/{max_id}] Found {batch_found} new ({len(courses)} total): {result['name']} ({result['city']}, {result['state']})")
                else:
                    consecutive_misses = 0
            else:
                consecutive_misses += 1

            # Progress every 500 IDs
            if fid % 500 == 0:
                us_count = sum(1 for c in courses.values() if c.get("state") in US_STATES)
                print(f"  Progress: ID {fid}/{max_id} | {len(courses)} courses ({us_count} US) | {consecutive_misses} consecutive misses")
                save_checkpoint(fid, courses)

            # Rate limit
            if result and result != "retry":
                time.sleep(0.5)
            else:
                time.sleep(0.2)

    save_checkpoint(max_id, courses)
    return courses


# ─── Method 2: Improved geo search ───

# Dense US grid (~every 75 miles)
US_GRID = []
for lat in range(25, 50):  # 25°N to 49°N
    for lon in range(-125, -67):  # 125°W to 67°W
        US_GRID.append((lat, lon))
# Add Hawaii and Alaska
US_GRID.extend([(21.3, -157.8), (20.8, -156.3), (19.7, -155.1)])  # Hawaii
US_GRID.extend([(61.2, -149.9), (64.8, -147.7), (58.3, -134.4)])  # Alaska


def get_next_saturdays(count=1):
    """Get the next N Saturday dates."""
    today = datetime.now()
    days_until_sat = (5 - today.weekday()) % 7
    if days_until_sat == 0:
        days_until_sat = 7
    dates = []
    for i in range(count):
        sat = today + timedelta(days=days_until_sat + 7 * i)
        dates.append(sat.strftime("%b %d %Y"))
    return dates


def search_area(client, token, lat, lon, date, page=0, radius=75):
    """Search for courses in a geographic area."""
    payload = {
        "Latitude": str(lat),
        "Longitude": str(lon),
        "Radius": str(radius),
        "Date": date,
        "Players": "2",
        "Holes": "3",
        "TimePeriod": 3,
        "RateType": "all",
        "TimeMin": "10",
        "TimeMax": "42",
        "PriceMin": "0",
        "PriceMax": "10000",
        "PageSize": 100,
        "PageNumber": page,
        "SearchType": "GeoLocation",
        "SortBy": "Facilities.Distance",
        "View": "Course",
        "BestDealsOnly": False,
        "FacilityType": 0,
    }

    headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "Accept": "application/json",
        "__requestverificationtoken": token,
        "X-Requested-With": "XMLHttpRequest",
        "Origin": BASE_URL,
        "Referer": f"{BASE_URL}/tee-times/search",
    }

    try:
        resp = client.post(API_URL, json=payload, headers=headers, timeout=20.0)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        print(f"  Error searching ({lat}, {lon}): {e}")
    return None


def extract_facilities(data):
    """Extract facility info from API response."""
    if not isinstance(data, dict):
        return []
    tt_results = data.get("ttResults", {})
    if not isinstance(tt_results, dict):
        return []
    return tt_results.get("facilities", [])


def run_geo_search(num_dates=1):
    """Run geographic search with pagination and multiple dates."""
    token = get_token()
    if not token:
        print("Failed to get token!")
        return {}

    print(f"Got token: {token[:30]}...")
    dates = get_next_saturdays(num_dates)
    print(f"Searching dates: {dates}")

    all_facilities = {}
    searched = 0

    with httpx.Client(headers=HEADERS, follow_redirects=True) as client:
        for date in dates:
            for i, (lat, lon) in enumerate(US_GRID):
                searched += 1

                # Refresh token every 50 searches
                if searched % 50 == 0:
                    new_token = get_token()
                    if new_token:
                        token = new_token

                page = 0
                page_new = 0
                while True:
                    data = search_area(client, token, lat, lon, date, page=page)
                    if not data:
                        break

                    facilities = extract_facilities(data)
                    if not facilities:
                        break

                    for fac in facilities:
                        if not isinstance(fac, dict):
                            continue
                        fac_id = fac.get("facilityId") or fac.get("FacilityId") or fac.get("id")
                        if fac_id and str(fac_id) not in all_facilities:
                            state = fac.get("address", {}).get("stateProvinceCode", "")
                            all_facilities[str(fac_id)] = {
                                "facility_id": fac_id,
                                "name": fac.get("name", ""),
                                "city": fac.get("address", {}).get("city", ""),
                                "state": state,
                            }
                            page_new += 1

                    # Paginate if we got a full page
                    if len(facilities) < 100:
                        break
                    page += 1
                    if page > 10:
                        break
                    time.sleep(0.3)

                if searched % 100 == 0:
                    us_count = sum(1 for f in all_facilities.values() if f.get("state") in US_STATES)
                    print(f"  [{searched}/{len(US_GRID) * len(dates)}] {len(all_facilities)} facilities ({us_count} US)")

                time.sleep(0.3)

    return all_facilities


# ─── Output ───

def save_results(courses):
    """Save results as JSON and generate Python file."""
    course_list = list(courses.values())
    us_courses = [c for c in course_list if c.get("state") in US_STATES]

    # Save full JSON
    with open(OUTPUT_FILE, "w") as f:
        json.dump(us_courses, f, indent=2)
    print(f"\nSaved {len(us_courses)} US courses to {OUTPUT_FILE}")

    # Generate Python file
    us_courses.sort(key=lambda c: (c.get("state", ""), c.get("city", ""), c.get("name", "")))
    with open("courses_golfnow.py", "w") as f:
        f.write("GOLFNOW_COURSES = [\n")
        for c in us_courses:
            name = c["name"].replace("'", "\\'")
            city = c.get("city", "").replace("'", "\\'")
            state = c.get("state", "")
            f.write(f"    {{'facility_id': {c['facility_id']}, 'name': '{name}', 'state': '{state}', 'city': '{city}'}},\n")
        f.write("]\n")
    print(f"Generated courses_golfnow.py with {len(us_courses)} courses")

    # Stats
    from collections import Counter
    states = Counter(c.get("state") for c in us_courses)
    print(f"\nTop states:")
    for s, n in states.most_common(15):
        print(f"  {s}: {n}")


def main():
    parser = argparse.ArgumentParser(description="GolfNow Course Scanner v2")
    parser.add_argument("--geo", action="store_true", help="Use geo search instead of ID enumeration")
    parser.add_argument("--start", type=int, default=1, help="Start facility ID (for enumeration)")
    parser.add_argument("--max", type=int, default=25000, help="Max facility ID to scan")
    parser.add_argument("--dates", type=int, default=3, help="Number of Saturday dates for geo search")
    args = parser.parse_args()

    print("GolfNow Course Scanner v2")
    print("=" * 50)

    if args.geo:
        print(f"Mode: Geo search ({len(US_GRID)} grid points, {args.dates} dates)")
        courses = run_geo_search(num_dates=args.dates)
    else:
        print(f"Mode: Facility ID enumeration ({args.start} to {args.max})")
        courses = run_enumeration(start_id=args.start, max_id=args.max)

    save_results(courses)


if __name__ == "__main__":
    main()
