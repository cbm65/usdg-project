#!/usr/bin/env python3
"""Quick test of known working MemberSports course"""

import requests
from datetime import datetime, timedelta

API_BASE = "https://api.membersports.com/api/v1"
API_KEY = "A9814038-9E19-4683-B171-5A06B39147FC"

# Kennedy Golf Course - known working
CLUB_ID = 3629
COURSE_ID = 20573
DATE = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')

headers = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "x-api-key": API_KEY,
    "Referer": "https://app.membersports.com/",
}

print(f"Testing Kennedy Golf Course (club={CLUB_ID}, course={COURSE_ID})")
print(f"Date: {DATE}")
print()

# Test 1: Get courses for club
print("1. Getting courses for club...")
resp = requests.get(f"{API_BASE}/golfclubs/{CLUB_ID}/coursesslim", headers=headers, timeout=10)
print(f"   Status: {resp.status_code}")
if resp.status_code == 200:
    courses = resp.json()
    print(f"   Found {len(courses)} courses:")
    for c in courses:
        print(f"     - [{c.get('golfCourseId')}] {c.get('name')}")
else:
    print(f"   Error: {resp.text[:200]}")

print()

# Test 2: Get tee times
print("2. Getting tee times...")
payload = {
    "configurationTypeId": 1,
    "date": DATE,
    "golfClubGroupId": 1,
    "golfClubId": CLUB_ID,
    "golfCourseId": COURSE_ID,
    "groupSheetTypeId": 0
}
resp = requests.post(f"{API_BASE}/golfclubs/onlineBookingTeeTimes", json=payload, headers=headers, timeout=10)
print(f"   Status: {resp.status_code}")
if resp.status_code == 200:
    times = resp.json()
    if isinstance(times, list):
        print(f"   Found {len(times)} time slots")
        if times:
            print(f"   First slot: {times[0]}")
    else:
        print(f"   Response: {times}")
else:
    print(f"   Error: {resp.text[:300]}")
