#!/usr/bin/env python3
"""
Discover actual course website URLs for GolfNow courses.

Usage:
    python3 golfnow_website_finder.py --limit 20
    python3 golfnow_website_finder.py --state CO
    python3 golfnow_website_finder.py
    python3 golfnow_website_finder.py --resume
    python3 golfnow_website_finder.py --generate
"""

import httpx
import asyncio
import json
import re
import sys
import os
import time
import argparse
from urllib.parse import urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from courses_golfnow import GOLFNOW_COURSES

# Aggregator/marketplace domains to filter out
SKIP_DOMAINS = {
    'golfnow.com', 'www.golfnow.com',
    'teeoff.com', 'www.teeoff.com',
    'golfpass.com', 'www.golfpass.com',
    'golf18network.com', 'www.golf18network.com',
    'supremegolf.com', 'www.supremegolf.com',
    'golfadvisor.com', 'www.golfadvisor.com',
    'tripadvisor.com', 'www.tripadvisor.com',
    'yelp.com', 'www.yelp.com',
    'facebook.com', 'www.facebook.com',
    'instagram.com', 'www.instagram.com',
    'twitter.com', 'x.com',
    'google.com', 'www.google.com',
    'maps.google.com',
    'golflink.com', 'www.golflink.com',
    'golfcourseranking.com',
    'top100golfcourses.com',
    'golfdigest.com', 'www.golfdigest.com',
    'wikipedia.org', 'en.wikipedia.org',
}

CHECKPOINT_FILE = 'golfnow_websites_checkpoint.json'
OUTPUT_FILE = 'golfnow_websites_found.json'

def slugify(name):
    """Convert course name to GolfNow URL slug."""
    slug = name.lower()
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    slug = re.sub(r'\s+', '-', slug.strip())
    slug = re.sub(r'-+', '-', slug)
    return slug

def is_valid_course_url(url):
    """Check if URL looks like an actual course website (not an aggregator)."""
    if not url:
        return False
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        # Skip aggregators
        if domain in SKIP_DOMAINS:
            return False
        # Skip if no domain
        if not domain or '.' not in domain:
            return False
        # Skip obviously bad URLs
        if any(x in domain for x in ['golfnow', 'teeoff', 'golfpass', 'tripadvisor', 'yelp', 'facebook']):
            return False
        return True
    except:
        return False

