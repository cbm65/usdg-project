#!/usr/bin/env python3
"""
Find actual course websites for GolfNow courses via search engines.

Usage:
    python3 golfnow_website_finder_v4.py --limit 5 --debug
    python3 golfnow_website_finder_v4.py --state CO
    python3 golfnow_website_finder_v4.py
    python3 golfnow_website_finder_v4.py --resume
    python3 golfnow_website_finder_v4.py --generate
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
    'groupon.com', 'nextdoor.com', 'golfersdesk.com',
    'foreupsoftware.com', 'chronogolf.com', 'quick18.com',
    'duckduckgo.com', 'bing.com', 'yahoo.com',
    'niche.com', 'chamberofcommerce.com', 'manta.com',
    'golf.com', 'golfweek.com', 'golfchannel.com',
    'swingbyswing.com', 'grint.com', '18birdies.com',
}

CHECKPOINT_FILE = 'golfnow_websites_checkpoint.json'
DEBUG = False

def domain_of(url):
    try:
        d = urlparse(url).netloc.lower()
        if d.startswith('www.'):
            d = d[4:]
        return d
    except:
        return ''

def is_skip_domain(url):
    d = domain_of(url)
    return any(d == s or d.endswith('.' + s) for s in SKIP_DOMAINS)

def extract_urls_from_html(html):
    """Extract non-aggregator URLs from search result HTML."""
    urls = []
    # DDG lite: uddg= redirect param
    for m in re.finditer(r'uddg=(https?[^&"\']+)', html):
        urls.append(unquote(m.group(1)))
    # DDG: rel="nofollow" links
    for m in re.finditer(r'<a[^>]+rel="nofollow"[^>]+href="(https?://[^"]+)"', html):
        urls.append(unquote(m.group(1)))
    # Bing: <cite> tags contain display URLs, <a href> has actual links
    for m in re.finditer(r'<a[^>]+href="(https?://[^"]+)"[^>]*>', html):
        urls.append(m.group(1))
    # Dedupe, filter, preserve order
    seen = set()
    result = []
    for u in urls:
        d = domain_of(u)
        if d and d not in seen and not is_skip_domain(u):
            seen.add(d)
            result.append(u)
    return result

async def init_ddg_session(client):
    """Visit DDG homepage to establish cookies."""
    try:
        resp = await client.get('https://html.duckduckgo.com/html/', timeout=10)
        if DEBUG:
            print(f"  [debug] DDG init: status={resp.status_code} cookies={dict(client.cookies)}")
        return resp.status_code == 200
    except Exception as e:
        if DEBUG:
            print(f"  [debug] DDG init error: {e}")
        return False

async def search_ddg(client, query):
    """Search via DDG HTML form POST (like a real browser submit)."""
    try:
        resp = await client.post(
            'https://html.duckduckgo.com/html/',
            data={'q': query, 'b': '', 'kl': 'us-en'},
            timeout=12.0,
            follow_redirects=True,
        )
        if DEBUG:
            with open('ddg_debug.html', 'w') as f:
                f.write(resp.text)
            print(f"  [debug] DDG: status={resp.status_code} len={len(resp.text)}")

        if resp.status_code == 200 and len(resp.text) > 5000:
            urls = extract_urls_from_html(resp.text)
            if DEBUG and urls:
                print(f"  [debug] DDG urls: {urls[:3]}")
            if urls:
                return urls[0]
    except Exception as e:
        if DEBUG:
            print(f"  [debug] DDG error: {e}")
    return None

async def search_bing(client, query):
    """Fallback: search via Bing."""
    try:
        resp = await client.get(
            'https://www.bing.com/search',
            params={'q': query},
            timeout=12.0,
            follow_redirects=True,
        )
        if DEBUG:
            with open('bing_debug.html', 'w') as f:
                f.write(resp.text)
            print(f"  [debug] Bing: status={resp.status_code} len={len(resp.text)}")

        if resp.status_code == 200:
            urls = extract_urls_from_html(resp.text)
            if DEBUG and urls:
                print(f"  [debug] Bing urls: {urls[:3]}")
            if urls:
                return urls[0]
    except Exception as e:
        if DEBUG:
            print(f"  [debug] Bing error: {e}")
    return None

def clean_url(url):
    parsed = urlparse(url)
    path = parsed.path.rstrip('/')
    if path and len(path) < 30 and path.count('/') <= 2:
        return f"{parsed.scheme}://{parsed.netloc}{path}"
    return f"{parsed.scheme}://{parsed.netloc}"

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
    found = sum(1 for v in results.values() if v)
    processed = 0

    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',

    }

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        # Init DDG session
        print("Initializing search session...")
        await init_ddg_session(client)
        await asyncio.sleep(1)

        for i, course in enumerate(courses):
            fid = str(course['facility_id'])
            if fid in results:
                continue

            name = course['name']
            city = course.get('city', '')
            state = course.get('state', '')
            query = f'{name} {city} {state} golf course official site'

            print(f"[{i+1}/{len(courses)}] {name} ({city}, {state})")

            # Try DDG first, then Bing
            url = await search_ddg(client, query)
            if not url:
                await asyncio.sleep(1)
                url = await search_bing(client, query)

            if url:
                clean = clean_url(url)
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
    global DEBUG
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int)
    parser.add_argument('--state', type=str)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--generate', action='store_true')
    parser.add_argument('--debug', action='store_true')
    args = parser.parse_args()
    DEBUG = args.debug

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

    print(f"Processing {len(courses)} courses...")
    print(f"ETA: ~{len(courses)*2.5/60:.0f} min\n")

    results = asyncio.run(process_courses(courses, resume=args.resume))
    found = sum(1 for v in results.values() if v)
    print(f"\nDone: {found}/{len(results)} courses have websites")
    generate_output(results)

if __name__ == '__main__':
    main()
