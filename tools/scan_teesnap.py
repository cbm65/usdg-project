#!/usr/bin/env python3
"""Scan Teesnap subdomains to discover course IDs and names."""
import httpx
import asyncio
import json
import re
from urllib.parse import unquote

NEW_SUBDOMAINS = [
    "meadowlakegolf","nngolfclub","hudsonohus","oceanagolfclub","theoaksgolfcourse",
    "greenoaksgc","golfbattleground","denisongolfclub","hollydotgolf","diablohillsgc",
    "worthingtonmanor","grinnell","chenangocommons","sandymeadows","greenharborgc",
    "blackwoodgc","mandanparks","chemawagolf","forsythgc","lakeforkgc",
    "osceolagolfcoursefl","golftheloaf","harborlinksgc","bransonhillsgolfclub","thelegendclubs",
    "golfprairiewinds","dogwoodlakesgc","hiddenhillsgc","edmundsongc","timberlake",
    "oldcapitalgolf","shakerrungolfclub","pinespringsgolf","sebringgolfclub","livingstonmunicipal",
    "adamsmunigolf","proctorgc","riversidegolfcourseme","moongolfclub","mccormickcreekgc",
    "perumunicipalgolfcourse","antelopevalleycountryclub","countryclubofsebring","wahkonsa",
    "lancastercountryclub","orleanscc","sandcanyoncc","parcountryclub","pineridgegolf",
    "kerrlakecountryclub",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
}

async def scan_subdomain(sub):
    try:
        async with httpx.AsyncClient(follow_redirects=True, headers=HEADERS, timeout=15.0) as client:
            r = await client.get(f"https://{sub}.teesnap.net/")
            if r.status_code != 200:
                return {"subdomain": sub, "status": r.status_code, "courses": []}
            html = r.text
            # Extract course data from the page HTML
            # Teesnap embeds course info in a JS config or select dropdown
            courses = []
            # Pattern 1: Look for course select options
            for m in re.finditer(r'value="(\d+)"[^>]*>\s*([^<]+)', html):
                cid, name = int(m.group(1)), m.group(2).strip()
                if cid > 0:
                    courses.append({"course_id": cid, "name": name})
            # Pattern 2: Look for JSON config with course info
            if not courses:
                for m in re.finditer(r'"courseId"\s*:\s*(\d+)', html):
                    cid = int(m.group(1))
                    courses.append({"course_id": cid, "name": "?"})
            # Pattern 3: Check the page title
            title = ""
            tm = re.search(r'<title>([^<]+)</title>', html)
            if tm:
                title = tm.group(1).strip().replace(" | Book a Tee Time", "").replace(" - Book a Tee Time", "").strip()
            # If we found courses with unknown names, use title
            for c in courses:
                if c["name"] == "?":
                    c["name"] = title or sub
            # If no courses found at all, try the API
            if not courses:
                token = client.cookies.get("XSRF-TOKEN")
                if token:
                    # Try common course IDs or use public-profile
                    pr = await client.get(
                        f"https://{sub}.teesnap.net/customer-api/public-profile",
                        params={"course": 1},
                        headers={"Accept": "application/json", "X-XSRF-TOKEN": unquote(token)},
                    )
                    # The page itself often has the course ID in the URL or body
                    pass
                courses.append({"course_id": 0, "name": title or sub, "note": "needs_manual_check"})
            return {"subdomain": sub, "status": 200, "title": title, "courses": courses}
    except Exception as e:
        return {"subdomain": sub, "status": "error", "error": str(e), "courses": []}

async def main():
    sem = asyncio.Semaphore(5)
    async def limited(sub):
        async with sem:
            result = await scan_subdomain(sub)
            status = result.get("status", "?")
            courses = result.get("courses", [])
            title = result.get("title", "")
            print(f"  {sub}: status={status}, courses={len(courses)}, title={title}")
            for c in courses:
                print(f"    -> id={c['course_id']} name={c['name']}")
            return result

    print(f"Scanning {len(NEW_SUBDOMAINS)} subdomains...")
    results = await asyncio.gather(*[limited(sub) for sub in NEW_SUBDOMAINS])
    
    # Save raw results
    with open("teesnap_scan_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to teesnap_scan_results.json")
    print(f"Working: {sum(1 for r in results if r.get('status') == 200)}/{len(results)}")

if __name__ == "__main__":
    asyncio.run(main())
