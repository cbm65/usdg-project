#!/usr/bin/env python3
"""
MemberSports Quick Sampler - Find active courses by sampling ID ranges
Runs faster than full scan by checking every Nth ID
"""

import requests
import time
from datetime import datetime, timedelta

API_BASE = "https://app.membersports.com/api/v1"
API_KEY = None

def get_api_key():
    """Fetch API key from MemberSports frontend."""
    global API_KEY
    if API_KEY:
        return API_KEY
    try:
        resp = requests.get("https://app.membersports.com/tee-times", timeout=10)
        for line in resp.text.split('\n'):
            if 'x-api-key' in line.lower() and 'env.' in line:
                # Extract key from: x-api-key: env.API_KEY or similar
                import re
                match = re.search(r'["\']([a-zA-Z0-9_-]{20,})["\']', line)
                if match:
                    API_KEY = match.group(1)
                    return API_KEY
            if 'apiKey' in line or 'api_key' in line:
                import re
                match = re.search(r'["\']([a-zA-Z0-9_-]{20,})["\']', line)
                if match:
                    API_KEY = match.group(1)
                    return API_KEY
        # Fallback - try to find in script tags
        import re
        matches = re.findall(r'["\']([a-zA-Z0-9]{32,})["\']', resp.text)
        for m in matches:
            if len(m) >= 32 and len(m) <= 64:
                API_KEY = m
                return API_KEY
    except Exception as e:
        print(f"Error getting API key: {e}")
    return None

def get_headers():
    key = get_api_key()
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "x-api-key": key or "",
        "Referer": "https://app.membersports.com/",
    }

def check_club(club_id, date):
    """Check if a club has bookable tee times."""
    url = f"{API_BASE}/club/{club_id}/course"
    try:
        resp = requests.get(url, headers=get_headers(), timeout=10)
        if resp.status_code != 200:
            return None
        
        courses = resp.json()
        if not courses:
            return None
        
        active_courses = []
        for course in courses:
            course_id = course.get("id")
            name = course.get("name", "Unknown")
            
            # Check for tee times
            tt_url = f"{API_BASE}/tee-time/{club_id}/{course_id}/0/0/0?date={date}"
            tt_resp = requests.get(tt_url, headers=get_headers(), timeout=10)
            
            if tt_resp.status_code == 200:
                times = tt_resp.json()
                if times and len(times) > 0:
                    active_courses.append({
                        "club_id": club_id,
                        "course_id": course_id,
                        "name": name,
                        "tee_time_count": len(times)
                    })
            time.sleep(0.1)
        
        return active_courses if active_courses else None
    except Exception as e:
        return None

def main():
    print("MemberSports Quick Sampler")
    print("=" * 60)
    
    date = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')
    print(f"Checking date: {date}")
    print()
    
    # Sample ranges - check every 50th ID across a wide range
    # Colorado courses were in 3600-3700 range
    # Based on scanner output, courses go up to 10000+
    
    found_courses = []
    
    # Sample strategy: check specific ranges more densely
    ranges_to_check = [
        (1, 500, 25),       # Early IDs, every 25
        (500, 2000, 50),    # Mid-low range, every 50
        (2000, 4000, 25),   # Around Colorado range, every 25
        (4000, 6000, 50),   # Mid range
        (6000, 8000, 50),   # Upper-mid range
        (8000, 12000, 100), # High range, every 100
    ]
    
    total_checked = 0
    
    for start, end, step in ranges_to_check:
        print(f"\nSampling IDs {start}-{end} (every {step})...")
        
        for club_id in range(start, end, step):
            total_checked += 1
            result = check_club(club_id, date)
            
            if result:
                for course in result:
                    print(f"  ✓ [{club_id}] {course['name']} - {course['tee_time_count']} times")
                    found_courses.append(course)
            
            if total_checked % 20 == 0:
                print(f"  ... checked {total_checked} clubs, found {len(found_courses)} active courses")
            
            time.sleep(0.15)
    
    print("\n" + "=" * 60)
    print(f"FOUND {len(found_courses)} ACTIVE COURSES")
    print("=" * 60)
    
    for c in found_courses:
        print(f'    {{"club_id": {c["club_id"]}, "course_id": {c["course_id"]}, "name": "{c["name"]}", "config_type": 0, "group_id": 0, "state": "XX"}},')

if __name__ == "__main__":
    main()
