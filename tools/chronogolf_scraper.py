#!/usr/bin/env python3
"""
Chronogolf Course Scraper
Finds courses and outputs them in the format needed for COURSES list.

Modes:
1. From HAR file:  python chronogolf_scraper.py --har file.har
2. From search:    python chronogolf_scraper.py --lat 39.7392 --lon -104.9903 --distance 50000
3. Grid scan:      python chronogolf_scraper.py --grid
4. Grid + skip:    python chronogolf_scraper.py --grid --skip-validation

The HAR mode is preferred as it uses your actual search results.
"""

import requests
import json
import re
import time
import argparse
import os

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

CHECKPOINT_FILE = 'chronogolf_checkpoint.json'

# ── Grid covering continental US, Hawaii, Alaska ──
def us_grid_points():
    points = []
    for lat in range(25, 50, 2):
        for lon in range(-125, -66, 2):
            points.append((lat, lon))
    points += [(21.3, -157.8), (20.8, -156.3), (19.7, -155.5)]  # Hawaii
    points += [(61.2, -149.9), (64.8, -147.7)]                    # Alaska
    return points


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

def get_clubs_from_search(lat, lon, distance, max_pages=200):
    """Get clubs from Chronogolf search API."""
    clubs = []
    for page in range(1, max_pages + 1):
        try:
            r = requests.get('https://www.chronogolf.com/marketplace/v2/search',
                params={
                    'location[lat]': lat,
                    'location[lon]': lon,
                    'location[distance]': distance,
                    'published': 'true',
                    'onlineBookingEnabled': 'true',
                    'page': page
                },
                headers=HEADERS,
                timeout=10
            )
            data = r.json()
        except Exception as e:
            print(f"    Request error: {e}")
            break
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
        print(f"  Page {page}: {len(data)} clubs (total: {len(clubs)})")
        if len(data) < 25:
            break
    return clubs

def get_course_uuids_from_page(club_slug, club_uuid):
    """Scrape course UUIDs from club page."""
    try:
        r = requests.get(f'https://www.chronogolf.com/club/{club_slug}',
            headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
    except Exception:
        return []
    
    if r.status_code != 200:
        return []
    
    uuids = set(re.findall(r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}', r.text))
    uuids.discard(club_uuid)
    uuids -= EXCLUDE_UUIDS
    
    return list(uuids)

def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE) as f:
            return json.load(f)
    return {"clubs": {}, "checked_points": []}

def save_checkpoint(cp):
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump(cp, f)

def main():
    parser = argparse.ArgumentParser(description='Scrape Chronogolf courses')
    parser.add_argument('--har', type=str, help='Path to HAR file from Chronogolf search')
    parser.add_argument('--lat', type=float, help='Latitude for search')
    parser.add_argument('--lon', type=float, help='Longitude for search')
    parser.add_argument('--distance', type=float, default=200000, help='Search radius in meters (default 200km)')
    parser.add_argument('--all', action='store_true', help='Fetch ALL Chronogolf clubs (paginate from center US)')
    parser.add_argument('--grid', action='store_true', help='Scan entire US with grid search')
    parser.add_argument('--state-filter', type=str, help='Only include courses from this state (e.g., CO)')
    parser.add_argument('--resume', action='store_true', help='Resume from checkpoint')
    args = parser.parse_args()

    # ── Step 1: Discover clubs ──
    if args.all:
        print("Fetching ALL Chronogolf clubs (paginating from center US)...")
        clubs = get_clubs_from_search(39.8, -98.5, 10000000)  # center of US, 10,000km radius
        print(f"\nFetched {len(clubs)} total clubs")

    elif args.grid:
        print("Grid scanning US for Chronogolf clubs...")
        cp = load_checkpoint() if args.resume else {"clubs": {}, "checked_points": []}
        checked = set(tuple(p) for p in cp["checked_points"])
        all_points = us_grid_points()
        remaining = [p for p in all_points if tuple(p) not in checked]

        print(f"Grid points: {len(all_points)} total, {len(remaining)} remaining")
        print(f"Clubs found so far: {len(cp['clubs'])}\n")

        for i, (lat, lon) in enumerate(remaining):
            new_clubs = get_clubs_from_search(lat, lon, args.distance)
            added = 0
            for c in new_clubs:
                if c['uuid'] not in cp['clubs']:
                    cp['clubs'][c['uuid']] = c
                    added += 1
            cp['checked_points'].append([lat, lon])
            total = len(cp['clubs'])
            print(f"[{len(cp['checked_points'])}/{len(all_points)}] ({lat}, {lon}): {len(new_clubs)} nearby, {added} new → {total} total")
            save_checkpoint(cp)
            time.sleep(0.3)

        clubs = list(cp['clubs'].values())
        print(f"\nGrid scan complete: {len(clubs)} unique clubs found")

    elif args.har:
        print(f"Loading clubs from HAR: {args.har}")
        clubs = get_clubs_from_har(args.har)
    elif args.lat and args.lon:
        print(f"Searching near ({args.lat}, {args.lon})...")
        clubs = get_clubs_from_search(args.lat, args.lon, args.distance)
    else:
        print("Error: Provide --grid, --har, or --lat/--lon")
        return

    print(f"Found {len(clubs)} clubs\n")

    # Filter US only
    clubs = [c for c in clubs if c.get('state', 'XX') in STATE_ABBREV.values()]
    print(f"{len(clubs)} US clubs after filtering\n")

    if args.state_filter:
        clubs = [c for c in clubs if c['state'] == args.state_filter.upper()]
        print(f"Filtered to {len(clubs)} clubs in {args.state_filter.upper()}\n")

    # ── Step 2: Resolve course UUIDs for each club ──
    courses = []
    skipped = []

    for i, club in enumerate(clubs):
        print(f"[{i+1}/{len(clubs)}] {club['name']} ({club['city']}, {club['state']})...")
        
        course_uuids = get_course_uuids_from_page(club['slug'], club['uuid'])
        if not course_uuids:
            print(f"    No course UUIDs found on page")
            skipped.append(f"{club['name']}: No UUIDs")
            continue
        
        for uuid in course_uuids:
            courses.append({
                'course_id': uuid,
                'name': club['name'],
                'booking_slug': club['slug'],
                'city': club['city'],
                'state': club['state'],
            })
        print(f"    + {len(course_uuids)} courses")
        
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
    print(f"FOUND {len(courses)} COURSES")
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
        print(f'    {{"course_id": "{c["course_id"]}", "name": "{c["name"]}", "booking_slug": "{c["booking_slug"]}", "city": "{c["city"]}", "state": "{c["state"]}"}},')
    print("]")

    # Save JSON
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(script_dir, 'courses_output.json')
    out = [{'course_id': c['course_id'], 'name': c['name'], 'booking_slug': c['booking_slug'], 'city': c['city'], 'state': c['state']} for c in courses]
    with open(output_file, 'w') as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved to {output_file}")

if __name__ == '__main__':
    main()
