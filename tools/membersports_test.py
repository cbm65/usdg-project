#!/usr/bin/env python3
"""Quick test of MemberSports API with known course"""

import requests
from datetime import datetime, timedelta

# Known working course: Kennedy Golf Course
CLUB_ID = 3629
COURSE_ID = 20573
DATE = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')

API_BASE = "https://app.membersports.com/api/v1"

# Try without API key first
print("Test 1: No API key")
resp = requests.get(
    f"{API_BASE}/club/{CLUB_ID}/course",
    headers={"Accept": "application/json"},
    timeout=10
)
print(f"  Status: {resp.status_code}")
print(f"  Response: {resp.text[:200] if resp.text else 'empty'}")

# Try fetching the frontend to find API key
print("\nTest 2: Fetching frontend for API key...")
resp = requests.get("https://app.membersports.com/tee-times", timeout=10)
print(f"  Status: {resp.status_code}")

# Look for API key patterns
import re
# Common patterns for API keys in JS
patterns = [
    r'x-api-key["\s:]+["\']([^"\']+)["\']',
    r'apiKey["\s:]+["\']([^"\']+)["\']',
    r'API_KEY["\s:]+["\']([^"\']+)["\']',
]

api_key = None
for pattern in patterns:
    matches = re.findall(pattern, resp.text, re.IGNORECASE)
    if matches:
        print(f"  Found with pattern {pattern}: {matches[0][:20]}...")
        api_key = matches[0]
        break

if not api_key:
    # Try finding any long alphanumeric string that looks like a key
    matches = re.findall(r'["\']([a-zA-Z0-9]{30,50})["\']', resp.text)
    if matches:
        print(f"  Possible keys found: {len(matches)}")
        for m in matches[:3]:
            print(f"    {m[:30]}...")

# Test with hardcoded key from previous session if we have one
print("\nTest 3: Direct API call to known course")
resp = requests.get(
    f"{API_BASE}/tee-time/{CLUB_ID}/{COURSE_ID}/0/0/0?date={DATE}",
    headers={
        "Accept": "application/json",
        "Referer": "https://app.membersports.com/",
    },
    timeout=10
)
print(f"  Status: {resp.status_code}")
print(f"  Response: {resp.text[:300] if resp.text else 'empty'}")
