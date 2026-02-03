#!/usr/bin/env python3
"""
Discover all Quick18/Sagacity golf courses via certificate transparency logs,
then probe each to extract course name, address, phone, and booking URL.

Usage:
    python3 quick18_discovery.py              # Full discovery + probe
    python3 quick18_discovery.py --probe-only # Skip crt.sh, just probe from cached subdomains
    python3 quick18_discovery.py --resume     # Resume probing from checkpoint
"""

import httpx
import asyncio
import json
import re
import sys
import os
import argparse
from datetime import datetime

CRTSH_URL = "https://crt.sh/?q=%.quick18.com&output=json"
SUBDOMAINS_FILE = "quick18_subdomains.json"
CHECKPOINT_FILE = "quick18_checkpoint.json"
OUTPUT_FILE = "quick18_courses_found.json"

# Subdomains that aren't courses
SKIP_SUBDOMAINS = {
    'www', 'api', 'app', 'admin', 'mail', 'smtp', 'ftp', 'ns1', 'ns2',
    'staging', 'dev', 'test', 'demo', 'beta', 'sandbox', 'cdn', 'static',
    'book', 'portal', 'dashboard', 'login', 'auth', 'support', 'help',
    'docs', 'status', 'monitor', 'metrics', '',
}

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))


async def fetch_subdomains():
    """Get all *.quick18.com subdomains from certificate transparency logs."""
    print("Fetching subdomains from crt.sh...")
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(CRTSH_URL)
        if resp.status_code != 200:
            print(f"crt.sh returned {resp.status_code}")
            return []

        entries = resp.json()
        subdomains = set()
        for entry in entries:
            name = entry.get('common_name', '') or entry.get('name_value', '')
            # Can have multiple names separated by newlines
            for n in name.split('\n'):
                n = n.strip().lower()
                if n.endswith('.quick18.com'):
                    sub = n.replace('.quick18.com', '')
                    # Strip wildcard
                    sub = sub.lstrip('*').lstrip('.')
                    if sub and sub not in SKIP_SUBDOMAINS:
                        subdomains.add(sub)

        subdomains = sorted(subdomains)
        print(f"Found {len(subdomains)} unique subdomains")

        with open(SUBDOMAINS_FILE, 'w') as f:
            json.dump(subdomains, f, indent=2)

        return subdomains


def load_subdomains():
    if os.path.exists(SUBDOMAINS_FILE):
        with open(SUBDOMAINS_FILE) as f:
            return json.load(f)
    return []


def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE) as f:
            return json.load(f)
    return {}


def save_checkpoint(data):
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump(data, f, indent=2)


def parse_course_page(html, subdomain):
    """Extract course details from Quick18 booking page HTML."""
    course = {
        'subdomain': subdomain,
        'booking_url': f"https://{subdomain}.quick18.com/teetimes/searchmatrix",
    }

    # Course name: usually in first <h1>, or in the page title, or bold text near top
    # Quick18 pages have the name + address in a specific layout
    # Pattern: "Course Name\n\nAddress\nCity, ST ZIP\n\n(XXX) XXX-XXXX"

    # Try title tag
    title_m = re.search(r'<title>([^<]+)</title>', html, re.IGNORECASE)
    if title_m:
        title = title_m.group(1).strip()
        # Remove " - Search" or " - Tee Times" suffix
        title = re.sub(r'\s*[-–]\s*(Search|Tee Times?|Book).*', '', title, flags=re.IGNORECASE)
        if title and title.lower() != 'search':
            course['name'] = title.strip()

    # Look for address block - Quick18 pages typically have:
    # <div> or text block with name, address, city/state/zip, phone
    # Usually structured as lines separated by <br> or in divs

    # Try to find address pattern: Street\nCity, ST ZIP
    addr_pattern = r'(\d+\s+[A-Za-z0-9\s\.]+(?:St|Street|Rd|Road|Dr|Drive|Ave|Avenue|Blvd|Boulevard|Way|Ln|Lane|Pkwy|Parkway|Ct|Court|Pl|Place|Cir|Circle|Hwy|Highway|Trail|Trl)[.\s]*)\s*(?:<br\s*/?>|\n)\s*([A-Za-z\s]+),\s*([A-Z]{2})\s+(\d{5})'
    addr_m = re.search(addr_pattern, html, re.IGNORECASE)
    if addr_m:
        course['address'] = addr_m.group(1).strip()
        course['city'] = addr_m.group(2).strip()
        course['state'] = addr_m.group(3).upper()
        course['zip'] = addr_m.group(4)

    # Simpler city/state pattern if full address not found
    if 'city' not in course:
        cs_m = re.search(r'([A-Za-z\s]+),\s*([A-Z]{2})\s+(\d{5})', html)
        if cs_m:
            course['city'] = cs_m.group(1).strip()
            course['state'] = cs_m.group(2).upper()
            course['zip'] = cs_m.group(3)

    # Phone number
    phone_m = re.search(r'\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}', html)
    if phone_m:
        course['phone'] = phone_m.group(0)

    # Course name from the page body if not from title
    # Quick18 pages often have the name as prominent text before address
    if 'name' not in course or course['name'].lower() == 'search':
        # Look for text before address that could be course name
        name_patterns = [
            r'<(?:h[123]|strong|b)[^>]*>([^<]{5,60}(?:Golf|Country|Club|Course|Links|Resort|Greens|Municipal|Ranch|Creek|Park|Field|Dunes)[\w\s]*)</(?:h[123]|strong|b)>',
        ]
        for pat in name_patterns:
            nm = re.search(pat, html, re.IGNORECASE)
            if nm:
                course['name'] = nm.group(1).strip()
                break

    # If still no name, use subdomain as fallback
    if 'name' not in course:
        course['name'] = subdomain.replace('-', ' ').title()

    return course


