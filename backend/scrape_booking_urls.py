"""
Scrape direct booking URLs from GolfNow facility pages.

GolfNow facility pages often contain a "Visit Course Website" or "Book Now"
link pointing to the course's own booking system. This script finds those
URLs and adds them as booking_url to our course data.

Usage:
    python scrape_booking_urls.py              # scrape all GolfNow courses
    python scrape_booking_urls.py --state CO   # scrape only CO courses
    python scrape_booking_urls.py --dry-run    # preview without writing
"""

import httpx
import re
import json
import asyncio
import argparse
import time
from courses_golfnow import GOLFNOW_COURSES

GOLFNOW_BASE = "https://www.golfnow.com"

async def get_facility_page(client, facility_id, name):
    """Fetch a GolfNow facility page and extract the course's own website URL."""
    slug = name.lower().replace("'", "").replace("&", "and")
    slug = re.sub(r'[^a-z0-9]+', '-', slug).strip('-')
    url = f"{GOLFNOW_BASE}/tee-times/facility/{facility_id}-{slug}/search"

    try:
        resp = await client.get(url, timeout=15.0, follow_redirects=True)
        if resp.status_code != 200:
            print(f"  [{resp.status_code}] {name}")
            return None

        html = resp.text

        # Look for course website links — common patterns on GolfNow pages:
        # 1. "courseWebsiteUrl":"https://..."
        website_match = re.search(r'"courseWebsiteUrl"\s*:\s*"([^"]+)"', html)
        if website_match:
            return website_match.group(1)

        # 2. "websiteUrl":"https://..."
        website_match = re.search(r'"websiteUrl"\s*:\s*"([^"]+)"', html)
        if website_match:
            return website_match.group(1)

        # 3. Link with "Visit Course Website" text
        website_match = re.search(r'href="(https?://[^"]+)"[^>]*>\s*Visit\s+Course\s+Website', html, re.I)
        if website_match:
            return website_match.group(1)

        # 4. data-course-website or similar attribute
        website_match = re.search(r'data-(?:course-)?website(?:-url)?="(https?://[^"]+)"', html, re.I)
        if website_match:
            return website_match.group(1)

        # 5. og:see_also or canonical external link
        website_match = re.search(r'<meta[^>]+property="og:see_also"[^>]+content="(https?://[^"]+)"', html, re.I)
        if website_match:
            return website_match.group(1)

        return None

    except Exception as e:
        print(f"  [ERROR] {name}: {e}")
        return None


async def scrape_batch(courses, batch_size=5, delay=1.0):
    """Scrape courses in batches to be respectful of rate limits."""
    results = {}

    async with httpx.AsyncClient(
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    ) as client:
        for i in range(0, len(courses), batch_size):
            batch = courses[i:i + batch_size]
            tasks = [
                get_facility_page(client, c['facility_id'], c['name'])
                for c in batch
            ]
            urls = await asyncio.gather(*tasks)

            for course, url in zip(batch, urls):
                if url:
                    results[course['facility_id']] = url
                    print(f"  ✓ {course['name']}: {url}")

            done = min(i + batch_size, len(courses))
            print(f"  Progress: {done}/{len(courses)}")

            if i + batch_size < len(courses):
                await asyncio.sleep(delay)

    return results


def update_courses_file(booking_urls):
    """Read courses_golfnow.py, add booking_url fields, and write it back."""
    with open('courses_golfnow.py', 'r') as f:
        content = f.read()

    updated = 0
    for fid, url in booking_urls.items():
        # Find the dict line with this facility_id and add booking_url
        pattern = rf"('facility_id': {fid},)"
        replacement = f"'facility_id': {fid}, 'booking_url': '{url}',"
        new_content = re.sub(pattern, replacement, content)
        if new_content != content:
            content = new_content
            updated += 1

    with open('courses_golfnow.py', 'w') as f:
        f.write(content)

    print(f"\nUpdated {updated} courses with booking URLs")


async def main():
    parser = argparse.ArgumentParser(description='Scrape direct booking URLs from GolfNow')
    parser.add_argument('--state', type=str, help='Only scrape courses in this state (e.g. CO)')
    parser.add_argument('--dry-run', action='store_true', help='Preview without writing changes')
    parser.add_argument('--batch-size', type=int, default=5, help='Concurrent requests per batch')
    parser.add_argument('--delay', type=float, default=1.0, help='Delay between batches in seconds')
    parser.add_argument('--debug', action='store_true', help='Dump HTML from first course for inspection')
    args = parser.parse_args()

    courses = GOLFNOW_COURSES
    if args.state:
        courses = [c for c in courses if c.get('state', '').upper() == args.state.upper()]

    # Skip courses that already have a booking_url
    courses = [c for c in courses if not c.get('booking_url')]

    if args.debug and courses:
        c = courses[0]
        slug = c['name'].lower().replace("'", "").replace("&", "and")
        slug = re.sub(r'[^a-z0-9]+', '-', slug).strip('-')
        url = f"https://www.golfnow.com/tee-times/facility/{c['facility_id']}-{slug}/search"
        print(f"Fetching: {url}")
        import httpx
        resp = httpx.get(url, follow_redirects=True, timeout=15.0, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml",
        })
        print(f"Status: {resp.status_code}, Length: {len(resp.text)}")
        # Save to file for inspection
        with open('/tmp/golfnow_debug.html', 'w') as f:
            f.write(resp.text)
        print("Saved full HTML to /tmp/golfnow_debug.html")

        # Look for JSON-LD structured data (schema.org)
        ld_blocks = re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', resp.text, re.DOTALL)
        if ld_blocks:
            print(f"\nJSON-LD blocks found: {len(ld_blocks)}")
            for i, block in enumerate(ld_blocks):
                print(f"\n--- Block {i+1} ---")
                try:
                    data = json.loads(block)
                    print(json.dumps(data, indent=2)[:2000])
                except:
                    print(block[:1000])

        # Look for any "website" or "url" mentions near course name
        url_mentions = re.findall(r'.{0,50}(?:website|courseUrl|course_url|booking_url|book_url).{0,100}', resp.text, re.I)
        if url_mentions:
            print(f"\nURL mentions ({len(url_mentions)}):")
            for m in url_mentions[:10]:
                print(f"  {m.strip()}")

        # Look for any data attributes with URLs
        data_urls = re.findall(r'data-[a-z-]+=["\'](https?://[^"\']+)["\']', resp.text, re.I)
        external_data = [u for u in set(data_urls) if 'golfnow' not in u.lower()]
        if external_data:
            print(f"\nExternal data-attribute URLs ({len(external_data)}):")
            for u in sorted(external_data):
                print(f"  {u}")

        return

    print(f"Scraping {len(courses)} GolfNow courses...")
    booking_urls = await scrape_batch(courses, batch_size=args.batch_size, delay=args.delay)

    print(f"\nFound {len(booking_urls)} direct booking URLs out of {len(courses)} courses")

    if booking_urls and not args.dry_run:
        update_courses_file(booking_urls)
    elif args.dry_run:
        print("\n[DRY RUN] Would update these courses:")
        for fid, url in booking_urls.items():
            name = next((c['name'] for c in GOLFNOW_COURSES if c['facility_id'] == fid), '?')
            print(f"  {name}: {url}")


if __name__ == '__main__':
    asyncio.run(main())
