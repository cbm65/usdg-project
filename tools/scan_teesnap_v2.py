#!/usr/bin/env python3
"""Scan Teesnap subdomains to discover course IDs via HTML/JS parsing and API probing."""
import httpx
import asyncio
import json
import re
from urllib.parse import unquote

SUBDOMAINS = [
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

async def scan(sub):
    try:
        async with httpx.AsyncClient(follow_redirects=True, headers=HEADERS, timeout=20.0) as client:
            r = await client.get(f"https://{sub}.teesnap.net/")
            if r.status_code != 200:
                return {"subdomain": sub, "error": f"status {r.status_code}"}
            html = r.text

            # Extract title
            tm = re.search(r'<title>([^<]+)</title>', html)
            title = tm.group(1).strip().split("|")[0].split(" - Book")[0].strip() if tm else sub

            # Method 1: Find course IDs in JS - look for course= or courseId patterns
            course_ids = set()
            # Pattern: course=123 in URLs or JS
            for m in re.finditer(r'[?&]course=(\d+)', html):
                course_ids.add(int(m.group(1)))
            # Pattern: "course":123 or 'course':123 or courseId:123
            for m in re.finditer(r'["\']?course(?:Id)?["\']?\s*[:=]\s*(\d+)', html):
                cid = int(m.group(1))
                if cid > 0:
                    course_ids.add(cid)

            # Method 2: Fetch the JS app file to find course config
            if not course_ids:
                js_matches = re.findall(r'src="(/app/customer/_compile/prod/customer-[^"]+\.appy\.js)"', html)
                for js_path in js_matches:
                    jr = await client.get(f"https://{sub}.teesnap.net{js_path}", timeout=15.0)
                    if jr.status_code == 200:
                        js = jr.text
                        for m in re.finditer(r'[?&]course=(\d+)', js):
                            course_ids.add(int(m.group(1)))

            # Method 3: Probe the API with the XSRF token
            if not course_ids:
                token = client.cookies.get("XSRF-TOKEN")
                if token:
                    decoded = unquote(token)
                    # Try public-profile with no course param - some return default
                    pr = await client.get(
                        f"https://{sub}.teesnap.net/customer-api/public-profile",
                        headers={"Accept": "application/json", "X-XSRF-TOKEN": decoded,
                                 "Referer": f"https://{sub}.teesnap.net/"},
                        timeout=10.0,
                    )
                    if pr.status_code == 200:
                        try:
                            pdata = pr.json()
                            # Look for course IDs in the profile response
                            ptext = json.dumps(pdata)
                            for m in re.finditer(r'"id"\s*:\s*(\d+)', ptext):
                                cid = int(m.group(1))
                                if 10 < cid < 5000:
                                    course_ids.add(cid)
                        except:
                            pass

                    # Try brute-force: hit teetimes-day with a future date, trying course=1 first
                    # The API often redirects or returns data for the default course
                    from datetime import datetime, timedelta
                    future = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
                    for test_id in [1, 0]:
                        tr = await client.get(
                            f"https://{sub}.teesnap.net/customer-api/teetimes-day",
                            params={"course": test_id, "date": future, "players": 4, "holes": 18, "addons": "off"},
                            headers={"Accept": "application/json", "X-XSRF-TOKEN": decoded,
                                     "Referer": f"https://{sub}.teesnap.net/"},
                            timeout=10.0,
                        )
                        if tr.status_code == 200:
                            try:
                                tdata = tr.json()
                                tt = tdata.get("teeTimes", {}).get("teeTimes", [])
                                if tt:
                                    course_ids.add(test_id)
                                    break
                            except:
                                pass

            return {"subdomain": sub, "title": title, "course_ids": sorted(course_ids)}
    except Exception as e:
        return {"subdomain": sub, "error": str(e)}

async def main():
    sem = asyncio.Semaphore(5)
    async def limited(sub):
        async with sem:
            r = await scan(sub)
            ids = r.get("course_ids", [])
            title = r.get("title", "")
            err = r.get("error", "")
            if err:
                print(f"  FAIL {sub}: {err}")
            elif ids:
                print(f"  OK   {sub}: ids={ids} title={title}")
            else:
                print(f"  ???  {sub}: no IDs found, title={title}")
            return r

    print(f"Scanning {len(SUBDOMAINS)} subdomains for course IDs...")
    results = await asyncio.gather(*[limited(sub) for sub in SUBDOMAINS])

    with open("teesnap_scan_v2.json", "w") as f:
        json.dump(results, f, indent=2)

    found = sum(1 for r in results if r.get("course_ids"))
    print(f"\nDone: {found}/{len(results)} have course IDs")
    print("Results saved to teesnap_scan_v2.json")

if __name__ == "__main__":
    asyncio.run(main())
