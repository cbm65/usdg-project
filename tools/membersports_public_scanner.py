#!/usr/bin/env python3
"""
MemberSports Public Course Scanner
Only discovers courses with actual public booking availability (availableCount > 0)

Usage:
    python membersports_public_scanner.py --start 2000 --end 2100
    python membersports_public_scanner.py --start 3600 --end 3700 --state CO
"""

import requests
import re
import json
import time
import argparse
import os
from datetime import datetime, timedelta

# MemberSports config
API_BASE = "https://api.membersports.com/api/v1"
NGSW_URL = "https://app.membersports.com/ngsw.json"
APP_BASE_URL = "https://app.membersports.com"

# Mutable API key
_api_key = "A9814038-9E19-4683-B171-5A06B39147FC"
_last_refresh = 0


def get_headers():
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "x-api-key": _api_key,
        "Referer": "https://app.membersports.com/",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    }


def refresh_api_key():
    """Fetch new API key from MemberSports frontend. Blocks until successful."""
    global _api_key, _last_refresh

    if time.time() - _last_refresh < 30:
        return

    while True:
        try:
            resp = requests.get(NGSW_URL, timeout=10)
            ngsw = resp.json()

            main_js = None
            for group in ngsw.get("assetGroups", []):
                for url in group.get("urls", []):
                    if url.startswith("/main-"):
                        main_js = url
                        break
                if main_js:
                    break

            if not main_js:
                print("Could not find main.js in ngsw.json, retrying in 30s...")
                time.sleep(30)
                continue

            js_resp = requests.get(f"{APP_BASE_URL}{main_js}", timeout=10)
            matches = re.findall(
                r'[A-F0-9]{8}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{12}',
                js_resp.text, re.IGNORECASE
            )

            for match in matches:
                if match.replace('-', '').replace('0', '') == '':
                    continue
                if match.lower().startswith('00000000'):
                    continue
                _api_key = match
                _last_refresh = time.time()
                print(f"API key refreshed: {_api_key}")
                return

            print("No valid API key found in main.js, retrying in 30s...")
            time.sleep(30)

        except Exception as e:
            print(f"Error refreshing API key: {e}, retrying in 30s...")
            time.sleep(30)


def api_get(url):
    """GET request with automatic auth retry."""
    while True:
        try:
            resp = requests.get(url, headers=get_headers(), timeout=10)
            if resp.status_code in (401, 403):
                print(f"Auth failed, refreshing...")
                refresh_api_key()
                continue
            return resp
        except Exception as e:
            print(f"Request error: {e}")
            return None


def api_post(url, payload):
    """POST request with automatic auth retry."""
    while True:
        try:
            resp = requests.post(url, json=payload, headers=get_headers(), timeout=10)
            if resp.status_code in (401, 403):
                print(f"Auth failed, refreshing...")
                refresh_api_key()
                continue
            return resp
        except Exception as e:
            print(f"Request error: {e}")
            return None


def get_club_courses(club_id):
    """Get courses for a club using /coursesslim endpoint."""
    resp = api_get(f"{API_BASE}/golfclubs/{club_id}/coursesslim")
    if resp is None or resp.status_code != 200:
        return None
    return resp.json()


def get_tee_times(club_id, course_id, date, config_type=0, group_id=1):
    """Fetch tee times to validate a course works."""
    resp = api_post(f"{API_BASE}/golfclubs/onlineBookingTeeTimes", {
        "configurationTypeId": config_type,
        "date": date,
        "golfClubGroupId": group_id,
        "golfClubId": club_id,
        "golfCourseId": course_id,
        "groupSheetTypeId": 0
    })
    if resp is None or resp.status_code != 200:
        return None
    data = resp.json()
    if isinstance(data, list) and len(data) > 0:
        return data
    return None


