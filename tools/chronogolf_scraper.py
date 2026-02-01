#!/usr/bin/env python3
"""
Chronogolf Course Scraper
Finds courses and outputs them in the format needed for COURSES list.

Two modes:
1. From HAR file:  python chronogolf_scraper.py --har file.har
2. From search:    python chronogolf_scraper.py --lat 39.7392 --lon -104.9903 --distance 50000

The HAR mode is preferred as it uses your actual search results.
"""

import requests
import json
import re
import time
import argparse
import os
from datetime import datetime, timedelta

HEADERS = {
    'Accept': 'application/json',
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
}

EXCLUDE_UUIDS = {'aa692b4b-76a1-46d2-8fcb-72e730477115'}

STATE_ABBREV = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
    'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ',
    'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH',
    'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
    'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT',
    'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY'
}

def get_clubs_from_har(har_path):
    """Extract clubs from HAR file."""
    with open(har_path, 'r') as f:
        har = json.load(f)
    
    clubs = []
    for entry in har['log']['entries']:
        url = entry['request']['url']
        if 'marketplace/v2/search' in url:
            content = entry.get('response', {}).get('content', {})
            text = content.get('text', '')
            if text:
                data = json.loads(text)
                for club in data:
                    province = club.get('province', '')
                    state = STATE_ABBREV.get(province, province[:2].upper() if province else 'XX')
                    clubs.append({
                        'name': club['name'],
                        'slug': club['slug'],
                        'uuid': club['uuid'],
                        'city': club.get('city', ''),
                        'state': state
                    })
    return clubs

def get_clubs_from_search(lat, lon, distance, max_pages=5):
    """Get clubs from Chronogolf search API."""
    clubs = []
    for page in range(1, max_pages + 1):
        r = requests.get('https://www.chronogolf.com/marketplace/v2/search',
            params={
                'location[lat]': lat,
                'location[lon]': lon,
                'location[distance]': distance,
                'published': 'true',
                'onlineBookingEnabled': 'true',
                'page': page
            },
            headers=HEADERS
        )
        data = r.json()
        if not data:
            break
        for club in data:
            province = club.get('province', '')
            state = STATE_ABBREV.get(province, province[:2].upper() if province else 'XX')
            clubs.append({
                'name': club['name'],
                'slug': club['slug'],
                'uuid': club['uuid'],
                'city': club.get('city', ''),
                'state': state
            })
        print(f"Page {page}: {len(data)} clubs")
        if len(data) < 20:
            break
    return clubs

def get_course_uuids_from_page(club_slug, club_uuid):
    """Scrape course UUIDs from club page."""
    r = requests.get(f'https://www.chronogolf.com/club/{club_slug}',
        headers={'User-Agent': 'Mozilla/5.0'})
    
    if r.status_code != 200:
        return []
    
    uuids = set(re.findall(r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}', r.text))
    uuids.discard(club_uuid)
    uuids -= EXCLUDE_UUIDS
    
    return list(uuids)

def validate_course_uuids(course_uuids, booking_slug):
    """Check which course UUIDs actually return tee times. Returns validated courses."""
    if not course_uuids:
        return []
    
    # Try a date 7 days out (more likely to have availability than tomorrow)
    date = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    
    r = requests.get('https://www.chronogolf.com/marketplace/v2/teetimes',
        params={
            'start_date': date,
            'course_ids': ','.join(course_uuids),
            'page': 1
        },
        headers=HEADERS
    )
    data = r.json()
    teetimes = data.get('teetimes', []) if isinstance(data, dict) else []
    
    # Extract courses that actually returned tee times
    courses = {}
    for tt in teetimes:
        course = tt.get('course', {})
        uuid = course.get('uuid')
        name = course.get('name')
        if uuid and name and uuid not in courses:
            courses[uuid] = {
                'course_id': uuid,
                'name': name,
                'booking_slug': booking_slug,
            }
    
    return list(courses.values())

def main():
    parser = argparse.ArgumentParser(description='Scrape Chronogolf courses')
    parser.add_argument('--har', type=str, help='Path to HAR file from Chronogolf search')
    parser.add_argument('--lat', type=float, help='Latitude for search')
    parser.add_argument('--lon', type=float, help='Longitude for search')
    parser.add_argument('--distance', type=float, default=100000, help='Search radius in meters')
    parser.add_argument('--state-filter', type=str, help='Only include courses from this state (e.g., CO)')
    args = parser.parse_args()

    # Get clubs from HAR or search
    if args.har:
        print(f"Loading clubs from HAR: {args.har}")
        clubs = get_clubs_from_har(args.har)
    elif args.lat and args.lon:
        print(f"Searching near ({args.lat}, {args.lon})...")
        clubs = get_clubs_from_search(args.lat, args.lon, args.distance)
    else:
        print("Error: Provide either --har or --lat/--lon")
        return

    print(f"Found {len(clubs)} clubs\n")

    # Optional state filter
    if args.state_filter:
        clubs = [c for c in clubs if c['state'] == args.state_filter.upper()]
        print(f"Filtered to {len(clubs)} clubs in {args.state_filter.upper()}\n")

    courses = []
    skipped = []

    for i, club in enumerate(clubs):
        print(f"[{i+1}/{len(clubs)}] {club['name']} ({club['city']}, {club['state']})...")
        
        # Get potential course UUIDs from page
        course_uuids = get_course_uuids_from_page(club['slug'], club['uuid'])
        if not course_uuids:
            print(f"    No course UUIDs found")
            skipped.append(f"{club['name']}: No UUIDs")
            continue
        
        print(f"    Found {len(course_uuids)} potential UUIDs, validating...")
        
        # Validate which ones actually work
        valid_courses = validate_course_uuids(course_uuids, club['slug'])
        
        if not valid_courses:
            print(f"    No valid courses (no tee times returned)")
            skipped.append(f"{club['name']}: No tee times")
            continue
        
        for c in valid_courses:
            c['state'] = club['state']
            courses.append(c)
            print(f"    ✓ {c['name']}")
        
        time.sleep(0.3)

    # Dedupe
    seen = set()
    unique = []
    for c in courses:
        if c['course_id'] not in seen:
            seen.add(c['course_id'])
            unique.append(c)
    courses = unique

    # Output
    print(f"\n{'='*60}")
    print(f"FOUND {len(courses)} VALID COURSES")
    print(f"{'='*60}\n")

    if skipped:
        print(f"Skipped {len(skipped)} clubs:")
        for s in skipped[:10]:
            print(f"  - {s}")
        if len(skipped) > 10:
            print(f"  ... and {len(skipped)-10} more")
        print()

    print("COURSES = [")
    for c in courses:
        print(f'    {{"course_id": "{c["course_id"]}", "name": "{c["name"]}", "booking_slug": "{c["booking_slug"]}", "state": "{c["state"]}"}},')
    print("]")

    # Save JSON
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(script_dir, 'courses_output.json')
    out = [{'course_id': c['course_id'], 'name': c['name'], 'booking_slug': c['booking_slug'], 'state': c['state']} for c in courses]
    with open(output_file, 'w') as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved to {output_file}")

if __name__ == '__main__':
    main()