async def probe_subdomain(client, subdomain):
    """Fetch a Quick18 subdomain and extract course info."""
    url = f"https://{subdomain}.quick18.com/teetimes/searchmatrix"
    try:
        resp = await client.get(url, timeout=12.0, follow_redirects=True)
        if resp.status_code == 200 and 'quick18' in resp.text.lower():
            return parse_course_page(resp.text, subdomain)
        elif resp.status_code == 200:
            # Page exists but might not be Quick18 booking
            return parse_course_page(resp.text, subdomain)
    except Exception as e:
        pass

    # Try base URL
    try:
        url2 = f"https://{subdomain}.quick18.com/"
        resp = await client.get(url2, timeout=10.0, follow_redirects=True)
        if resp.status_code == 200:
            return parse_course_page(resp.text, subdomain)
    except:
        pass

    return None


async def probe_all(subdomains, resume=False):
    """Probe all subdomains for course details."""
    results = load_checkpoint() if resume else {}
    found = sum(1 for v in results.values() if v)
    processed = 0

    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    }

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        for i, sub in enumerate(subdomains):
            if sub in results:
                continue

            print(f"[{i+1}/{len(subdomains)}] {sub}.quick18.com", end='')

            course = await probe_subdomain(client, sub)

            if course and 'name' in course:
                results[sub] = course
                found += 1
                city = course.get('city', '?')
                state = course.get('state', '?')
                print(f"  ✓ {course['name']} ({city}, {state})")
            else:
                results[sub] = None
                print(f"  ✗")

            processed += 1
            if processed % 25 == 0:
                save_checkpoint(results)
                print(f"  --- Checkpoint: {found} courses found ---")

            await asyncio.sleep(0.5)  # Quick18 is our friend, be gentle

    save_checkpoint(results)
    return results


def generate_courses_file(results):
    """Generate courses_quick18.py from probe results."""
    courses = []
    for sub, data in sorted(results.items()):
        if not data:
            continue
        courses.append(data)

    # Sort by state then name
    courses.sort(key=lambda c: (c.get('state', 'ZZ'), c.get('name', '')))

    lines = ["QUICK18_COURSES = ["]
    for c in courses:
        parts = [
            f"'name': {repr(c['name'])}",
            f"'subdomain': {repr(c['subdomain'])}",
        ]
        if c.get('city'):
            parts.append(f"'city': {repr(c['city'])}")
        if c.get('state'):
            parts.append(f"'state': {repr(c['state'])}")
        parts.append(f"'booking_url': {repr(c['booking_url'])}")
        if c.get('phone'):
            parts.append(f"'phone': {repr(c['phone'])}")

        lines.append(f"    {{{', '.join(parts)}}},")

    lines.append("]")

    outfile = 'courses_quick18.py'
    with open(outfile, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(f"\nWrote {outfile} with {len(courses)} courses")

    # Also save as JSON for inspection
    with open(OUTPUT_FILE, 'w') as f:
        json.dump(courses, f, indent=2)
    print(f"Wrote {OUTPUT_FILE}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--probe-only', action='store_true', help='Skip crt.sh, use cached subdomains')
    parser.add_argument('--resume', action='store_true', help='Resume probing from checkpoint')
    parser.add_argument('--generate', action='store_true', help='Just generate output from checkpoint')
    parser.add_argument('--limit', type=int, help='Limit number of subdomains to probe')
    args = parser.parse_args()

    if args.generate:
        results = load_checkpoint()
        if not results:
            print("No checkpoint found.")
            return
        generate_courses_file(results)
        return

    # Step 1: Get subdomains
    if args.probe_only or args.resume:
        subdomains = load_subdomains()
        if not subdomains:
            print("No cached subdomains found. Run without --probe-only first.")
            return
    else:
        subdomains = asyncio.run(fetch_subdomains())
        if not subdomains:
            print("No subdomains found.")
            return

    if args.limit:
        subdomains = subdomains[:args.limit]

    print(f"\nProbing {len(subdomains)} subdomains...")
    print(f"ETA: ~{len(subdomains)*0.5/60:.0f} min\n")

    # Step 2: Probe each
    results = asyncio.run(probe_all(subdomains, resume=args.resume))
    found = sum(1 for v in results.values() if v)
    print(f"\nDone: {found} active courses out of {len(results)} subdomains")

    # Step 3: Generate output
    generate_courses_file(results)


if __name__ == '__main__':
    main()
