#!/usr/bin/env python3
"""
Club Prophet V5 full discovery.
1. Queries crt.sh certificate transparency logs for all *.cps.golf subdomains
2. Hits GetAllOptions/{subdomain} to extract websiteid + siteid
3. Hits OnlineCourses to get course names, holes, active status
4. Outputs JSON and a ready-to-use courses_clubprophet.py

Usage: python3 discover_clubprophet_full.py
       python3 discover_clubprophet_full.py --output courses_clubprophet.py
"""
import requests
import json
import sys
import time
import re

API_KEY = "8ea2914e-cac2-48a7-a3e5-e0f41350bf3a"
NIL_UUID = "00000000-0000-0000-0000-000000000000"

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json",
})


def make_headers(websiteid=NIL_UUID, siteid=1):
    return {
        "x-apikey": API_KEY,
        "x-websiteid": websiteid,
        "x-siteid": str(siteid),
        "x-componentid": "1",
        "x-moduleid": "7",
        "x-productid": "1",
        "x-terminalid": "3",
        "x-ismobile": "false",
        "x-timezone-offset": "420",
        "x-timezoneid": "America/Denver",
    }


def discover_subdomains():
    """Find all *.cps.golf subdomains via certificate transparency logs."""
    print("Step 1: Querying crt.sh for *.cps.golf certificates...", file=sys.stderr)
    subdomains = set()

    try:
        resp = SESSION.get(
            "https://crt.sh/?q=%.cps.golf&output=json",
            timeout=30,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        if resp.status_code == 200:
            certs = resp.json()
            for cert in certs:
                name = cert.get("name_value", "")
                for line in name.split("\n"):
                    line = line.strip().lower()
                    if line.endswith(".cps.golf") and "*" not in line:
                        sub = line.replace(".cps.golf", "")
                        if sub and "." not in sub:
                            subdomains.add(sub)
            print(f"  Found {len(subdomains)} subdomains from crt.sh", file=sys.stderr)
        else:
            print(f"  crt.sh returned {resp.status_code}", file=sys.stderr)
    except Exception as e:
        print(f"  crt.sh error: {e}", file=sys.stderr)

    # Also try common_name field
    try:
        resp2 = SESSION.get(
            "https://crt.sh/?q=cps.golf&output=json",
            timeout=30,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        if resp2.status_code == 200:
            for cert in resp2.json():
                for field in ["common_name", "name_value"]:
                    name = cert.get(field, "")
                    for line in name.split("\n"):
                        line = line.strip().lower()
                        if line.endswith(".cps.golf") and "*" not in line:
                            sub = line.replace(".cps.golf", "")
                            if sub and "." not in sub:
                                subdomains.add(sub)
    except:
        pass

    # Remove known non-course subdomains
    ignore = {"www", "mail", "api", "app", "portal", "admin", "test", "dev",
              "staging", "ccm", "redirectportal", "cpsonline", "cpsmobile"}
    subdomains -= ignore

    print(f"  Total unique subdomains: {len(subdomains)}", file=sys.stderr)
    return sorted(subdomains)


def get_site_config(subdomain):
    """Extract websiteid + siteid via GetAllOptions."""
    base = f"https://{subdomain}.cps.golf/onlineres/onlineapi/api/v1/onlinereservation"
    try:
        resp = SESSION.get(
            f"{base}/GetAllOptions/{subdomain}",
            params={"version": "25.1.9.61297", "product": "3"},
            headers=make_headers(),
            timeout=15,
        )
        if resp.status_code != 200:
            return None, f"HTTP {resp.status_code}"
        data = resp.json()

        websiteid = data.get("webSiteId") or data.get("reservationOptions", {}).get("webSiteId")
        siteid = data.get("reservationOptions", {}).get("siteId", 1)
        opts = data.get("reservationOptions", {})
        site_info = {
            "websiteid": websiteid,
            "siteid": siteid,
            "banner": opts.get("bannerText", ""),
            "address": opts.get("clubAddress", ""),
            "timezone": "",
        }

        if not websiteid or websiteid == NIL_UUID:
            return None, "no websiteid"
        return site_info, None
    except Exception as e:
        return None, str(e)


def get_courses(subdomain, websiteid, siteid):
    """Get course list via OnlineCourses endpoint."""
    base = f"https://{subdomain}.cps.golf/onlineres/onlineapi/api/v1/onlinereservation"
    try:
        resp = SESSION.get(
            f"{base}/OnlineCourses",
            headers=make_headers(websiteid, siteid),
            timeout=15,
        )
        if resp.status_code != 200:
            return []
        courses = resp.json()
        if not isinstance(courses, list):
            return []
        return [
            {
                "id": c["courseId"],
                "name": c["courseName"].strip(),
                "holes": c.get("holes", 18),
                "active": c.get("active", True),
                "timezone": c.get("timezoneId", ""),
            }
            for c in courses
        ]
    except:
        return []


def guess_city_state(address, banner):
    """Try to extract city/state from address or banner text."""
    # Address format: "5710 Arapahoe Ave. Boulder, CO 80303"
    if address:
        m = re.search(r',?\s*([A-Za-z\s]+),\s*([A-Z]{2})\s*\d{5}', address)
        if m:
            return m.group(1).strip(), m.group(2)
        m = re.search(r'([A-Za-z\s]+),\s*([A-Z]{2})', address)
        if m:
            return m.group(1).strip(), m.group(2)
    # Banner format: "Flatirons Golf Course - Boulder, CO"
    if banner:
        m = re.search(r'-\s*([A-Za-z\s]+),\s*([A-Z]{2})', banner)
        if m:
            return m.group(1).strip(), m.group(2)
    return "", ""


def main():
    output_file = None
    for i, arg in enumerate(sys.argv[1:]):
        if arg == "--output" and i + 1 < len(sys.argv) - 1:
            output_file = sys.argv[i + 2]

    # Step 1: Find subdomains
    subdomains = discover_subdomains()
    if not subdomains:
        print("No subdomains found. Exiting.", file=sys.stderr)
        sys.exit(1)

    # Step 2: Probe each subdomain
    print(f"\nStep 2: Probing {len(subdomains)} subdomains...\n", file=sys.stderr)
    results = []
    errors = 0

    for i, sub in enumerate(subdomains):
        print(f"  [{i+1}/{len(subdomains)}] {sub}.cps.golf ... ", file=sys.stderr, end="", flush=True)

        config, err = get_site_config(sub)
        if not config:
            print(f"✗ {err}", file=sys.stderr)
            errors += 1
            # Rate limit protection
            if errors > 5 and errors % 5 == 0:
                time.sleep(2)
            continue

        courses = get_courses(sub, config["websiteid"], config["siteid"])
        city, state = guess_city_state(config.get("address", ""), config.get("banner", ""))
        tz = courses[0]["timezone"] if courses else ""

        site_result = {
            "subdomain": sub,
            "websiteid": config["websiteid"],
            "siteid": config["siteid"],
            "banner": config.get("banner", ""),
            "address": config.get("address", ""),
            "city": city,
            "state": state,
            "timezone": tz,
            "courses": courses,
        }
        results.append(site_result)

        active = [c for c in courses if c.get("active", True)]
        names = ", ".join(f"{c['name']} ({c['holes']}h)" for c in active) or "(no active courses)"
        loc = f" [{city}, {state}]" if city else ""
        print(f"✓{loc} {names}", file=sys.stderr)

        # Be nice to their servers
        time.sleep(0.5)

    # Summary
    total_sites = len(results)
    total_courses = sum(len(r["courses"]) for r in results)
    active_courses = sum(len([c for c in r["courses"] if c.get("active", True)]) for r in results)
    print(f"\n{'='*60}", file=sys.stderr)
    print(f"Found {total_sites} V5 sites, {total_courses} courses ({active_courses} active)", file=sys.stderr)
    print(f"{'='*60}\n", file=sys.stderr)

    # Output JSON
    print(json.dumps(results, indent=2))

    # Optionally write courses_clubprophet.py
    if output_file:
        write_courses_file(results, output_file)


def write_courses_file(results, filename):
    """Generate a courses_clubprophet.py file from discovery results."""
    lines = [
        '# Club Prophet Systems (CPS) V5 courses',
        '# Auto-discovered via certificate transparency + GetAllOptions endpoint',
        f'# Generated: {time.strftime("%Y-%m-%d %H:%M:%S")}',
        '',
        'CLUBPROPHET_API_KEY = "8ea2914e-cac2-48a7-a3e5-e0f41350bf3a"',
        '',
        'CLUBPROPHET_COURSES = [',
    ]

    for site in sorted(results, key=lambda s: (s.get("state", ""), s.get("city", ""), s["subdomain"])):
        active_courses = [c for c in site["courses"] if c.get("active", True)]
        if not active_courses and not site.get("city"):
            # Skip sites with no courses and no location info
            continue

        loc = f"{site['city']}, {site['state']}" if site.get("city") else site["subdomain"]
        lines.append(f"    # {loc}")

        if active_courses:
            for c in active_courses:
                lines.append("    {")
                lines.append(f'        "subdomain": "{site["subdomain"]}",')
                lines.append(f'        "websiteid": "{site["websiteid"]}",')
                lines.append(f'        "siteid": {site["siteid"]},')
                lines.append(f'        "course_ids": [{c["id"]}],')
                lines.append(f'        "course_id": {c["id"]},')
                lines.append(f'        "name": "{c["name"]}",')
                lines.append(f'        "city": "{site.get("city", "")}",')
                lines.append(f'        "state": "{site.get("state", "")}",')
                lines.append(f'        "timezone": "{c.get("timezone") or site.get("timezone", "America/Denver")}",')
                lines.append("    },")
        else:
            # Site discovered but no active courses (seasonal)
            lines.append("    {")
            lines.append(f'        "subdomain": "{site["subdomain"]}",')
            lines.append(f'        "websiteid": "{site["websiteid"]}",')
            lines.append(f'        "siteid": {site["siteid"]},')
            lines.append(f'        "course_ids": [1],')
            lines.append(f'        "name": "{site.get("banner") or site["subdomain"]}",')
            lines.append(f'        "city": "{site.get("city", "")}",')
            lines.append(f'        "state": "{site.get("state", "")}",')
            lines.append(f'        "timezone": "{site.get("timezone", "America/Denver")}",')
            lines.append("    },")

    lines.append("]")
    lines.append("")

    with open(filename, "w") as f:
        f.write("\n".join(lines))
    print(f"Wrote {filename}", file=sys.stderr)


if __name__ == "__main__":
    main()
