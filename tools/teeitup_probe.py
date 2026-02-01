#!/usr/bin/env python3
"""
TeeItUp ID Range Probe - quickly find where courses exist
"""

import requests
import time

API_BASE = "https://phx-api-be-east-1b.kenna.io"

def get_headers():
    return {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Origin": "https://book.teeitup.golf",
        "Referer": "https://book.teeitup.golf/",
    }

def check_facility(fid):
    url = f"{API_BASE}/facilities?facilityIds[]={fid}"
    try:
        resp = requests.get(url, headers=get_headers(), timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                return data[0]
    except:
        pass
    return None

# Probe various ID ranges
probe_ids = [
    1, 10, 50, 100, 200, 500, 
    1000, 1500, 2000, 2500, 
    3000, 3500, 3561,  # Known: Florissant
    4000, 4500, 5000, 5500, 
    6000, 6500, 7000, 7500,
    8000, 8500, 9000, 9500, 10000,
    15000, 20000, 25000, 30000
]

print("TeeItUp/Kenna ID Range Probe")
print("=" * 50)
print()

found_ranges = []

for fid in probe_ids:
    info = check_facility(fid)
    if info:
        name = info.get("name", "Unknown")
        region = info.get("region", "??")
        country = info.get("country", "??")
        print(f"✓ [{fid}] {name} ({region}, {country})")
        found_ranges.append(fid)
    else:
        print(f"  [{fid}] No facility")
    time.sleep(0.2)

print()
print("=" * 50)
print(f"Found facilities at IDs: {found_ranges}")
print()
print("Suggested scan ranges based on findings:")
if found_ranges:
    min_id = min(found_ranges)
    max_id = max(found_ranges)
    print(f"  python3 teeitup_scanner_full.py  # Update start to {min_id}")
