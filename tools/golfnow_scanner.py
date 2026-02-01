#!/usr/bin/env python3
"""
GolfNow Course Scanner
Discovers courses available through GolfNow API by searching geographic areas.
"""

import httpx
import json
import re
import time
from datetime import datetime, timedelta

BASE_URL = "https://www.golfnow.com"
API_URL = "https://www.golfnow.com/api/tee-times/tee-time-results"

# Major US cities with coordinates for geographic search
US_CITIES = [
    # West
    ("Seattle", 47.6062, -122.3321, "WA"),
    ("Portland", 45.5152, -122.6784, "OR"),
    ("San Francisco", 37.7749, -122.4194, "CA"),
    ("Los Angeles", 34.0522, -118.2437, "CA"),
    ("San Diego", 32.7157, -117.1611, "CA"),
    ("Las Vegas", 36.1699, -115.1398, "NV"),
    ("Phoenix", 33.4484, -112.0740, "AZ"),
    ("Tucson", 32.2226, -110.9747, "AZ"),
    ("Salt Lake City", 40.7608, -111.8910, "UT"),
    ("Denver", 39.7392, -104.9903, "CO"),
    ("Colorado Springs", 38.8339, -104.8214, "CO"),
    ("Albuquerque", 35.0844, -106.6504, "NM"),
    ("Boise", 43.6150, -116.2023, "ID"),
    # Southwest
    ("El Paso", 31.7619, -106.4850, "TX"),
    ("San Antonio", 29.4241, -98.4936, "TX"),
    ("Austin", 30.2672, -97.7431, "TX"),
    ("Houston", 29.7604, -95.3698, "TX"),
    ("Dallas", 32.7767, -96.7970, "TX"),
    ("Fort Worth", 32.7555, -97.3308, "TX"),
    ("Oklahoma City", 35.4676, -97.5164, "OK"),
    ("Tulsa", 36.1540, -95.9928, "OK"),
    # Midwest
    ("Kansas City", 39.0997, -94.5786, "MO"),
    ("St. Louis", 38.6270, -90.1994, "MO"),
    ("Chicago", 41.8781, -87.6298, "IL"),
    ("Milwaukee", 43.0389, -87.9065, "WI"),
    ("Minneapolis", 44.9778, -93.2650, "MN"),
    ("Des Moines", 41.5868, -93.6250, "IA"),
    ("Omaha", 41.2565, -95.9345, "NE"),
    ("Wichita", 37.6872, -97.3301, "KS"),
    ("Indianapolis", 39.7684, -86.1581, "IN"),
    ("Columbus", 39.9612, -82.9988, "OH"),
    ("Cleveland", 41.4993, -81.6944, "OH"),
    ("Cincinnati", 39.1031, -84.5120, "OH"),
    ("Detroit", 42.3314, -83.0458, "MI"),
    ("Grand Rapids", 42.9634, -85.6681, "MI"),
    # South
    ("New Orleans", 29.9511, -90.0715, "LA"),
    ("Baton Rouge", 30.4515, -91.1871, "LA"),
    ("Memphis", 35.1495, -90.0490, "TN"),
    ("Nashville", 36.1627, -86.7816, "TN"),
    ("Louisville", 38.2527, -85.7585, "KY"),
    ("Birmingham", 33.5207, -86.8025, "AL"),
    ("Atlanta", 33.7490, -84.3880, "GA"),
    ("Jacksonville", 30.3322, -81.6557, "FL"),
    ("Tampa", 27.9506, -82.4572, "FL"),
    ("Orlando", 28.5383, -81.3792, "FL"),
    ("Miami", 25.7617, -80.1918, "FL"),
    ("Charlotte", 35.2271, -80.8431, "NC"),
    ("Raleigh", 35.7796, -78.6382, "NC"),
    ("Charleston", 32.7765, -79.9311, "SC"),
    ("Columbia", 34.0007, -81.0348, "SC"),
    ("Richmond", 37.5407, -77.4360, "VA"),
    ("Virginia Beach", 36.8529, -75.9780, "VA"),
    # Northeast
    ("Washington DC", 38.9072, -77.0369, "DC"),
    ("Baltimore", 39.2904, -76.6122, "MD"),
    ("Philadelphia", 39.9526, -75.1652, "PA"),
    ("Pittsburgh", 40.4406, -79.9959, "PA"),
    ("Newark", 40.7357, -74.1724, "NJ"),
    ("New York", 40.7128, -74.0060, "NY"),
    ("Albany", 42.6526, -73.7562, "NY"),
    ("Buffalo", 42.8864, -78.8784, "NY"),
    ("Boston", 42.3601, -71.0589, "MA"),
    ("Providence", 41.8240, -71.4128, "RI"),
    ("Hartford", 41.7658, -72.6734, "CT"),
    ("Portland ME", 43.6591, -70.2568, "ME"),
    # Hawaii
    ("Honolulu", 21.3069, -157.8583, "HI"),
    ("Maui", 20.7984, -156.3319, "HI"),
    # Additional coverage
    ("Scottsdale", 33.4942, -111.9261, "AZ"),
    ("Palm Springs", 33.8303, -116.5453, "CA"),
    ("Myrtle Beach", 33.6891, -78.8867, "SC"),
    ("Hilton Head", 32.2163, -80.7526, "SC"),
    ("Naples", 26.1420, -81.7948, "FL"),
    ("Sarasota", 27.3364, -82.5307, "FL"),
    ("Palm Beach", 26.7056, -80.0364, "FL"),
]

