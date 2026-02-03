#!/usr/bin/env python3
"""
ForeUP Course Discovery Scanner

ForeUP requires course-specific parameters (booking_class, schedule_id).
This scanner:
1. Enumerates course IDs
2. Fetches each course's booking page
3. Extracts required parameters from the page
4. Tests if tee times are publicly available (no login required)
"""

import requests
import json
import re
import argparse
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

HEADERS = {
    "Accept": "text/html,application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

def extract_params_from_page(course_id: int) -> dict | None:
    """Fetch booking page and extract schedule_id and booking_class."""
    urls = [
        f"https://foreupsoftware.com/index.php/booking/{course_id}",
        f"https://app.foreupsoftware.com/index.php/booking/{course_id}",
    ]
    
    for base_url in urls:
        try:
            resp = requests.get(base_url, headers=HEADERS, timeout=10, allow_redirects=True)
            
            # Check if redirected to login (course requires auth)
            if 'login' in resp.url or resp.status_code != 200:
                continue
            
            html = resp.text
            
            # Look for schedule_id in various formats
            schedule_match = re.search(r'schedule_id["\s:=]+(\d+)', html)
            if not schedule_match:
                schedule_match = re.search(r'"scheduleId"\s*:\s*(\d+)', html)
            if not schedule_match:
                schedule_match = re.search(r'data-schedule-id="(\d+)"', html)
            
            # Look for booking_class - try booking_class_id first (most common in JSON)
            booking_class_match = re.search(r'"booking_class_id"\s*:\s*"(\d+)"', html)
            if not booking_class_match:
                booking_class_match = re.search(r'booking_class["\s:=]+(\d+)', html)
            if not booking_class_match:
                booking_class_match = re.search(r'"bookingClass"\s*:\s*(\d+)', html)
            if not booking_class_match:
                booking_class_match = re.search(r'data-booking-class="(\d+)"', html)
            
            # Look for course name
            name_match = re.search(r'<title>([^<]+)</title>', html)
            course_name = name_match.group(1).replace(' - Online Booking', '').strip() if name_match else f"Course {course_id}"
            
            # Try to extract city and state from various sources
            state = None
            city = None
            
            # Method 1: Look for state in address patterns (City, ST 12345)
            addr_match = re.search(r'([A-Za-z\s]+),\s*([A-Z]{2})\s+\d{5}', html)
            if addr_match:
                city = addr_match.group(1).strip()
                state = addr_match.group(2)
            
            # Method 2: Look for city/state in JSON data
            if not state:
                state_match = re.search(r'"state"\s*:\s*"([A-Z]{2})"', html)
                if state_match:
                    state = state_match.group(1)
            if not city:
                city_match = re.search(r'"city"\s*:\s*"([^"]+)"', html)
                if city_match:
                    city = city_match.group(1)
            
            # Method 3: Look for state in meta tags or schema markup
            if not state:
                schema_match = re.search(r'addressRegion["\s:>]+([A-Z]{2})', html)
                if schema_match:
                    state = schema_match.group(1)
            
            # Method 4: Extract from course name like "(CO)" or "(WI)"
            if not state:
                name_state = re.search(r'\(([A-Z]{2})\)\s*$', course_name)
                if name_state:
                    state = name_state.group(1)
            
            if schedule_match:
                return {
                    "course_id": course_id,
                    "name": course_name,
                    "schedule_id": int(schedule_match.group(1)),
                    "booking_class": int(booking_class_match.group(1)) if booking_class_match else 0,
                    "city": city,
                    "state": state,
                    "domain": base_url.split('/index.php')[0],
                }
                
        except Exception as e:
            continue
    
    return None


def test_tee_times(params: dict, date: str) -> dict | None:
    """Test if we can fetch tee times with extracted params."""
    url = f"{params['domain']}/index.php/api/booking/times"
    
    api_params = {
        "time": "all",
        "date": date,
        "holes": "all",
        "players": 0,
        "booking_class": params["booking_class"],
        "schedule_id": params["schedule_id"],
        "specials_only": 0,
        "api_key": "no_limits",
    }
    
    try:
        resp = requests.get(url, params=api_params, headers=HEADERS, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                # Get actual course name from response
                first = data[0]
                params["name"] = first.get("course_name", params["name"])
                params["tee_times"] = len(data)
                params["sample_price"] = first.get("green_fee", 0)
                return params
    except:
        pass
    
    return None


def scan_course(course_id: int, date: str) -> dict | None:
    """Full scan: extract params from booking page."""
    return extract_params_from_page(course_id)


def scan_range(start_id: int, end_id: int, date: str, workers: int = 10) -> list:
    """Scan a range of course IDs concurrently."""
    found = []
    total = end_id - start_id
    checked = 0
    
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(scan_course, cid, date): cid 
            for cid in range(start_id, end_id)
        }
        
        for future in as_completed(futures):
            checked += 1
            cid = futures[future]
            
            try:
                result = future.result()
                if result:
                    found.append(result)
                    print(f"[{checked}/{total}] ✓ {result['name']} (ID: {cid}, {result.get('city', '?')}, {result.get('state', '?')})")
                elif checked % 100 == 0:
                    print(f"[{checked}/{total}] Scanning... ({len(found)} found so far)")
            except Exception as e:
                pass
    
    return found


def main():
    parser = argparse.ArgumentParser(description="Discover ForeUP golf courses")
    parser.add_argument("--start", type=int, default=20000, help="Start course ID")
    parser.add_argument("--end", type=int, default=22000, help="End course ID")
    parser.add_argument("--workers", type=int, default=10, help="Concurrent workers")
    parser.add_argument("--output", type=str, default="foreup_courses.json", help="Output file")
    args = parser.parse_args()
    
    # Use a date 7 days out for better availability
    date = (datetime.now() + timedelta(days=7)).strftime("%m-%d-%Y")
    
    print("ForeUP Course Scanner")
    print("=" * 60)
    print(f"Scanning course IDs {args.start} to {args.end}")
    print(f"Test date: {date}")
    print(f"Workers: {args.workers}")
    print()
    
    found = scan_range(args.start, args.end, date, args.workers)
    
    # Sort by course ID
    found.sort(key=lambda x: x["course_id"])
    
    print()
    print("=" * 60)
    print(f"FOUND {len(found)} COURSES")
    print("=" * 60)
    
    for c in found:
        print(f"  {c['course_id']}: {c['name']} ({c.get('state', '?')})")
    
    # Save results
    with open(args.output, "w") as f:
        json.dump(found, f, indent=2)
    print(f"\nSaved to {args.output}")
    
    # Count courses with state data
    with_state = sum(1 for c in found if c.get('state'))
    print(f"Courses with state data: {with_state}/{len(found)}")
    
    # Output Python format
    print("\n# Python format for courses_foreup.py:")
    print("FOREUP_COURSES = [")
    for c in found:
        name = c['name'].replace('"', '\\"')
        city = c.get('city') or ''
        state = c.get('state') or ''
        print(f'    {{"course_id": {c["course_id"]}, "name": "{name}", "schedule_id": {c["schedule_id"]}, "booking_class": {c["booking_class"]}, "city": "{city}", "state": "{state}"}},')
    print("]")


if __name__ == "__main__":
    main()
