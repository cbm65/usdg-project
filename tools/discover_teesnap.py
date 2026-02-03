#!/usr/bin/env python3
"""
Teesnap subdomain discovery script.
Tries a large list of potential subdomains, hits each homepage,
and extracts course data from the embedded window.property JSON.

Usage: python3 discover_teesnap.py > teesnap_courses.json
"""

import json
import re
import sys
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

# Known working subdomains (from our existing courses + search results)
KNOWN = [
    "arrowheadwny", "bartramtrail", "bowdengolfcourse", "cityofmadisongolf",
    "coffingolf", "sewanee", "dandefarmsgolf", "eaglecreekgolfclub",
    "foxhollowpa", "golfedmond", "healdsburg", "hiddengreensnorthgc",
    "hinckleyhillsgolf", "lakehavasu", "marshfieldccwi", "meadowview",
    "golfpagosa", "palmergc", "pointgolfclub", "sandyburr", "stoneridgegc",
    "sunsetridge", "territorygc", "willowcreekgolfclub",
    # Found via web search
    "belmontgc", "timberlinegolf", "newenglandcc", "millcreekmetroparks",
    "oceanagolfclub", "mandanparks", "nngolfclub", "chestateegolfclub",
    "golftheloaf", "sycamoreparkgolf", "mcinnisparkgolfcenter",
    "worthingtonmanor", "pinespringsgolf", "westridgegolf",
    "moongolfclub", "buckskingolfclub", "belgradelakesgolf",
    "moccasinwallowgc", "loslagosgc", "harborclub", "reesegolfcenter",
]

# Common golf course naming patterns for brute force
PREFIXES = [
    "", "golf", "the", "city", "cityof", "town", "townof",
    "village", "county", "park", "parks",
]

SUFFIXES = [
    "golf", "gc", "golfclub", "golfcourse", "cc", "countryclub",
    "golflinks", "links", "parkgolf", "parksgolf", "municipal",
    "muni", "public", "resort", "golfresort",
]

