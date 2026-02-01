#!/usr/bin/env python3
"""Test a non-Denver course with various API parameters"""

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

# Pick a well-known course from the scanner output
# Pinehurst - club 10329, has courses 12712-12721
TEST_CLUB = 10329
DATE = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')

print(f"Testing club {TEST_CLUB}")
print(f"Date: {DATE}")
print()

# Step 1: Get courses
print("1. Getting courses...")
resp = requests.get(f"{API_BASE}/golfclubs/{TEST_CLUB}/coursesslim", headers=headers, timeout=10)
print(f"   Status: {resp.status_code}")
courses = resp.json() if resp.status_code == 200 else []
print(f"   Found {len(courses)} courses")
for c in courses[:3]:
    print(f"     - [{c.get('golfCourseId')}] {c.get('name')}")
if len(courses) > 3:
    print(f"     ... and {len(courses)-3} more")
print()

if not courses:
    print("No courses found, exiting")
    exit()

# Use first course
course = courses[0]
course_id = course.get('golfCourseId')
course_name = course.get('name')

print(f"2. Testing tee times for [{course_id}] {course_name}")
print()

# Try different parameter combinations
for config_type in [0, 1, 2]:
    for group_id in [0, 1, 2]:
        for group_sheet_type in [0, 1]:
            payload = {
                "configurationTypeId": config_type,
                "date": DATE,
                "golfClubGroupId": group_id,
                "golfClubId": TEST_CLUB,
                "golfCourseId": course_id,
                "groupSheetTypeId": group_sheet_type
            }
            
            resp = requests.post(
                f"{API_BASE}/golfclubs/onlineBookingTeeTimes",
                json=payload, headers=headers, timeout=10
            )
            
            if resp.status_code == 200:
                times = resp.json()
                if times and isinstance(times, list):
                    has_items = any(s.get('items') for s in times)
                    if has_items:
                        print(f"   ✓ config={config_type}, group={group_id}, sheet={group_sheet_type}: {len(times)} slots WITH items!")
                    elif len(times) > 0:
                        print(f"   ~ config={config_type}, group={group_id}, sheet={group_sheet_type}: {len(times)} slots (empty items)")

print()
print("3. Checking other API endpoints...")

# Try getting club details
resp = requests.get(f"{API_BASE}/golfclubs/{TEST_CLUB}", headers=headers, timeout=10)
if resp.status_code == 200:
    club = resp.json()
    print(f"   Club name: {club.get('name')}")
    print(f"   Online booking enabled: {club.get('allowOnlineBooking')}")
    print(f"   Group ID: {club.get('golfClubGroupId')}")
    print(f"   Full response: {json.dumps(club, indent=2)[:1000]}")
