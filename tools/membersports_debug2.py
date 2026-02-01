#!/usr/bin/env python3
"""Debug: check ALL slots for a course"""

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

test_cases = [
    {"name": "Anchorage", "club_id": 2010, "course_id": 2587},
    {"name": "City Park", "club_id": 3660, "course_id": 4711},
]

DATE = (datetime.now() + timedelta(days=5)).strftime('%Y-%m-%d')
print(f"Testing date: {DATE}\n")

for test in test_cases:
    print(f"=== {test['name']} ===")
    
    payload = {
        "configurationTypeId": 0,
        "date": DATE,
        "golfClubGroupId": 1,
        "golfClubId": test['club_id'],
        "golfCourseId": test['course_id'],
        "groupSheetTypeId": 0
    }
    
    resp = requests.post(f"{API_BASE}/golfclubs/onlineBookingTeeTimes", json=payload, headers=headers, timeout=10)
    if resp.status_code != 200:
        print(f"Error: {resp.status_code}")
        continue
    
    times = resp.json()
    
    # Count ALL course appearances across ALL slots
    course_counts = {}
    bookable_counts = {}
    
    for slot in times:
        for item in slot.get("items", []):
            cid = item.get("golfCourseId")
            name = item.get("name", "Unknown")
            key = f"{cid}: {name}"
            
            course_counts[key] = course_counts.get(key, 0) + 1
            
            # Count bookable times (availableCount > 0 OR bookingNotAllowed is False)
            if item.get("availableCount", 0) > 0 or not item.get("bookingNotAllowed", True):
                bookable_counts[key] = bookable_counts.get(key, 0) + 1
    
    print(f"Total slots: {len(times)}")
    print(f"\nAll courses appearing in response:")
    for key, count in sorted(course_counts.items(), key=lambda x: -x[1]):
        bookable = bookable_counts.get(key, 0)
        print(f"  {key}: {count} slots ({bookable} bookable)")
    
    # Check our target
    target_key = [k for k in course_counts if k.startswith(f"{test['course_id']}:")]
    if target_key:
        print(f"\n✓ Our course ({test['course_id']}) FOUND!")
    else:
        print(f"\n✗ Our course ({test['course_id']}) NOT in response")
    
    print()