# Common US city/place names that might have Teesnap courses
PLACES = [
    "aberdeen", "acme", "addison", "albany", "albuquerque", "alexandria",
    "alpine", "amelia", "anderson", "andrew", "anna", "anthem", "apache",
    "arcadia", "arlington", "ashland", "aspen", "athens", "atlanta",
    "auburn", "aurora", "austin", "avon", "baker", "baldwin", "bandon",
    "bangor", "banner", "barton", "bay", "bayou", "beach", "bear",
    "beaver", "bedford", "bell", "belmont", "bend", "berkeley",
    "bethany", "bethel", "bighorn", "birch", "black", "blackhawk",
    "blaine", "blue", "bluff", "boise", "bolton", "bonita", "boone",
    "boulder", "bradford", "brandon", "brentwood", "bridge", "brighton",
    "bristol", "brook", "brookfield", "brooklyn", "brooks", "brown",
    "brunswick", "bryan", "buckeye", "buffalo", "burlington", "burnham",
    "butler", "butte", "byron", "cabot", "cadillac", "cambridge",
    "camelback", "cameron", "canton", "canyon", "cape", "cardinal",
    "carlisle", "carlton", "carmel", "carolina", "carroll", "carson",
    "carter", "cascade", "castle", "catalina", "cedar", "center",
    "central", "champion", "chandler", "chapel", "charleston", "charlotte",
    "chase", "chatham", "cherokee", "cherry", "chestnut", "chicago",
    "chico", "chinook", "chippewa", "cisco", "civic", "clay", "clear",
    "clearwater", "cleveland", "cliff", "clinton", "clover", "coach",
    "coastal", "cobalt", "cody", "colony", "colorado", "columbia",
    "columbus", "concord", "conway", "copper", "coral", "corona",
    "cottonwood", "country", "county", "coyote", "crane", "creek",
    "crescent", "crest", "cross", "crossings", "crown", "crystal",
    "cypress", "dale", "dallas", "dana", "daniels", "davenport",
    "davidson", "davis", "dawn", "dayton", "deer", "deerfield", "delta",
    "denver", "desert", "diamond", "dixie", "dodge", "dover", "dragon",
    "dublin", "duke", "duluth", "duncan", "dundee", "durham", "dutch",
    "eagle", "eastwood", "eden", "edmond", "edwards", "elk", "elkhart",
    "elm", "elmwood", "emerald", "empire", "erie", "essex", "estates",
    "eugene", "evans", "evergreen", "exeter", "fairfield", "fairview",
    "fairway", "falcon", "falls", "fargo", "fern", "fields", "firefly",
    "fisher", "flagstaff", "flat", "fleming", "fletcher", "florence",
    "florida", "forest", "forge", "fort", "fountain", "fox", "foxfire",
    "franklin", "frederick", "freedom", "fremont", "frontier", "frost",
    "gables", "galena", "garden", "garrett", "gateway", "geneva",
    "georgetown", "gibson", "gilbert", "glacier", "glen", "glendale",
    "glenwood", "globe", "gold", "golden", "gorge", "grace", "grafton",
    "grand", "granite", "grant", "grass", "gravel", "gray", "green",
    "greenfield", "greenhill", "greens", "greensburg", "greenville",
    "greenwood", "griffin", "grove", "gulfstream", "hamilton", "hampton",
    "harbor", "hardy", "harmony", "harris", "harrison", "hart",
    "hartford", "harvest", "haven", "hawk", "hawthorne", "hayden",
    "heath", "heather", "helena", "heritage", "heron", "hickory",
    "hidden", "highland", "highlands", "hilltop", "hollows", "holly",
    "homestead", "horizon", "horseshoe", "houston", "howard", "hudson",
    "hunter", "huntington", "huntsville", "hurricane", "ida", "indian",
    "indigo", "inez", "inverness", "iron", "island", "ivory", "ivy",
    "jackson", "jacksonville", "james", "jasper", "jefferson", "jersey",
    "juniper", "kalamazoo", "kane", "kennedy", "kent", "kingston",
    "knob", "knoll", "lagoon", "lake", "lakeland", "lakeridge",
    "lakeside", "lakeview", "lakewood", "lancaster", "landing",
    "landmark", "lane", "largo", "laurel", "lawrence", "legacy",
    "legend", "leland", "lewis", "lexington", "liberty", "licking",
    "lily", "limestone", "lincoln", "linden", "links", "logan",
    "lone", "longbow", "lookout", "lorenzo", "lubbock", "lucas",
    "lush", "lyndon", "lynnwood", "macon", "madison", "magnolia",
    "malibu", "manor", "maple", "marathon", "marble", "marina",
    "marion", "marsh", "marshall", "martin", "mason", "mayo",
    "mcallen", "meadow", "meadowbrook", "meadows", "melrose",
    "memorial", "memphis", "mercer", "meridian", "mesa", "metro",
    "miami", "midland", "mill", "miller", "millwood", "milton",
    "mineral", "mint", "mission", "mitchell", "mohawk", "monarch",
    "monroe", "montana", "monterey", "montgomery", "moon", "moore",
    "morgan", "morris", "morrow", "moss", "mount", "mountain",
    "murray", "myrtle", "naples", "nash", "national", "nelson",
    "nevada", "newcastle", "newport", "newton", "noble", "norfolk",
    "north", "northfield", "norton", "norway", "norwood", "nova",
    "oak", "oakland", "oaks", "ocean", "ohio", "olive", "olympia",
    "omega", "onyx", "orange", "orchard", "oriole", "orlando", "osage",
    "osprey", "overland", "owen", "oxford", "pacific", "padre",
    "palm", "palmetto", "palo", "paradise", "park", "parker",
    "parkside", "parkway", "patriot", "payette", "pearl", "pelican",
    "pemberton", "penn", "pepper", "perry", "phoenix", "piedmont",
    "pine", "pinnacle", "pioneer", "plains", "plantation", "plaza",
    "pleasant", "plum", "plymouth", "point", "polo", "pond", "ponte",
    "poplar", "porter", "portland", "powell", "prairie", "prescott",
    "preserve", "princeton", "prospect", "quail", "quarry", "queen",
    "quincy", "rabbit", "raleigh", "ranch", "rancho", "rapid", "raven",
    "ravine", "red", "redmond", "reed", "regent", "reno", "reserve",
    "retreat", "revere", "reynolds", "richmond", "ridge", "ridgewood",
    "rio", "rising", "river", "riverdale", "riverside", "riverview",
    "riviera", "roaring", "robin", "rock", "rockdale", "rocky",
    "rogers", "rolling", "roman", "rome", "rosewood", "ross", "royal",
    "ruby", "rush", "rustic", "rutland", "ryan", "saddle", "sage",
    "salem", "salt", "sampson", "sand", "sandpiper", "sandy",
    "sanford", "santa", "sapphire", "sarasota", "savannah", "sawgrass",
    "scenic", "scottsdale", "sequoia", "shadow", "shady", "shannon",
    "shaw", "shelby", "sheldon", "shell", "shepherd", "sheridan",
    "sherwood", "shore", "sierra", "silver", "skyline", "smith",
    "smoky", "snowy", "somerset", "sonoma", "south", "southfield",
    "southwind", "sparrow", "spencer", "spirit", "spring", "springfield",
    "spruce", "stag", "stanford", "star", "sterling", "stone",
    "stonebridge", "stoney", "storm", "stratford", "strawberry",
    "summit", "sun", "sunflower", "sunnyside", "sunrise", "sunset",
    "sunshine", "surf", "swan", "swift", "sycamore", "tahoe", "talon",
    "tampa", "tanner", "taylor", "temple", "terra", "terrace", "texas",
    "timber", "timberland", "topaz", "torrey", "tower", "trail",
    "treasure", "trinity", "trophy", "trout", "troy", "tucker",
    "tulsa", "turner", "turtle", "tuscan", "twin", "tyler", "union",
    "unity", "upper", "utah", "vale", "valencia", "valley", "vance",
    "verde", "vernon", "victoria", "village", "vine", "vineyard",
    "vintage", "viola", "virginia", "vista", "walker", "walnut",
    "ward", "warren", "washington", "water", "waterford", "wave",
    "wayne", "webb", "webster", "wellington", "wells", "west",
    "westbrook", "western", "westfield", "westgate", "westlake",
    "westminster", "weston", "westport", "westside", "westwood",
    "whisper", "white", "whitefish", "whitney", "wild", "wildcat",
    "wilderness", "wildfire", "wildflower", "wildwood", "willow",
    "wilmington", "wilson", "winchester", "wind", "windmill", "windsor",
    "wing", "winter", "wolf", "wood", "woodbridge", "woodland",
    "woodlands", "woods", "woodside", "worth", "wright", "wyoming",
    "yale", "york", "yosemite", "young", "zenith",
]

