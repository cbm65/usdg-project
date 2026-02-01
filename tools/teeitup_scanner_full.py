#!/usr/bin/env python3
"""
TeeItUp/Kenna Comprehensive Course Scanner
Scans a wide range of facility IDs to discover all TeeItUp courses.

Usage:
    python teeitup_scanner_full.py
"""

import requests
import json
import time
import os
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

API_BASE = "https://phx-api-be-east-1b.kenna.io"

def get_headers():
    return {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Origin": "https://book.teeitup.golf",
        "Referer": "https://book.teeitup.golf/",
    }

def get_facility_info(facility_id):
    """Get facility metadata."""
    url = f"{API_BASE}/facilities?facilityIds[]={facility_id}"
    try:
        resp = requests.get(url, headers=get_headers(), timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                return data[0]
        return None
    except Exception:
        return None

def check_facility(facility_id, date):
    """Check if a facility exists and has tee times."""
    info = get_facility_info(facility_id)
    
    if not info:
        return None
    
    name = info.get("name", "Unknown")
    region = info.get("region", "??")
    country = info.get("country", "??")
    locality = info.get("locality", "")
    is_sim = info.get("isSimulator", False)
    
    # Skip simulators
    if is_sim:
        return None
    
    # Skip non-US courses (optional - comment out to include all)
    if country not in ("US", "USA", "United States"):
        return None
    
    return {
        "facility_id": facility_id,
        "name": name,
        "city": locality,
        "state": region,
        "country": country,
    }

def main():
    print("TeeItUp/Kenna Comprehensive Course Scanner")
    print("=" * 60)
    
    date = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    print(f"Checking date: {date}")
    
    # Scan range - TeeItUp facility IDs seem to start around 3000+
    # Florissant Golf Club was 3561
    start_id = 3000
    end_id = 10000
    
    print(f"Scanning facility IDs {start_id} to {end_id}")
    print()
    
    all_courses = {}
    last_found = 0
    consecutive_misses = 0
    
    for fid in range(start_id, end_id + 1):
        if fid % 100 == 0:
            print(f"[{fid}] Scanning... ({len(all_courses)} courses found)")
        
        result = check_facility(fid, date)
        
        if result:
            if fid not in all_courses:
                all_courses[fid] = result
                print(f"  ✓ [{fid}] {result['name']} ({result['city']}, {result['state']})")
                last_found = fid
                consecutive_misses = 0
        else:
            consecutive_misses += 1
        
        # If we've gone 500 IDs without finding anything after ID 5000, we can stop
        if fid > 5000 and consecutive_misses > 500:
            print(f"\nNo courses found in last 500 IDs after {fid}. Stopping early.")
            break
        
        time.sleep(0.15)  # Rate limiting
    
    # Summary
    print("\n" + "=" * 60)
    print(f"Total courses discovered: {len(all_courses)}")
    
    # Count by state
    state_counts = {}
    for c in all_courses.values():
        st = c.get("state", "??")
        state_counts[st] = state_counts.get(st, 0) + 1
    
    print("\nCourses by state:")
    for state, count in sorted(state_counts.items(), key=lambda x: -x[1])[:20]:
        print(f"  {state}: {count}")
    
    # Save raw JSON
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(script_dir, "teeitup_facilities.json")
    with open(output_file, "w") as f:
        json.dump(list(all_courses.values()), f, indent=2)
    print(f"\nSaved to {output_file}")
    
    # Generate Python courses file
    sorted_courses = sorted(all_courses.values(), key=lambda x: (x.get("state", ""), x.get("name", "")))
    
    py_file = os.path.join(script_dir, "courses_teeitup.py")
    with open(py_file, "w") as f:
        f.write("# TeeItUp/Kenna courses - auto-discovered via API scan\n")
        f.write(f"# Generated: {datetime.now().isoformat()}\n")
        f.write(f"# Total: {len(sorted_courses)} courses\n\n")
        f.write("TEEITUP_COURSES = [\n")
        
        current_state = None
        for course in sorted_courses:
            state = course.get("state", "??")
            if state != current_state:
                f.write(f"    # {state}\n")
                current_state = state
            
            name = course.get("name", "").replace('"', '\\"')
            fac_id = course["facility_id"]
            f.write(f'    {{"facility_id": {fac_id}, "name": "{name}", "state": "{state}", "provider": "teeitup"}},\n')
        
        f.write("]\n")
    
    print(f"Generated {py_file}")

if __name__ == "__main__":
    main()
