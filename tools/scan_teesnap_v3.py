#!/usr/bin/env python3
"""Find Teesnap course IDs by probing the API."""
import httpx
import asyncio
import json
from urllib.parse import unquote
from datetime import datetime, timedelta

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
FUTURE_DATE = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")

async def get_session(client, sub):
    """Get XSRF token for a subdomain."""
    await client.get(f"https://{sub}.teesnap.net/", timeout=15.0)
    raw = client.cookies.get("XSRF-TOKEN")
    return unquote(raw) if raw else None

async def probe_id(client, sub, token, course_id):
    """Test if a course ID is valid by calling teetimes-next (tiny response)."""
    try:
        r = await client.get(
            f"https://{sub}.teesnap.net/customer-api/teetimes-next",
            params={"course": course_id, "date": FUTURE_DATE, "players": 4, "holes": 18, "addons": "off"},
            headers={"Accept": "application/json", "X-XSRF-TOKEN": token,
                     "Referer": f"https://{sub}.teesnap.net/"},
            timeout=10.0,
        )
        if r.status_code == 200:
            data = r.json()
            # Valid course returns array of date strings like ["2026-02-03","2026-02-04"]
            if isinstance(data, list) and len(data) > 0:
                return course_id
    except:
        pass
    return None

async def scan_subdomain(sub):
    """Find all valid course IDs for a subdomain."""
    try:
        async with httpx.AsyncClient(follow_redirects=True, headers=HEADERS) as client:
            token = await get_session(client, sub)
            if not token:
                return {"subdomain": sub, "error": "no token"}

            # Probe IDs 1-2000 in batches of 50
            found = []
            for batch_start in range(1, 2001, 50):
                batch = range(batch_start, min(batch_start + 50, 2001))
                results = await asyncio.gather(
                    *[probe_id(client, sub, token, cid) for cid in batch]
                )
                for cid in results:
                    if cid is not None:
                        found.append(cid)

            # Extract title from page
            title = sub
            try:
                r = await client.get(f"https://{sub}.teesnap.net/", timeout=10.0)
                import re
                tm = re.search(r'<title>([^<]+)</title>', r.text)
                if tm:
                    title = tm.group(1).strip().split("|")[0].split(" - Book")[0].strip()
            except:
                pass

            return {"subdomain": sub, "title": title, "course_ids": sorted(found)}
    except Exception as e:
        return {"subdomain": sub, "error": str(e)}

async def main():
    sem = asyncio.Semaphore(3)  # 3 subdomains at a time
    async def limited(sub):
        async with sem:
            r = await scan_subdomain(sub)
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

    print(f"Probing {len(SUBDOMAINS)} subdomains (IDs 1-2000)... this will take a few minutes")
    results = await asyncio.gather(*[limited(sub) for sub in SUBDOMAINS])

    with open("teesnap_scan_v3.json", "w") as f:
        json.dump(results, f, indent=2)

    found = sum(1 for r in results if r.get("course_ids"))
    total_courses = sum(len(r.get("course_ids", [])) for r in results)
    print(f"\nDone: {found}/{len(results)} subdomains have course IDs ({total_courses} total courses)")
    print("Results saved to teesnap_scan_v3.json")

if __name__ == "__main__":
    asyncio.run(main())