def build_wordlist():
    """Generate candidate subdomains."""
    candidates = set(KNOWN)

    for place in PLACES:
        candidates.add(place)
        for suffix in SUFFIXES:
            candidates.add(f"{place}{suffix}")
            candidates.add(f"{place}-{suffix}")
        for prefix in PREFIXES:
            if prefix:
                candidates.add(f"{prefix}{place}")
                candidates.add(f"{prefix}-{place}")

    # Also try known patterns without modifications
    for k in KNOWN:
        # strip common suffixes to get base names
        for s in ["golf", "gc", "golfclub", "golfcourse", "cc", "parks", "park"]:
            if k.endswith(s) and len(k) > len(s):
                base = k[:-len(s)]
                candidates.add(base)
                for suffix in SUFFIXES:
                    candidates.add(f"{base}{suffix}")

    return sorted(candidates)


def check_subdomain(subdomain):
    """Check if a subdomain is a valid Teesnap site and extract course data."""
    url = f"https://{subdomain}.teesnap.net/"
    try:
        resp = requests.get(url, timeout=8, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        })
        if resp.status_code != 200:
            return None

        # Look for window.property JSON
        match = re.search(r'window\.property\s*=\s*(\{.*?\});\s*\n', resp.text, re.DOTALL)
        if not match:
            return None

        prop = json.loads(match.group(1))
        courses = []
        for c in prop.get("courses", []):
            courses.append({
                "course_id": c["id"],
                "name": c.get("name", ""),
                "key": c.get("key", ""),
            })

        if not courses:
            return None

        return {
            "subdomain": subdomain,
            "property_name": prop.get("name", ""),
            "city": prop.get("address_city", ""),
            "state": prop.get("address_region", ""),
            "latitude": prop.get("latitude"),
            "longitude": prop.get("longitude"),
            "courses": courses,
        }
    except:
        return None


def main():
    wordlist = build_wordlist()
    print(f"Testing {len(wordlist)} subdomains...", file=sys.stderr)

    results = []
    found = 0
    checked = 0

    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = {pool.submit(check_subdomain, sub): sub for sub in wordlist}
        for future in as_completed(futures):
            checked += 1
            result = future.result()
            if result:
                found += 1
                results.append(result)
                total_courses = sum(len(r["courses"]) for r in [result])
                print(f"[{checked}/{len(wordlist)}] ✓ {result['subdomain']}.teesnap.net — {result['property_name']} ({result['city']}, {result['state']}) — {len(result['courses'])} course(s)", file=sys.stderr)
            elif checked % 100 == 0:
                print(f"[{checked}/{len(wordlist)}] ...checked {checked}, found {found} so far", file=sys.stderr)

    # Sort by state then city
    results.sort(key=lambda r: (r.get("state", ""), r.get("city", "")))

    print(f"\nDone! Found {found} properties with {sum(len(r['courses']) for r in results)} total courses.", file=sys.stderr)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
