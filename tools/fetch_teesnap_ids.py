#!/usr/bin/env python3
"""Fetch course data for known Teesnap subdomains found via web search."""
import requests, re, json, sys
from concurrent.futures import ThreadPoolExecutor, as_completed

# Subdomains found via web search that are NOT yet in courses_teesnap.py
SUBS = [
    # From earlier web research (no course_id yet)
    "timberlinegolf", "newenglandcc", "millcreekmetroparks", "oceanagolfclub",
    "mandanparks", "nngolfclub", "chestateegolfclub", "golftheloaf",
    "sycamoreparkgolf", "mcinnisparkgolfcenter", "worthingtonmanor",
    "pinespringsgolf", "westridgegolf", "moongolfclub", "moccasinwallowgc",
    "loslagosgc", "harborclub", "reesegolfcenter",
    # From this session's web search
    "applegreens", "squarelinks", "golfloomis", "diablohillsgc",
    "americanclassicgolf", "osceolagolfcoursefl", "mtmassivegolf",
    "beavermeadow", "countrydrivegolf", "stillwatergolf", "santiamgc",
    "tracycountryclub", "hudsonohus", "mandanmunicipalgolf", "theislandgolf",
    "loopnineteen", "indigolakesgolf", "daytonagolfclub", "parcountryclub",
    "countryviewgolf", "monoosnockcountryclub", "thousandhills", "coffingolf",
]

def check(sub):
    try:
        r = requests.get(f"https://{sub}.teesnap.net/", timeout=10)
        if r.status_code != 200: return None
        m = re.search(r'window\.property\s*=\s*(\{.*?\});', r.text, re.DOTALL)
        if not m: return None
        p = json.loads(m.group(1))
        return {
            "subdomain": sub,
            "property_name": p.get("name",""),
            "city": p.get("address_city",""),
            "state": p.get("address_region",""),
            "courses": [{"course_id": c["id"], "name": c["name"], "key": c.get("key","")} for c in p.get("courses",[])]
        }
    except: return None

found = []
with ThreadPoolExecutor(max_workers=10) as pool:
    for r in pool.map(check, SUBS):
        if r:
            found.append(r)
            print(f"  ✓ {r['subdomain']} — {r['property_name']} ({r['city']}, {r['state']})", file=sys.stderr)

print(json.dumps(found, indent=2))
print(f"\nFound {len(found)} / {len(SUBS)}", file=sys.stderr)