def extract_website_from_html(html, facility_id):
    """Try multiple strategies to extract course website from GolfNow HTML."""
    
    # Strategy 1: __NEXT_DATA__ JSON blob (Next.js apps)
    next_match = re.search(r'<script\s+id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL)
    if next_match:
        try:
            data = json.loads(next_match.group(1))
            # Walk the JSON looking for website-like fields
            urls = find_urls_in_json(data, keys={'website', 'websiteUrl', 'courseWebsite', 'url', 'externalUrl', 'courseUrl', 'homepageUrl'})
            for url in urls:
                if is_valid_course_url(url):
                    return url
        except json.JSONDecodeError:
            pass

    # Strategy 2: JSON-LD structured data
    jsonld_matches = re.findall(r'<script\s+type="application/ld\+json">(.*?)</script>', html, re.DOTALL)
    for match in jsonld_matches:
        try:
            data = json.loads(match)
            if isinstance(data, dict):
                for key in ('url', 'sameAs', 'website'):
                    val = data.get(key)
                    if isinstance(val, str) and is_valid_course_url(val):
                        return val
                    if isinstance(val, list):
                        for v in val:
                            if isinstance(v, str) and is_valid_course_url(v):
                                return v
        except json.JSONDecodeError:
            pass

    # Strategy 3: Look for "Visit Course Website" or "Course Website" links
    website_link_patterns = [
        r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>\s*(?:Visit\s+)?(?:Course\s+)?Website\s*</a>',
        r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>\s*Visit\s+(?:Course\s+)?(?:Official\s+)?(?:Web)?[Ss]ite\s*</a>',
        r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>\s*Official\s+Site\s*</a>',
        r'(?:courseWebsite|websiteUrl|website_url|course_website)["\s:]+["\']?(https?://[^"\'<>\s]+)',
    ]
    for pattern in website_link_patterns:
        match = re.search(pattern, html, re.IGNORECASE)
        if match:
            url = match.group(1)
            if is_valid_course_url(url):
                return url

    # Strategy 4: Look for outbound links that aren't aggregators
    # GolfNow pages often have a single outbound link to the course site
    all_links = re.findall(r'href=["\']([^"\']+)["\']', html)
    course_links = [l for l in all_links if l.startswith('http') and is_valid_course_url(l)]
    # If there's exactly one external link that looks like a course site, use it
    if len(course_links) == 1:
        return course_links[0]

    # Strategy 5: Look for embedded JSON/JS objects with website fields
    js_url_patterns = [
        r'"website"\s*:\s*"(https?://[^"]+)"',
        r'"websiteUrl"\s*:\s*"(https?://[^"]+)"',
        r'"courseWebsite"\s*:\s*"(https?://[^"]+)"',
        r'"externalUrl"\s*:\s*"(https?://[^"]+)"',
        r'"homepageUrl"\s*:\s*"(https?://[^"]+)"',
    ]
    for pattern in js_url_patterns:
        match = re.search(pattern, html)
        if match:
            url = match.group(1)
            if is_valid_course_url(url):
                return url

    return None

def find_urls_in_json(obj, keys, depth=0):
    """Recursively search JSON for URL fields."""
    if depth > 10:
        return []
    results = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in {kk.lower() for kk in keys} and isinstance(v, str) and v.startswith('http'):
                results.append(v)
            else:
                results.extend(find_urls_in_json(v, keys, depth + 1))
    elif isinstance(obj, list):
        for item in obj:
            results.extend(find_urls_in_json(item, keys, depth + 1))
    return results

def load_checkpoint():
    """Load progress from checkpoint file."""
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE) as f:
            return json.load(f)
    return {}

def save_checkpoint(results):
    """Save progress to checkpoint file."""
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump(results, f, indent=2)

async def fetch_golfnow_page(client, facility_id, name):
    """Fetch GolfNow facility page and extract course website."""
    slug = slugify(name)
    url = f"https://www.golfnow.com/tee-times/facility/{facility_id}-{slug}/search"
    
    try:
        resp = await client.get(url, timeout=15.0, follow_redirects=True)
        if resp.status_code == 200:
            return extract_website_from_html(resp.text, facility_id)
        # Try without slug
        url2 = f"https://www.golfnow.com/tee-times/facility/{facility_id}/search"
        resp = await client.get(url2, timeout=15.0, follow_redirects=True)
        if resp.status_code == 200:
            return extract_website_from_html(resp.text, facility_id)
    except Exception as e:
        print(f"  Error fetching GolfNow page: {e}")
    
    return None

async def try_golfnow_api(client, facility_id):
    """Try GolfNow's internal API for facility details."""
    # GolfNow's website makes XHR calls to these endpoints
    endpoints = [
        f"https://www.golfnow.com/api/course/{facility_id}",
        f"https://www.golfnow.com/api/facility/{facility_id}",
        f"https://www.golfnow.com/api/tee-times/facility/{facility_id}",
    ]
    
    for endpoint in endpoints:
        try:
            resp = await client.get(endpoint, timeout=10.0)
            if resp.status_code == 200:
                try:
                    data = resp.json()
                    urls = find_urls_in_json(data, {'website', 'websiteUrl', 'courseWebsite', 'url', 'externalUrl'})
                    for url in urls:
                        if is_valid_course_url(url):
                            return url
                except:
                    pass
        except:
            pass
    
    return None

