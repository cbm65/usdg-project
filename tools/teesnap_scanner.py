#!/usr/bin/env python3
"""
Teesnap Course Discovery Scanner

Teesnap courses use subdomains: [course].teesnap.net
Each page embeds a `property = {...}` JSON with course IDs, name, state, etc.
The API requires an XSRF-TOKEN cookie (set on first page load).
"""

import requests
import json
import re
import argparse
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

# Known Teesnap subdomains (discovered via web search)
KNOWN_SUBDOMAINS = [
    "lakehavasu",
    "golfpagosa",
    "sandyburr",
    "eaglecreekgolfclub",
    "foxhollowpa",
    "willowcreekgolfclub",
    "golfedmond",
    "stoneridgegc",
    "marshfieldccwi",
    "cityofmadisongolf",
    "healdsburg",
    "bartramtrail",
    "territorygc",
    "sewanee",
    "pointgolfclub",
    "palmergc",
    "sunsetridge",
]


def scan_subdomain(subdomain: str, test_date: str) -> list[dict] | None:
    """Scan a single subdomain, return list of courses found."""
    url = f"https://{subdomain}.teesnap.net/"

    try:
        session = requests.Session()
        resp = session.get(url, headers=HEADERS, timeout=15)

        if resp.status_code != 200:
            return None

        html = resp.text

        # Extract property JSON from page
        match = re.search(r'property\s*=\s*(\{.*?\});\s*\n', html, re.DOTALL)
        if not match:
            match = re.search(r'var\s+property\s*=\s*(\{.*?\});\s*var', html, re.DOTALL)
        if not match:
            return None

        try:
            prop = json.loads(match.group(1))
        except json.JSONDecodeError:
            return None

        property_name = prop.get("name", subdomain)
        state = prop.get("address_region")
        city = prop.get("address_city", "")
        courses = prop.get("courses", [])

        if not courses:
            return None

        # Get XSRF token from cookies
        xsrf_token = session.cookies.get("XSRF-TOKEN", "")

        api_headers = {
            "Accept": "application/json",
            "Referer": url,
            "User-Agent": HEADERS["User-Agent"],
        }
        if xsrf_token:
            api_headers["X-XSRF-TOKEN"] = xsrf_token

        results = []
        for course in courses:
            course_id = course.get("id")
            course_name = course.get("name", "")

            # If property has multiple courses, include course name
            if len(courses) > 1:
                display_name = f"{property_name} - {course_name}"
            else:
                display_name = property_name

            # Test tee times
            api_url = f"https://{subdomain}.teesnap.net/customer-api/teetimes-day"
            params = {
                "course": course_id,
                "date": test_date,
                "players": 1,
                "holes": 18,
                "addons": "on",
            }

            tee_time_count = 0
            sample_price = 0

            try:
                api_resp = session.get(api_url, params=params, headers=api_headers, timeout=15)
                if api_resp.status_code == 200:
                    data = api_resp.json()
                    tee_times = data.get("teeTimes", {}).get("teeTimes", [])
                    tee_time_count = len(tee_times)

                    if tee_times and tee_times[0].get("prices"):
                        for p in tee_times[0]["prices"]:
                            if p.get("roundType") == "EIGHTEEN_HOLE":
                                sample_price = float(p.get("price", 0))
                                break
            except Exception:
                pass

            results.append({
                "subdomain": subdomain,
                "course_id": course_id,
                "name": display_name,
                "state": state,
                "city": city,
                "tee_times": tee_time_count,
                "sample_price": sample_price,
            })

        return results

    except Exception as e:
        return None


def main():
    parser = argparse.ArgumentParser(description="Teesnap Course Scanner")
    parser.add_argument("--subdomains", nargs="+", help="Subdomains to scan")
    parser.add_argument("--file", help="File with one subdomain per line")
    parser.add_argument("--workers", type=int, default=5, help="Parallel workers")
    parser.add_argument("--output", default="teesnap_courses.json", help="Output file")
    args = parser.parse_args()

    if args.file:
        with open(args.file) as f:
            subdomains = [line.strip() for line in f if line.strip()]
    else:
        subdomains = args.subdomains or KNOWN_SUBDOMAINS

    test_date = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")

    print("Teesnap Course Scanner")
    print("=" * 60)
    print(f"Scanning {len(subdomains)} subdomains")
    print(f"Test date: {test_date}")
    print(f"Workers: {args.workers}")
    print()

    all_courses = []

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(scan_subdomain, sub, test_date): sub
            for sub in subdomains
        }

        for future in as_completed(futures):
            subdomain = futures[future]
            results = future.result()

            if results:
                for r in results:
                    all_courses.append(r)
                    status = f"{r['tee_times']} times, ${r['sample_price']}" if r['tee_times'] else "no times (closed?)"
                    print(f"  ✓ {r['name']} ({r['state']}) [{r['subdomain']}.teesnap.net, course={r['course_id']}] - {status}")
            else:
                print(f"  ✗ {subdomain}.teesnap.net - not accessible")

    print()
    print("=" * 60)
    print(f"FOUND {len(all_courses)} COURSES across {len(set(c['subdomain'] for c in all_courses))} properties")
    print("=" * 60)

    # Save to JSON
    with open(args.output, "w") as f:
        json.dump(all_courses, f, indent=2)
    print(f"\nSaved to {args.output}")

    # Print Python format
    print("\n# Python format for courses_teesnap.py:")
    print("TEESNAP_COURSES = [")
    for c in sorted(all_courses, key=lambda x: x["name"]):
        state = f'"{c["state"]}"' if c["state"] else "None"
        print(f'    {{"subdomain": "{c["subdomain"]}", "course_id": {c["course_id"]}, "name": "{c["name"]}", "state": {state}}},')
    print("]")


if __name__ == "__main__":
    main()
