#!/usr/bin/env python3
"""
Find actual course websites for GolfNow courses via Google search.

Usage:
    python3 golfnow_website_finder_v2.py --limit 20
    python3 golfnow_website_finder_v2.py --state CO
    python3 golfnow_website_finder_v2.py
    python3 golfnow_website_finder_v2.py --resume
    python3 golfnow_website_finder_v2.py --generate
"""

import httpx
import asyncio
import json
import re
import sys
import os
import argparse
from urllib.parse import urlparse, unquote

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from courses_golfnow import GOLFNOW_COURSES

# Domains to skip (aggregators, social, directories)
SKIP_DOMAINS = {
    'golfnow.com', 'teeoff.com', 'golfpass.com', 'supremegolf.com',
    'golf18network.com', 'golfadvisor.com', 'golflink.com',
    'tripadvisor.com', 'yelp.com', 'facebook.com', 'instagram.com',
    'twitter.com', 'x.com', 'google.com', 'youtube.com', 'linkedin.com',
    'wikipedia.org', 'golfdigest.com', 'pga.com', 'golfcourse.wiki',
    'golfcoursegurus.com', 'top100golfcourses.com', 'golfcourseranking.com',
    'indeed.com', 'glassdoor.com', 'mapquest.com', 'yellowpages.com',
    'bbb.org', 'reddit.com', 'pinterest.com', 'tiktok.com',
    'apple.com', 'apps.apple.com', 'play.google.com',
    'coursera.org', 'groupon.com', 'nextdoor.com',
    'golfersdesk.com', 'teeoff.com',
    # Also skip other booking engines we already scrape
    'foreupsoftware.com', 'chronogolf.com', 'quick18.com',
}

CHECKPOINT_FILE = 'golfnow_websites_checkpoint.json'

def domain_of(url):
    try:
        d = urlparse(url).netloc.lower()
        # strip www.
        if d.startswith('www.'):
            d = d[4:]
        return d
    except:
        return ''

def is_skip_domain(url):
    d = domain_of(url)
    return any(d == s or d.endswith('.' + s) for s in SKIP_DOMAINS)

def extract_google_urls(html):
    """Extract result URLs from Google search HTML."""
    urls = []
    # Google wraps results in <a href="/url?q=REAL_URL&..."> or direct hrefs
    for match in re.finditer(r'/url\?q=(https?://[^&"]+)', html):
        url = unquote(match.group(1))
        if not is_skip_domain(url):
            urls.append(url)
    # Also try direct href patterns
    for match in re.finditer(r'<a[^>]+href="(https?://[^"]+)"', html):
        url = match.group(1)
        if not is_skip_domain(url) and 'google' not in url:
            urls.append(url)
    # Dedupe preserving order
    seen = set()
    deduped = []
    for u in urls:
        d = domain_of(u)
        if d not in seen:
            seen.add(d)
            deduped.append(u)
    return deduped

async def google_search(client, query):
    """Search Google and return first non-aggregator URL."""
    try:
        resp = await client.get(
            'https://www.google.com/search',
            params={'q': query, 'num': 10},
            timeout=12.0,
            follow_redirects=True,
        )
        if resp.status_code == 200:
            urls = extract_google_urls(resp.text)
            if urls:
                return urls[0]
        elif resp.status_code == 429:
            print("  ⚠ Google rate limited, sleeping 60s...")
            await asyncio.sleep(60)
    except Exception as e:
        print(f"  Error: {e}")
    return None

def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE) as f:
            return json.load(f)
    return {}

def save_checkpoint(data):
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump(data, f, indent=2)

async def process_courses(courses, resume=False):
    results = load_checkpoint() if resume else {}

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    }

    found = sum(1 for v in results.values() if v)
    processed = 0

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        for i, course in enumerate(courses):
            fid = str(course['facility_id'])
            if fid in results:
                continue

            name = course['name']
            city = course.get('city', '')
            state = course.get('state', '')

            query = f'{name} {city} {state} golf course official site'
            print(f"[{i+1}/{len(courses)}] {name} ({city}, {state})")

            url = await google_search(client, query)

            if url:
                # Clean up - just keep the homepage
                parsed = urlparse(url)
                clean = f"{parsed.scheme}://{parsed.netloc}"
                # Keep path if it's short and meaningful (like /golf)
                path = parsed.path.rstrip('/')
                if path and len(path) < 30 and path.count('/') <= 2:
                    clean = f"{parsed.scheme}://{parsed.netloc}{path}"
                results[fid] = clean
                found += 1
                print(f"  ✓ {clean}")
            else:
                results[fid] = None
                print(f"  ✗ not found")

            processed += 1
            if processed % 25 == 0:
                save_checkpoint(results)
                print(f"  --- Checkpoint: {found} found so far ---")

            # ~2.5s between requests to avoid Google rate limits
            await asyncio.sleep(2.5)

    save_checkpoint(results)
    return results

def generate_output(results):
    lines = ["GOLFNOW_COURSES = ["]
    added = 0

    for course in GOLFNOW_COURSES:
        fid = str(course['facility_id'])
        url = results.get(fid)

        parts = [
            f"'facility_id': {course['facility_id']}",
            f"'name': {repr(course['name'])}",
            f"'state': {repr(course.get('state', ''))}",
            f"'city': {repr(course.get('city', ''))}",
            f"'latitude': {course.get('latitude', 0)}",
            f"'longitude': {course.get('longitude', 0)}",
        ]
        if url:
            parts.append(f"'booking_url': {repr(url)}")
            added += 1

        lines.append(f"    {{{', '.join(parts)}}},")

    lines.append("]")

    outfile = 'courses_golfnow_with_urls.py'
    with open(outfile, 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print(f"\nWrote {outfile}: {added}/{len(GOLFNOW_COURSES)} courses with booking_url")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int)
    parser.add_argument('--state', type=str)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--generate', action='store_true', help='Generate output from existing checkpoint')
    args = parser.parse_args()

    if args.generate:
        results = load_checkpoint()
        if not results:
            print("No checkpoint found.")
            return
        generate_output(results)
        return

    courses = GOLFNOW_COURSES
    if args.state:
        courses = [c for c in courses if c.get('state', '').upper() == args.state.upper()]
        print(f"Filtered to {len(courses)} courses in {args.state.upper()}")
    if args.limit:
        courses = courses[:args.limit]

    print(f"Processing {len(courses)} courses via Google search...")
    print(f"Rate: ~1 query per 2.5s = ~{len(courses)*2.5/60:.0f} min total")
    print()

    results = asyncio.run(process_courses(courses, resume=args.resume))
    found = sum(1 for v in results.values() if v)
    print(f"\nDone: {found}/{len(results)} courses have websites")
    generate_output(results)

if __name__ == '__main__':
    main()
