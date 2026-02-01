#!/usr/bin/env python3
"""Debug: see what MemberSports actually returns"""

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

# Test a "private" course from the scan AND a known working course
test_cases = [
    {"name": "Anchorage (marked private)", "club_id": 2010, "course_id": 2587},
    {"name": "City Park (known working)", "club_id": 3660, "course_id": 4711},
]

DATE = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
print(f"Testing date: {DATE}\n")

for test in test_cases:
    print(f"=== {test['name']} ===")
    print(f"club_id={test['club_id']}, course_id={test['course_id']}")
    
    payload = {
        "configurationTypeId": 0,
        "date": DATE,
        "golfClubGroupId": 1,
        "golfClubId": test['club_id'],
        "golfCourseId": test['course_id'],
        "groupSheetTypeId": 0
    }
    
    resp = requests.post(f"{API_BASE}/golfclubs/onlineBookingTeeTimes", json=payload, headers=headers, timeout=10)
    print(f"Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"Error: {resp.text[:200]}")
        continue
    
    times = resp.json()
    print(f"Total slots: {len(times)}")
    
    # Find slots with items
    slots_with_items = [s for s in times if s.get('items')]
    print(f"Slots with items: {len(slots_with_items)}")
    
    if slots_with_items:
        # Look at first slot with items
        slot = slots_with_items[0]
        print(f"\nFirst slot with items (teeTime={slot['teeTime']}):")
        print(f"Number of items: {len(slot['items'])}")
        
        for item in slot['items'][:3]:
            print(f"\n  Item: {item.get('name')}")
            print(f"    golfCourseId: {item.get('golfCourseId')}")
            print(f"    golfClubId: {item.get('golfClubId')}")
            print(f"    availableCount: {item.get('availableCount')}")
            print(f"    playerCount: {item.get('playerCount')}")
            print(f"    bookingNotAllowed: {item.get('bookingNotAllowed')}")
            print(f"    price: {item.get('price')}")
        
        # Check if our course_id appears in items
        our_course_items = [i for i in slot['items'] if i.get('golfCourseId') == test['course_id']]
        print(f"\n  Items matching our course_id ({test['course_id']}): {len(our_course_items)}")
        if our_course_items:
            item = our_course_items[0]
            print(f"    availableCount: {item.get('availableCount')}")
    
    print()
