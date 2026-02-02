#!/usr/bin/env python3
"""
Geocode ForeUP courses to get state data.
Uses OpenStreetMap Nominatim (free, no API key needed).
"""

import requests
import json
import time
import re

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {
    "User-Agent": "GolfTeeTimeTracker/1.0"
}

# US state abbreviations
US_STATES = {
    'alabama': 'AL', 'alaska': 'AK', 'arizona': 'AZ', 'arkansas': 'AR',
    'california': 'CA', 'colorado': 'CO', 'connecticut': 'CT', 'delaware': 'DE',
    'florida': 'FL', 'georgia': 'GA', 'hawaii': 'HI', 'idaho': 'ID',
    'illinois': 'IL', 'indiana': 'IN', 'iowa': 'IA', 'kansas': 'KS',
    'kentucky': 'KY', 'louisiana': 'LA', 'maine': 'ME', 'maryland': 'MD',
    'massachusetts': 'MA', 'michigan': 'MI', 'minnesota': 'MN', 'mississippi': 'MS',
    'missouri': 'MO', 'montana': 'MT', 'nebraska': 'NE', 'nevada': 'NV',
    'new hampshire': 'NH', 'new jersey': 'NJ', 'new mexico': 'NM', 'new york': 'NY',
    'north carolina': 'NC', 'north dakota': 'ND', 'ohio': 'OH', 'oklahoma': 'OK',
    'oregon': 'OR', 'pennsylvania': 'PA', 'rhode island': 'RI', 'south carolina': 'SC',
    'south dakota': 'SD', 'tennessee': 'TN', 'texas': 'TX', 'utah': 'UT',
    'vermont': 'VT', 'virginia': 'VA', 'washington': 'WA', 'west virginia': 'WV',
    'wisconsin': 'WI', 'wyoming': 'WY'
}


def geocode_course(name: str) -> str | None:
    """Look up course location and return state abbreviation."""
    # Clean up name
    search_name = re.sub(r'\s*\([^)]*\)\s*', '', name)  # Remove parentheticals
    search_query = f"{search_name} golf course USA"
    
    params = {
        "q": search_query,
        "format": "json",
        "limit": 1,
        "countrycodes": "us",
    }
    
    try:
        resp = requests.get(NOMINATIM_URL, params=params, headers=HEADERS, timeout=10)
        if resp.status_code == 200:
            results = resp.json()
            if results:
                display = results[0].get("display_name", "")
                # Parse state from display name like "Course Name, City, County, State, ZIP, USA"
                parts = [p.strip() for p in display.split(",")]
                
                # Look for state name in parts
                for part in parts:
                    part_lower = part.lower()
                    if part_lower in US_STATES:
                        return US_STATES[part_lower]
                    # Also check if it's already an abbreviation
                    if part.upper() in US_STATES.values():
                        return part.upper()
                
                return None
    except Exception as e:
        print(f"  Error: {e}")
    
    return None


def main():
    import sys
    
    # Load courses
    input_file = sys.argv[1] if len(sys.argv) > 1 else "foreup_courses.json"
    
    with open(input_file) as f:
        courses = json.load(f)
    
    print(f"Geocoding {len(courses)} courses...")
    print("(1 second delay between requests to respect rate limits)")
    print()
    
    updated = 0
    for i, course in enumerate(courses):
        if course.get("state"):
            # Already has state
            continue
        
        name = course["name"]
        print(f"[{i+1}/{len(courses)}] {name}...", end=" ", flush=True)
        
        state = geocode_course(name)
        if state:
            course["state"] = state
            updated += 1
            print(f"-> {state}")
        else:
            print("-> NOT FOUND")
        
        # Rate limit: 1 request per second
        time.sleep(1)
    
    print()
    print(f"Updated {updated} courses with state data")
    
    # Save results
    output_file = input_file.replace(".json", "_geocoded.json")
    with open(output_file, "w") as f:
        json.dump(courses, f, indent=2)
    print(f"Saved to {output_file}")
    
    # Output Python format
    with_state = sum(1 for c in courses if c.get("state"))
    print(f"\nCourses with state: {with_state}/{len(courses)}")
    
    print("\n# Python format:")
    print("FOREUP_COURSES = [")
    for c in courses:
        name = c['name'].replace('"', '\\"')
        state = c.get('state', '')
        if state:
            print(f'    {{"course_id": {c["course_id"]}, "name": "{name}", "schedule_id": {c["schedule_id"]}, "booking_class": {c["booking_class"]}, "state": "{state}"}},')
        else:
            print(f'    {{"course_id": {c["course_id"]}, "name": "{name}", "schedule_id": {c["schedule_id"]}, "booking_class": {c["booking_class"]}}},')
    print("]")


if __name__ == "__main__":
    main()
