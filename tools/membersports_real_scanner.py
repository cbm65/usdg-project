#!/usr/bin/env python3
"""
MemberSports Real Course Scanner

A course is REAL if querying it returns tee times that include THAT course.
If a query returns a different system's tee sheet, it's just a directory entry.

Usage:
    python membersports_real_scanner.py --start 3600 --end 3700
"""

import requests
import json
import time
import argparse
import os
from datetime import datetime, timedelta

API_BASE = "https://api.membersports.com/api/v1"
API_KEY = "A9814038-9E19-4683-B171-5A06B39147FC"

def get_headers():
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "x-api-key": API_KEY,
        "Referer": "https://app.membersports.com/",
    }

def get_club_courses(club_id):
    resp = requests.get(f"{API_BASE}/golfclubs/{club_id}/coursesslim", headers=get_headers(), timeout=10)
    if resp.status_code != 200:
        return None
    return resp.json()

def get_tee_times(club_id, course_id, date):
    payload = {
        "configurationTypeId": 0,
        "date": date,
        "golfClubGroupId": 1,
        "golfClubId": club_id,
        "golfCourseId": course_id,
        "groupSheetTypeId": 0
    }
    resp = requests.post(f"{API_BASE}/golfclubs/onlineBookingTeeTimes", json=payload, headers=get_headers(), timeout=10)
    if resp.status_code != 200:
        return None
    return resp.json()

def course_in_response(course_id, times):
    """Check if our course_id appears anywhere in the tee time response."""
    for slot in times:
        for item in slot.get("items", []):
            if item.get("golfCourseId") == course_id:
                return item.get("name", "Unknown")
    return None

def scan_range(start_id, end_id, state=None):
    date = (datetime.now() + timedelta(days=5)).strftime('%Y-%m-%d')
    
    print(f"Scanning club IDs {start_id} to {end_id}")
    print(f"Date: {date}")
    print(f"Looking for courses that appear in their OWN response")
    print()
    
    discovered = []
    directory_only = []
    
    for club_id in range(start_id, end_id + 1):
        courses = get_club_courses(club_id)
        if not courses:
            print(f"[{club_id}] no courses")
            continue
        
        print(f"[{club_id}] {len(courses)} course(s):")
        
        for course in courses:
            course_id = course.get("golfCourseId")
            course_name = course.get("name", "Unknown")
            
            times = get_tee_times(club_id, course_id, date)
            if not times:
                print(f"    ✗ {course_name}")
                continue
            
            found_name = course_in_response(course_id, times)
            if found_name:
                print(f"    ✓ {course_name} --> REAL")
                discovered.append({
                    "club_id": club_id,
                    "course_id": course_id,
                    "name": found_name,
                    "config_type": 0,
                    "group_id": 1,
                    "state": state or "XX"
                })
            else:
                print(f"    ✗ {course_name}")
                directory_only.append(f"{course_name} ({club_id}/{course_id})")
            
            time.sleep(0.2)
        time.sleep(0.1)
    
    return discovered, directory_only

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--start', type=int, required=True)
    parser.add_argument('--end', type=int, required=True)
    parser.add_argument('--state', type=str)
    args = parser.parse_args()
    
    discovered, directory_only = scan_range(args.start, args.end, args.state)
    
    print(f"\n{'='*60}")
    print(f"FOUND {len(discovered)} REAL COURSES")
    print(f"Skipped {len(directory_only)} directory-only entries")
    print(f"{'='*60}\n")
    
    for c in discovered:
        print(f'    {{"club_id": {c["club_id"]}, "course_id": {c["course_id"]}, "name": "{c["name"]}", "config_type": {c["config_type"]}, "group_id": {c["group_id"]}, "state": "{c["state"]}"}},')
    
    # Save to file
    script_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(script_dir, 'membersports_real_courses.json'), 'w') as f:
        json.dump(discovered, f, indent=2)
    print(f"\nSaved to membersports_real_courses.json")

if __name__ == '__main__':
    main()