def get_token():
    """Fetch CSRF token from GolfNow."""
    try:
        resp = httpx.get(f"{BASE_URL}/tee-times/search", timeout=15.0)
        match = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', resp.text)
        if match:
            return match.group(1)
    except Exception as e:
        print(f"Error getting token: {e}")
    return None

def search_area(token, lat, lon, radius=75):
    """Search for courses in a geographic area."""
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%b %d %Y")
    
    payload = {
        "Latitude": str(lat),
        "Longitude": str(lon),
        "Radius": str(radius),
        "Date": tomorrow,
        "Players": "2",
        "Holes": "3",
        "TimePeriod": 3,
        "RateType": "all",
        "TimeMin": "10",
        "TimeMax": "42",
        "PriceMin": "0",
        "PriceMax": "10000",
        "PageSize": 100,
        "PageNumber": 0,
        "SearchType": "GeoLocation",
        "SortBy": "Facilities.Distance",
        "View": "Course",
        "BestDealsOnly": False,
        "FacilityType": 0,
    }
    
    headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "Accept": "application/json",
        "__requestverificationtoken": token,
        "X-Requested-With": "XMLHttpRequest",
        "Origin": BASE_URL,
        "Referer": f"{BASE_URL}/tee-times/search",
    }
    
    try:
        resp = httpx.post(API_URL, json=payload, headers=headers, timeout=20.0)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        print(f"Error searching area: {e}")
    return None

def extract_facilities(data):
    """Extract facility info from API response."""
    facilities = []
    
    if not isinstance(data, dict):
        return facilities
    
    # Try multiple possible locations for facility data
    # 1. ttResults.facilities
    tt_results = data.get("ttResults", {})
    if isinstance(tt_results, dict):
        facs = tt_results.get("facilities", [])
        facilities.extend(facs)
    
    # 2. Top-level facilities
    if "facilities" in data:
        facilities.extend(data["facilities"])
    
    # 3. Results array (area search format)
    if "results" in data:
        facilities.extend(data["results"])
    
    # 4. The response itself might be a list
    if isinstance(data, list):
        facilities.extend(data)
    
    # Debug: print keys if we found nothing
    if not facilities and data:
        print(f"    DEBUG keys: {list(data.keys())[:10]}")
    
    return facilities

