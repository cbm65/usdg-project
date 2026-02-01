#!/usr/bin/env python3
"""
TeeItUp/Kenna Course Scanner
Discovers courses by scanning facility IDs on the Kenna tee-times API.

Usage:
    python teeitup_scraper.py --start 3500 --end 3600
    python teeitup_scraper.py --start 3500 --end 3600 --state CO
"""

import requests
import json
import time
import argparse
import os
from datetime import datetime, timedelta

API_BASE = "https://phx-api-be-east-1b.kenna.io"


def get_headers():
    return {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Origin": "https://book.teeitup.golf",
        "Referer": "https://book.teeitup.golf/",
    }


def get_tee_times(facility_id, date):
    """Fetch tee times for a facility."""
    url = f"{API_BASE}/v2/tee-times?date={date}&facilityIds={facility_id}"
    try:
        resp = requests.get(url, headers=get_headers(), timeout=10)
        if resp.status_code != 200:
            return None
        data = resp.json()
        if isinstance(data, list) and len(data) > 0:
            return data[0]
        return None
    except Exception as e:
        print(f"Request error: {e}")
        return None


def get_facility_info(facility_id):
    """Try to get facility metadata."""
    url = f"{API_BASE}/facilities?facilityIds[]={facility_id}"
    try:
        resp = requests.get(url, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                return data[0]
        return None
    except Exception:
        return None


def scan_facility_range(start_id, end_id, state=None):
    """Scan a range of facility IDs to discover courses."""
    date = (datetime.now() + timedelta(days=10)).strftime('%Y-%m-%d')

    print(f"Scanning facility IDs {start_id} to {end_id}")
    print(f"Using date: {date}")
    print(f"State filter: {state or 'None (all states)'}")
    print()

    discovered = []
    skipped = []

    for fid in range(start_id, end_id + 1):
        print(f"[{fid}] Checking...", end=" ")

        # First try facility info (cheaper call, gives us name/location)
        info = get_facility_info(fid)

        if not info:
            print("No facility found")
            time.sleep(0.2)
            continue

        name = info.get("name", "Unknown")
        region = info.get("region", "??")
        country = info.get("country", "??")
        address = info.get("address", "")
        locality = info.get("locality", "")
        is_sim = info.get("isSimulator", False)

        # Skip simulators
        if is_sim:
            print(f"Skipping {name} (simulator)")
            skipped.append(f"{name} (id={fid}) [simulator]")
            time.sleep(0.2)
            continue

        # State filter
        if state and region != state:
            print(f"{name} ({region}) - skipping (wrong state)")
            skipped.append(f"{name} (id={fid}, {region}) [wrong state]")
            time.sleep(0.2)
            continue

        # Now check for tee times
        result = get_tee_times(fid, date)

        if not result:
            print(f"{name} ({locality}, {region}) - no tee times")
            skipped.append(f"{name} (id={fid}, {region}) [no tee times]")
            time.sleep(0.2)
            continue

        course_id = result.get("courseId", "")
        tee_times = result.get("teetimes", [])
        total = result.get("totalAvailableTeetimes", 0)

        if total == 0:
            print(f"{name} ({locality}, {region}) - no tee times")
            skipped.append(f"{name} (id={fid}, {region}) [no tee times]")
            time.sleep(0.2)
            continue

        # Get price from first tee time
        price = ""
        if tee_times:
            rates = tee_times[0].get("rates", [])
            for rate in rates:
                if rate.get("holes") == 18:
                    cents = rate.get("greenFeeCart", 0)
                    promo = rate.get("promotion", {})
                    promo_cents = promo.get("greenFeeCart", cents) if promo else cents
                    price = f"${promo_cents / 100:.0f}"
                    break

        print(f"✓ {name} ({locality}, {region}) - {total} tee times {price}")

        discovered.append({
            "facility_id": fid,
            "course_id": course_id,
            "name": name,
            "locality": locality,
            "region": region,
            "country": country,
            "address": address,
            "tee_time_count": total,
        })

        time.sleep(0.2)

    return discovered, skipped


def main():
    parser = argparse.ArgumentParser(description='Scan TeeItUp/Kenna for golf courses')
    parser.add_argument('--start', type=int, required=True, help='Starting facility ID')
    parser.add_argument('--end', type=int, required=True, help='Ending facility ID')
    parser.add_argument('--state', type=str, help='Only include courses in this state (e.g., CO)')
    args = parser.parse_args()

    discovered, skipped = scan_facility_range(args.start, args.end, args.state)

    print(f"\n{'='*60}")
    print(f"DISCOVERED {len(discovered)} COURSES WITH TEE TIMES")
    print(f"{'='*60}\n")

    if skipped:
        print(f"Skipped {len(skipped)} courses:")
        for s in skipped[:10]:
            print(f"  - {s}")
        if len(skipped) > 10:
            print(f"  ... and {len(skipped)-10} more")
        print()

    print("# Add these to courses_teeitup.py:\n")
    for c in discovered:
        print(f'    {{"facility_id": {c["facility_id"]}, "course_id": "{c["course_id"]}", "name": "{c["name"]}", "state": "{c["region"]}"}},')

    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(script_dir, 'teeitup_courses_output.json')
    with open(output_file, 'w') as f:
        json.dump(discovered, f, indent=2)
    print(f"\nSaved to {output_file}")


if __name__ == '__main__':
    main()
