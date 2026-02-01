#!/usr/bin/env python3
"""Test various MemberSports courses to understand what works"""

import requests
import json
from datetime import datetime, timedelta

API_BASE = "https://api.membersports.com/api/v1"
API_KEY = "A9814038-9E19-4683-B171-5A06B39147FC"

headers = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "x-api-key": API_KEY,
    "Referer": "https://app.membersports.com/",
}

# Test several courses from different regions
test_courses = [
    {"club_id": 10042, "name": "Bald Head Island (NC)"},
    {"club_id": 10119, "name": "Croatan (NC) - Ocean/Pines"},
    {"club_id": 10329, "name": "Pinehurst (NC)"},
    {"club_id": 9800, "name": "Random MS course"},
    {"club_id": 5000, "name": "Random lower ID"},
    {"club_id": 2000, "name": "Random early ID"},
]

DATE = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
print(f"Testing date: {DATE}\n")

for test in test_courses:
    club_id = test["club_id"]
    print(f"=== {test['name']} (club {club_id}) ===")
    
    # Get courses
    resp = requests.get(f"{API_BASE}/golfclubs/{club_id}/coursesslim", headers=headers, timeout=10)
    if resp.status_code != 200:
        print(f"  Failed to get courses: {resp.status_code}")
        continue
    
    courses = resp.json()
    if not courses:
        print(f"  No courses found")
        continue
    
    print(f"  Courses: {[c.get('name') for c in courses]}")
    
    # Try to get tee times for first course
    course = courses[0]
    course_id = course.get("golfCourseId")
    
    # Try all config/group combinations
    found_times = False
    for config_type in [0, 1, 2]:
        for group_id in [0, 1, 2]:
            payload = {
                "configurationTypeId": config_type,
                "date": DATE,
                "golfClubGroupId": group_id,
                "golfClubId": club_id,
                "golfCourseId": course_id,
                "groupSheetTypeId": 0
            }
            resp = requests.post(f"{API_BASE}/golfclubs/onlineBookingTeeTimes", json=payload, headers=headers, timeout=10)
            if resp.status_code == 200:
                times = resp.json()
                if times:
                    has_items = any(slot.get("items") for slot in times)
                    if has_items:
                        print(f"  ✓ Found times! config={config_type}, group={group_id}, slots={len(times)}")
                        found_times = True
                        break
        if found_times:
            break
    
    if not found_times:
        print(f"  ✗ No tee times with any config/group combo")
    
    print()