def validate_public_course(club_id, course_id, course_name, date):
    """
    Validate a course has PUBLIC booking availability.
    Returns info only if at least one time slot has availableCount > 0.
    """
    for config_type in [0, 1]:
        for group_id in [1, 0]:
            times = get_tee_times(club_id, course_id, date, config_type, group_id)
            if not times:
                continue
            
            # Look for items with ACTUAL availability (availableCount > 0)
            public_times = 0
            sample_name = course_name
            
            for slot in times:
                for item in slot.get("items", []):
                    if item.get("golfCourseId") == course_id:
                        available = item.get("availableCount", 0)
                        if available > 0:
                            public_times += 1
                            sample_name = item.get("name", course_name)
            
            if public_times > 0:
                return {
                    "config_type": config_type,
                    "group_id": group_id,
                    "public_times": public_times,
                    "sample_name": sample_name
                }
    
    return None


def scan_club_range(start_id, end_id, state=None):
    """Scan a range of club IDs to discover PUBLIC courses."""
    # Use multiple dates to increase chance of finding availability
    dates = [
        (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d'),
        (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d'),
        (datetime.now() + timedelta(days=10)).strftime('%Y-%m-%d'),
    ]

    print(f"Scanning club IDs {start_id} to {end_id}")
    print(f"Testing dates: {dates}")
    print(f"State tag: {state or 'None (manual tagging needed)'}")
    print()
    print("NOTE: Only courses with availableCount > 0 (actual public booking) will be included")
    print()

    print("Refreshing API key...")
    refresh_api_key()
    print()

    discovered = []
    private_skipped = []
    no_courses = []

    for club_id in range(start_id, end_id + 1):
        print(f"[{club_id}] Checking...", end=" ")

        courses = get_club_courses(club_id)

        if not courses:
            print("No courses found")
            no_courses.append(club_id)
            continue

        print(f"Found {len(courses)} course(s)")

        for course in courses:
            course_id = course.get("golfCourseId")
            course_name = course.get("name", "Unknown")

            print(f"    [{course_id}] {course_name}...", end=" ")

            # Try multiple dates
            validation = None
            for date in dates:
                validation = validate_public_course(club_id, course_id, course_name, date)
                if validation:
                    break

            if validation:
                print(f"✓ PUBLIC (config={validation['config_type']}, group={validation['group_id']}, public_times={validation['public_times']})")
                discovered.append({
                    "club_id": club_id,
                    "course_id": course_id,
                    "name": validation["sample_name"],
                    "config_type": validation["config_type"],
                    "group_id": validation["group_id"],
                    "state": state or "XX"
                })
            else:
                print("✗ (private/no public times)")
                private_skipped.append(f"{course_name} (club={club_id}, course={course_id})")

        time.sleep(0.3)

    return discovered, private_skipped, no_courses


def main():
    parser = argparse.ArgumentParser(description='Scan MemberSports for PUBLIC golf courses')
    parser.add_argument('--start', type=int, required=True, help='Starting club ID')
    parser.add_argument('--end', type=int, required=True, help='Ending club ID')
    parser.add_argument('--state', type=str, help='State abbreviation to tag courses (e.g., CO)')
    args = parser.parse_args()

    discovered, private_skipped, no_courses = scan_club_range(args.start, args.end, args.state)

    print(f"\n{'='*60}")
    print(f"DISCOVERED {len(discovered)} PUBLIC COURSES")
    print(f"{'='*60}\n")

    print(f"Skipped {len(private_skipped)} private/unavailable courses")
    print(f"Skipped {len(no_courses)} club IDs with no courses")
    print()

    if private_skipped:
        print("Private/unavailable courses (first 10):")
        for s in private_skipped[:10]:
            print(f"  - {s}")
        if len(private_skipped) > 10:
            print(f"  ... and {len(private_skipped)-10} more")
        print()

    print("# Add these PUBLIC courses to courses_membersports.py:\n")
    for c in discovered:
        print(f'    {{"club_id": {c["club_id"]}, "course_id": {c["course_id"]}, "name": "{c["name"]}", "config_type": {c["config_type"]}, "group_id": {c["group_id"]}, "state": "{c["state"]}"}},')

    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(script_dir, 'membersports_public_courses.json')
    with open(output_file, 'w') as f:
        json.dump(discovered, f, indent=2)
    print(f"\nSaved to {output_file}")


if __name__ == '__main__':
    main()