def main():
    print("GolfNow Course Scanner")
    print("=" * 50)
    
    # Get initial token
    token = get_token()
    if not token:
        print("Failed to get token!")
        return
    print(f"Got token: {token[:30]}...")
    
    all_facilities = {}
    
    for i, (city, lat, lon, state) in enumerate(US_CITIES):
        print(f"\n[{i+1}/{len(US_CITIES)}] Searching {city}, {state}...")
        
        # Refresh token periodically
        if i > 0 and i % 10 == 0:
            new_token = get_token()
            if new_token:
                token = new_token
                print(f"  Refreshed token")
        
        data = search_area(token, lat, lon)
        if not data:
            print(f"  No data returned")
            time.sleep(2)
            continue
        
        # Debug response structure for first few cities
        if i < 3:
            print(f"    DEBUG response keys: {list(data.keys()) if isinstance(data, dict) else type(data)}")
        
        facilities = extract_facilities(data)
        new_count = 0
        
        # Debug first facility structure
        if facilities and i < 3:
            print(f"    DEBUG first facility keys: {list(facilities[0].keys()) if isinstance(facilities[0], dict) else type(facilities[0])}")
        
        for fac in facilities:
            if not isinstance(fac, dict):
                continue
            # Try different key names for facility ID
            fac_id = fac.get("facilityId") or fac.get("FacilityId") or fac.get("facility_id") or fac.get("id")
            if fac_id and fac_id not in all_facilities:
                all_facilities[fac_id] = {
                    "facility_id": fac_id,
                    "name": fac.get("name", ""),
                    "city": fac.get("address", {}).get("city", ""),
                    "state": fac.get("address", {}).get("stateProvinceCode", ""),
                    "tags": fac.get("tags", []),
                    "latitude": fac.get("latitude"),
                    "longitude": fac.get("longitude"),
                }
                new_count += 1
        
        print(f"  Found {len(facilities)} facilities, {new_count} new (total: {len(all_facilities)})")
        time.sleep(1.5)  # Rate limiting
    
    # Summary
    print("\n" + "=" * 50)
    print(f"Total unique facilities: {len(all_facilities)}")
    
    # Count by tag
    tag_counts = {}
    for fac in all_facilities.values():
        for tag in fac.get("tags", []):
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    
    print("\nFacilities by tag:")
    for tag, count in sorted(tag_counts.items(), key=lambda x: -x[1]):
        print(f"  {tag}: {count}")
    
    # Count by state
    state_counts = {}
    for fac in all_facilities.values():
        st = fac.get("state", "??")
        state_counts[st] = state_counts.get(st, 0) + 1
    
    print("\nFacilities by state:")
    for state, count in sorted(state_counts.items(), key=lambda x: -x[1])[:20]:
        print(f"  {state}: {count}")
    
    # Save results
    output_file = "golfnow_facilities.json"
    with open(output_file, "w") as f:
        json.dump(list(all_facilities.values()), f, indent=2)
    print(f"\nSaved to {output_file}")
    
    # Generate Python file for EZLinks courses (tagged "EZL")
    ezl_courses = [f for f in all_facilities.values() if "EZL" in f.get("tags", [])]
    print(f"\nEZLinks courses: {len(ezl_courses)}")
    
    if ezl_courses:
        generate_courses_file(ezl_courses, "courses_golfnow_ezlinks.py", "EZLinks")
    
    # Also generate file for ALL GolfNow courses
    generate_courses_file(list(all_facilities.values()), "courses_golfnow_all.py", "GolfNow")

def generate_courses_file(facilities, filename, label):
    """Generate a Python courses file."""
    # Sort by state, then name
    sorted_facs = sorted(facilities, key=lambda x: (x.get("state", ""), x.get("name", "")))
    
    with open(filename, "w") as f:
        f.write(f"# {label} courses discovered via GolfNow API\n")
        f.write(f"# Generated: {datetime.now().isoformat()}\n")
        f.write(f"# Total: {len(sorted_facs)} courses\n\n")
        f.write("GOLFNOW_COURSES = [\n")
        
        current_state = None
        for fac in sorted_facs:
            state = fac.get("state", "??")
            if state != current_state:
                f.write(f"    # {state}\n")
                current_state = state
            
            name = fac.get("name", "").replace('"', '\\"')
            f.write(f'    {{"facility_id": {fac["facility_id"]}, "name": "{name}", "state": "{state}"}},\n')
        
        f.write("]\n")
    
    print(f"Generated {filename}")

if __name__ == "__main__":
    main()
