#!/usr/bin/env python3
"""
TeeItUp API Diagnostic - test different approaches
"""

import requests
from datetime import datetime, timedelta

API_BASE = "https://phx-api-be-east-1b.kenna.io"

# Known working facility from the HAR
KNOWN_FACILITY_ID = 3561
KNOWN_ALIAS = "the-golf-club-of-florissant"

date = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')

print("TeeItUp/Kenna API Diagnostic")
print("=" * 50)
print(f"Testing with facility ID: {KNOWN_FACILITY_ID}")
print(f"Testing with alias: {KNOWN_ALIAS}")
print(f"Date: {date}")
print()

# Test 1: Facilities endpoint WITHOUT alias header
print("Test 1: /facilities without alias header")
resp = requests.get(
    f"{API_BASE}/facilities?facilityIds[]={KNOWN_FACILITY_ID}",
    headers={
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Origin": "https://book.teeitup.golf",
        "Referer": "https://book.teeitup.golf/",
    },
    timeout=10
)
print(f"  Status: {resp.status_code}")
print(f"  Response: {resp.text[:200] if resp.text else 'empty'}")
print()

# Test 2: Facilities endpoint WITH alias header
print("Test 2: /facilities WITH alias header")
resp = requests.get(
    f"{API_BASE}/facilities?facilityIds[]={KNOWN_FACILITY_ID}",
    headers={
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Origin": f"https://{KNOWN_ALIAS}.book.teeitup.golf",
        "Referer": f"https://{KNOWN_ALIAS}.book.teeitup.golf/",
        "x-be-alias": KNOWN_ALIAS,
    },
    timeout=10
)
print(f"  Status: {resp.status_code}")
print(f"  Response: {resp.text[:300] if resp.text else 'empty'}")
print()

# Test 3: Tee times endpoint WITHOUT alias header
print("Test 3: /v2/tee-times without alias header")
resp = requests.get(
    f"{API_BASE}/v2/tee-times?date={date}&facilityIds={KNOWN_FACILITY_ID}",
    headers={
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Origin": "https://book.teeitup.golf",
        "Referer": "https://book.teeitup.golf/",
    },
    timeout=10
)
print(f"  Status: {resp.status_code}")
print(f"  Response: {resp.text[:300] if resp.text else 'empty'}")
print()

# Test 4: Tee times endpoint WITH alias header
print("Test 4: /v2/tee-times WITH alias header")
resp = requests.get(
    f"{API_BASE}/v2/tee-times?date={date}&facilityIds={KNOWN_FACILITY_ID}",
    headers={
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Origin": f"https://{KNOWN_ALIAS}.book.teeitup.golf",
        "Referer": f"https://{KNOWN_ALIAS}.book.teeitup.golf/",
        "x-be-alias": KNOWN_ALIAS,
    },
    timeout=10
)
print(f"  Status: {resp.status_code}")
print(f"  Response: {resp.text[:500] if resp.text else 'empty'}")
print()

# Test 5: Try facilities endpoint without facilityIds param (maybe returns all?)
print("Test 5: /facilities with just alias (no facilityIds)")
resp = requests.get(
    f"{API_BASE}/facilities",
    headers={
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Origin": f"https://{KNOWN_ALIAS}.book.teeitup.golf",
        "Referer": f"https://{KNOWN_ALIAS}.book.teeitup.golf/",
        "x-be-alias": KNOWN_ALIAS,
    },
    timeout=10
)
print(f"  Status: {resp.status_code}")
print(f"  Response: {resp.text[:300] if resp.text else 'empty'}")
