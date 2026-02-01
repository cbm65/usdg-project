#!/usr/bin/env python3
"""Inspect full MemberSports tee time response"""

import requests
import json
from datetime import datetime, timedelta

API_BASE = "https://api.membersports.com/api/v1"
API_KEY = "A9814038-9E19-4683-B171-5A06B39147FC"

CLUB_ID = 3629
COURSE_ID = 20573
DATE = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')

headers = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "x-api-key": API_KEY,
    "Referer": "https://app.membersports.com/",
}

payload = {
    "configurationTypeId": 1,
    "date": DATE,
    "golfClubGroupId": 1,
    "golfClubId": CLUB_ID,
    "golfCourseId": COURSE_ID,
    "groupSheetTypeId": 0
}

resp = requests.post(f"{API_BASE}/golfclubs/onlineBookingTeeTimes", json=payload, headers=headers, timeout=10)
times = resp.json()

print(f"Total slots: {len(times)}")
print()

# Show first few slots with details
print("First 5 slots:")
for i, slot in enumerate(times[:5]):
    print(f"\nSlot {i}: {json.dumps(slot, indent=2)}")

# Check if any slots have non-empty items
non_empty = [s for s in times if s.get('items')]
print(f"\n\nSlots with non-empty items: {len(non_empty)}")
if non_empty:
    print("First non-empty slot:")
    print(json.dumps(non_empty[0], indent=2))