async def process_courses(courses, resume=False):
    """Process all courses and find their websites."""
    results = load_checkpoint() if resume else {}
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    }
    
    found = sum(1 for v in results.values() if v)
    skipped = 0
    
    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        for i, course in enumerate(courses):
            fid = str(course['facility_id'])
            
            # Skip if already processed
            if fid in results:
                skipped += 1
                continue
            
            name = course['name']
            city = course.get('city', '')
            state = course.get('state', '')
            
            print(f"[{i+1}/{len(courses)}] {name} ({city}, {state}) - facility {fid}")
            
            website = None
            
            # Method 1: GolfNow facility page
            website = await fetch_golfnow_page(client, course['facility_id'], name)
            if website:
                print(f"  ✓ Found via GolfNow page: {website}")
            
            # Method 2: GolfNow internal API
            if not website:
                website = await try_golfnow_api(client, course['facility_id'])
                if website:
                    print(f"  ✓ Found via GolfNow API: {website}")
            
            if not website:
                print(f"  ✗ No website found")
            
            results[fid] = website
            
            if website:
                found += 1
            
            # Checkpoint every 25 courses
            if (i - skipped) % 25 == 0 and (i - skipped) > 0:
                save_checkpoint(results)
                print(f"  --- Checkpoint saved. {found} websites found so far ---")
            
            # Rate limit: ~1.5 req/sec
            await asyncio.sleep(0.7)
    
    save_checkpoint(results)
    return results

def generate_updated_courses(results):
    """Generate updated courses_golfnow.py with booking_url fields."""
    output_lines = ["GOLFNOW_COURSES = ["]
    
    added = 0
    for course in GOLFNOW_COURSES:
        fid = str(course['facility_id'])
        website = results.get(fid)
        
        parts = [
            f"'facility_id': {course['facility_id']}",
            f"'name': {repr(course['name'])}",
            f"'state': {repr(course.get('state', ''))}",
            f"'city': {repr(course.get('city', ''))}",
            f"'latitude': {course.get('latitude', 0)}",
            f"'longitude': {course.get('longitude', 0)}",
        ]
        
        if website:
            parts.append(f"'booking_url': {repr(website)}")
            added += 1
        
        output_lines.append(f"    {{{', '.join(parts)}}},")
    
    output_lines.append("]")
    
    outfile = 'courses_golfnow_with_urls.py'
    with open(outfile, 'w') as f:
        f.write('\n'.join(output_lines) + '\n')
    
    print(f"\nWrote {outfile} with {added}/{len(GOLFNOW_COURSES)} courses having booking_url")
    return outfile

def main():
    parser = argparse.ArgumentParser(description='Find course websites for GolfNow courses')
    parser.add_argument('--limit', type=int, help='Process only first N courses')
    parser.add_argument('--state', type=str, help='Process only courses in this state (e.g. CO)')
    parser.add_argument('--resume', action='store_true', help='Resume from checkpoint')
    parser.add_argument('--generate', action='store_true', help='Just generate output from existing checkpoint (skip scraping)')
    args = parser.parse_args()
    
    courses = GOLFNOW_COURSES
    
    if args.state:
        courses = [c for c in courses if c.get('state', '').upper() == args.state.upper()]
        print(f"Filtered to {len(courses)} courses in {args.state.upper()}")
    
    if args.limit:
        courses = courses[:args.limit]
        print(f"Limited to first {len(courses)} courses")
    
    if args.generate:
        results = load_checkpoint()
        if not results:
            print("No checkpoint found. Run without --generate first.")
            return
        generate_updated_courses(results)
        return
    
    print(f"Processing {len(courses)} GolfNow courses...")
    print(f"Results will be saved to {CHECKPOINT_FILE} (incremental)")
    print()
    
    results = asyncio.run(process_courses(courses, resume=args.resume))
    
    found = sum(1 for v in results.values() if v)
    print(f"\n{'='*60}")
    print(f"Results: {found}/{len(results)} courses have websites")
    print(f"{'='*60}")
    
    # Save full results JSON
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"Full results saved to {OUTPUT_FILE}")
    
    # Generate updated Python file
    generate_updated_courses(results)

if __name__ == '__main__':
    main()
