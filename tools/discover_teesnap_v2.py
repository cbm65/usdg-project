#!/usr/bin/env python3
"""
Teesnap Course Discovery v2 - Targeted subdomain list
Uses subdomains found via web search, existing config, and case studies.
Much faster than brute force since we're testing ~300 targeted candidates.
"""
import requests
import re
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

# All known + suspected subdomains compiled from:
# - Existing courses_teesnap.py (30 courses)
# - Web search results finding indexed *.teesnap.net pages
# - Teesnap case studies and blog posts mentioning courses
# - Brute force results
# - Generated variations (adding/removing golf/gc/golfclub suffixes)
KNOWN_SUBDOMAINS = [
    # From existing courses_teesnap.py
    "arrowheadwny", "bartramtrail", "bowdengolfcourse", "cityofmadisongolf",
    "coffingolf", "sewanee", "dandefarmsgolf", "eaglecreekgolfclub",
    "foxhollowpa", "golfedmond", "healdsburg", "hiddengreensnorthgc",
    "hinckleyhillsgolf", "lakehavasu", "marshfieldccwi", "meadowview",
    "golfpagosa", "palmergc", "pointgolfclub", "sandyburr", "stoneridgegc",
    "sunsetridge", "territorygc", "willowcreekgolfclub",
    # From earlier web research
    "belmontgc", "timberlinegolf", "newenglandcc", "millcreekmetroparks",
    "oceanagolfclub", "mandanparks", "nngolfclub", "chestateegolfclub",
    "golftheloaf", "sycamoreparkgolf", "mcinnisparkgolfcenter",
    "worthingtonmanor", "pinespringsgolf", "westridgegolf", "moongolfclub",
    "buckskingolfclub", "belgradelakesgolf", "moccasinwallowgc", "loslagosgc",
    "harborclub", "reesegolfcenter",
    # From brute force results (new)
    "ashlandgolfclub",
    # From web search - indexed teesnap.net pages
    "applegreens", "squarelinks", "golfloomis", "diablohillsgc",
    "americanclassicgolf", "osceolagolfcoursefl", "mtmassivegolf",
    "beavermeadow", "countrydrivegolf", "stillwatergolf", "santiamgc",
    "tracycountryclub", "hudsonohus", "mandanmunicipalgolf", "theislandgolf",
    "loopnineteen", "indigolakesgolf", "daytonagolfclub", "parcountryclub",
    "countryviewgolf", "monoosnockcountryclub", "thousandhills",
    # From Teesnap case studies / blog
    "edmundsongolf", "edmundson", "chemawa", "chemawagolf",
    "christmaslakegolf", "christmaslake", "kingscreek", "kingscreekcc",
    "kingscreekcountryclub", "harvestpoint", "harvestpointgolf",
    # Demo/internal (skip these in final output)
    "teesnapgc", "teesnapgl",
    # Additional suspected variations
    "applegreengolf", "loomis", "loomistrail", "golfloomis",
    "diablohills", "americanclassic", "osceola", "osceolagolf",
    "mtmassive", "mountmassive", "mountmassivegolf",
    "beavermeadowgolf", "countrydrive", "stillwater",
    "santiam", "tracy", "tracygolf", "hudson", "hudsongolf",
    "mandanmunicipal", "theisland", "islandgolf", "islandgc",
    "loopnineteengolf", "indigolakes", "daytona", "daytonagolf",
    "parcountry", "parcc", "countryview", "monoosnock",
    "thousandhillsgolf", "thousandhillsgc",
    # More variations from known course names
    "arrowhead", "arrowheadgolf", "bartramtrailgolf", "bowden",
    "bowdengolf", "madison", "madisongolf", "coffin", "coffingolfcourse",
    "dande", "dandefarms", "eaglecreek", "eaglecreekgolf",
    "foxhollow", "foxhollowgolf", "edmond", "edmondgolf",
    "healdsburggolf", "healdsburggc", "hiddengreens", "hiddengreensgolf",
    "hinckleyhills", "hinckleyhillsgc", "lakehavasugolf",
    "marshfield", "marshfieldcc", "meadowviewgolf", "pagosa",
    "pagosagolf", "palmer", "palmergolf", "palmergolfclub",
    "pointgolf", "sandyburrcc", "sandyburrgc",
    "stoneridge", "stoneridgegolf", "sunsetridgegolf",
    "territory", "willowcreek", "willowcreekgolf",
    "belmont", "belmontgolf", "timberline", "timberlinegc",
    "newengland", "millcreek", "oceana", "oceanagolf",
    "mandan", "mandangolf", "newportnews", "newportnewsgolf",
    "chestatee", "chestateegolf", "theloaf", "loaf", "golfloaf",
    "sycamorepark", "sycamoregolf", "mcinnis", "mcinnispark",
    "worthington", "worthingtongolf", "pinesprings",
    "westridge", "westridgegc", "moon", "moongolf",
    "buckskin", "buckskingolf", "belgradelakes", "belgrade",
    "moccasinwallow", "moccasinwallowgolf", "loslagos",
    "harbor", "harborgolf", "reese", "reesegolf",
    # Additional golf course naming patterns
    "oakgolf", "oakhillsgolf", "pinegolf", "pinehillsgolf",
    "cedargolf", "cedarridgegolf", "mapleleafgolf",
    "rivergolf", "riverviewgolf", "lakeviewgolf",
    "rollinghillsgolf", "shadowcreekgolf", "springvalleygolf",
    "granitelinks", "granitelinksgolf",
]

def check_subdomain(subdomain):
    url = f"https://{subdomain}.teesnap.net/"
    try:
        resp = requests.get(url, timeout=8, allow_redirects=True)
        if resp.status_code != 200:
            return None
        html = resp.text
        m = re.search(r'window\.property\s*=\s*(\{.*?\});', html, re.DOTALL)
        if not m:
            return None
        prop = json.loads(m.group(1))
        courses = []
        for c in prop.get("courses", []):
            courses.append({
                "course_id": c.get("id"),
                "name": c.get("name"),
                "key": c.get("key"),
            })
        if not courses:
            return None
        return {
            "subdomain": subdomain,
            "property_name": prop.get("name", ""),
            "city": prop.get("address_city", ""),
            "state": prop.get("address_region", ""),
            "latitude": str(prop.get("latitude", "")),
            "longitude": str(prop.get("longitude", "")),
            "courses": courses,
        }
    except Exception:
        return None

def main():
    subs = sorted(set(s.lower().strip() for s in KNOWN_SUBDOMAINS if s.strip()))
    print(f"Testing {len(subs)} targeted subdomains...", file=sys.stderr)

    found = []
    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = {pool.submit(check_subdomain, s): s for s in subs}
        done = 0
        for f in as_completed(futures):
            done += 1
            result = f.result()
            if result:
                found.append(result)
                name = result["property_name"]
                city = result["city"]
                state = result["state"]
                nc = len(result["courses"])
                print(f"  ✓ {result['subdomain']}.teesnap.net — {name} ({city}, {state}) — {nc} course(s)", file=sys.stderr)
            if done % 50 == 0:
                print(f"  ...checked {done}/{len(subs)}, found {len(found)} so far", file=sys.stderr)

    found.sort(key=lambda x: (x["state"], x["city"], x["property_name"]))
    total_courses = sum(len(p["courses"]) for p in found)
    print(f"\nDone! Found {len(found)} properties with {total_courses} total courses.", file=sys.stderr)
    print(json.dumps(found, indent=2))

if __name__ == "__main__":
    main()
