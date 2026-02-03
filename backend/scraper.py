import httpx
import re
import asyncio
import time
from datetime import datetime

from courses_chronogolf import CHRONOGOLF_COURSES
from courses_membersports import MEMBERSPORTS_COURSES
from courses_golfnow import GOLFNOW_COURSES
from courses_foreup import FOREUP_COURSES
from courses_teesnap import TEESNAP_COURSES

# MemberSports config
MEMBERSPORTS_API_URL = "https://api.membersports.com/api/v1/golfclubs/onlineBookingTeeTimes"
NGSW_URL = "https://app.membersports.com/ngsw.json"
APP_BASE_URL = "https://app.membersports.com"

# Chronogolf config
CHRONOGOLF_API_URL = "https://www.chronogolf.com/marketplace/v2/teetimes"

# GolfNow config
GOLFNOW_BASE_URL = "https://www.golfnow.com"
GOLFNOW_API_URL = "https://www.golfnow.com/api/tee-times/tee-time-results"
_golfnow_token = None

# ForeUP config
FOREUP_API_URL = "https://foreupsoftware.com/index.php/api/booking/times"

# Teesnap config
# (no global state needed — each request gets a fresh session)

# Mutable API key for MemberSports (can be refreshed)
_api_key = "A9814038-9E19-4683-B171-5A06B39147FC"

# Build unified COURSES list with provider tags
COURSES = [
    {**course, "provider": "chronogolf", "id": f"cg:{course['course_id']}"} for course in CHRONOGOLF_COURSES
] + [
    {**course, "provider": "membersports", "id": f"ms:{course['club_id']}:{course['course_id']}"} for course in MEMBERSPORTS_COURSES
] + [
    {**course, "provider": "golfnow", "id": f"gn:{course['facility_id']}"} for course in GOLFNOW_COURSES
] + [
    {**course, "provider": "foreup", "id": f"fu:{course['course_id']}"} for course in FOREUP_COURSES
] + [
    {**course, "provider": "teesnap", "id": f"ts:{course['subdomain']}:{course['course_id']}"} for course in TEESNAP_COURSES
]

def get_membersports_headers():
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "x-api-key": _api_key,
        "Referer": "https://app.membersports.com/",
    }

async def refresh_api_key():
    """Fetch new API key from MemberSports frontend."""
    global _api_key
    try:
        async with httpx.AsyncClient() as client:
            # Get ngsw.json to find main.js filename
            resp = await client.get(NGSW_URL)
            ngsw = resp.json()
            
            # Find main-*.js file
            main_js = None
            for group in ngsw.get("assetGroups", []):
                for url in group.get("urls", []):
                    if url.startswith("/main-"):
                        main_js = url
                        break
                if main_js:
                    break
            
            if not main_js:
                print("Could not find main.js in ngsw.json")
                return False
            
            # Fetch main.js
            js_resp = await client.get(f"{APP_BASE_URL}{main_js}")
            js_content = js_resp.text
            
            # Find UUID pattern (API key) - skip dummy/placeholder UUIDs
            matches = re.findall(r'[A-F0-9]{8}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{4}-[A-F0-9]{12}', js_content, re.IGNORECASE)
            for match in matches:
                if match.lower().startswith('00000000'):
                    continue
                _api_key = match
                print(f"API key refreshed: {_api_key}")
                return True
            
            print("Could not find valid API key in main.js")
            return False
    except Exception as e:
        print(f"Error refreshing API key: {e}")
        return False

def minutes_to_time(minutes: int) -> str:
    hours = minutes // 60
    mins = minutes % 60
    period = "AM" if hours < 12 else "PM"
    if hours > 12:
        hours -= 12
    if hours == 0:
        hours = 12
    return f"{hours}:{mins:02d} {period}"

def parse_time_to_minutes(time_str: str) -> int:
    """Convert time string like '9:35' or '14:30' to minutes from midnight."""
    parts = time_str.split(':')
    hours = int(parts[0])
    mins = int(parts[1]) if len(parts) > 1 else 0
    return hours * 60 + mins

async def fetch_membersports_tee_times(club_id: int, course_id: int, date: str, config_type: int = 1, group_id: int = 1, retry: bool = True):
    payload = {
        "configurationTypeId": config_type,
        "date": date,
        "golfClubGroupId": group_id,
        "golfClubId": club_id,
        "golfCourseId": course_id,
        "groupSheetTypeId": 0
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(MEMBERSPORTS_API_URL, json=payload, headers=get_membersports_headers())
        
        # If auth failed, try refreshing the key
        if resp.status_code in (401, 403) and retry:
            print(f"Auth failed ({resp.status_code}), refreshing API key...")
            if await refresh_api_key():
                return await fetch_membersports_tee_times(club_id, course_id, date, config_type, group_id, retry=False)
        
        return resp.json()

async def fetch_chronogolf_tee_times(course_id: str, date: str):
    """Fetch all pages of tee times for a Chronogolf course."""
    all_teetimes = []
    page = 1
    
    async with httpx.AsyncClient() as client:
        while True:
            params = {
                "start_date": date,
                "course_ids": course_id,
                "page": page
            }
            resp = await client.get(CHRONOGOLF_API_URL, params=params)
            data = resp.json()
            
            teetimes = data.get("teetimes", []) if isinstance(data, dict) else []
            if not teetimes:
                break
            
            all_teetimes.extend(teetimes)
            
            # Stop if we got fewer than a full page (typically ~24)
            if len(teetimes) < 20:
                break
            
            page += 1
            # Safety limit
            if page > 10:
                break
    
    return {"teetimes": all_teetimes, "status": "ok"}

async def get_golfnow_token():
    """Fetch CSRF token from GolfNow page."""
    global _golfnow_token
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{GOLFNOW_BASE_URL}/tee-times/search", timeout=10.0)
            html = resp.text
            # Find token: <input name="__RequestVerificationToken" type="hidden" value="...">
            match = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', html)
            if match:
                _golfnow_token = match.group(1)
                print(f"GolfNow token acquired: {_golfnow_token[:30]}...")
                return True
            print("Could not find GolfNow verification token")
            return False
    except Exception as e:
        print(f"Error getting GolfNow token: {e}")
        return False

async def fetch_golfnow_tee_times(facility_id: int, date: str, retry: bool = True):
    """Fetch tee times from GolfNow for a specific facility."""
    global _golfnow_token
    
    # Get token if we don't have one
    if not _golfnow_token:
        if not await get_golfnow_token():
            return {"ttResults": {"teeTimes": []}}
    
    # Format date as "Feb 02 2026"
    try:
        dt = datetime.strptime(date, "%Y-%m-%d")
        formatted_date = dt.strftime("%b %d %Y")
        current_date = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
    except:
        formatted_date = date
        current_date = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
    
    payload = {
        "FacilityId": facility_id,
        "Date": formatted_date,
        "SearchType": 1,
        "Radius": 35,
        "Latitude": 39.7,
        "Longitude": -104.9,
        "Players": 0,
        "Holes": 3,
        "RateType": "all",
        "TimeMin": 10,
        "TimeMax": 42,
        "PriceMin": 0,
        "PriceMax": 10000,
        "PageSize": 30,
        "PageNumber": 0,
        "View": "Grouping",
        "SortBy": "Date",
        "SortDirection": 0,
        "SortByRollup": "Date.MinDate",
        "BestDealsOnly": False,
        "PromotedCampaignsOnly": False,
        "FacilityType": 0,
        "ExcludeFeaturedFacilities": True,
        "TeeTimeCount": 20,
        "CurrentClientDate": current_date,
    }
    
    headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "Accept": "application/json",
        "__requestverificationtoken": _golfnow_token,
        "X-Requested-With": "XMLHttpRequest",
        "Origin": GOLFNOW_BASE_URL,
        "Referer": f"{GOLFNOW_BASE_URL}/tee-times/facility/{facility_id}/search",
    }
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(GOLFNOW_API_URL, json=payload, headers=headers, timeout=15.0)
            
            # If auth failed, try refreshing the token
            if resp.status_code in (401, 403) and retry:
                print(f"GolfNow auth failed ({resp.status_code}), refreshing token...")
                _golfnow_token = None
                if await get_golfnow_token():
                    return await fetch_golfnow_tee_times(facility_id, date, retry=False)
            
            if resp.status_code >= 400:
                print(f"GolfNow error ({resp.status_code}): {resp.text[:200]}")
                return {"ttResults": {"teeTimes": []}}
            
            return resp.json()
    except Exception as e:
        print(f"GolfNow fetch error: {e}")
        return {"ttResults": {"teeTimes": []}}

async def fetch_foreup_tee_times(course_id: int, schedule_id: int, booking_class: int, date: str):
    """Fetch tee times from ForeUP for a specific course."""
    # Format date as MM-DD-YYYY
    try:
        dt = datetime.strptime(date, "%Y-%m-%d")
        formatted_date = dt.strftime("%m-%d-%Y")
    except:
        formatted_date = date
    
    params = {
        "time": "all",
        "date": formatted_date,
        "holes": "all",
        "players": 0,
        "booking_class": booking_class,
        "schedule_id": schedule_id,
        "specials_only": 0,
        "api_key": "no_limits",
    }
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(FOREUP_API_URL, params=params, timeout=15.0)
            if resp.status_code == 200:
                return resp.json()
            return []
    except Exception as e:
        print(f"ForeUP fetch error: {e}")
        return []

# Simple in-memory cache: (course_id, date) -> (timestamp, results)
_cache = {}
CACHE_TTL = 120  # seconds

async def get_available_times(course: dict, date: str):
    """Unified function to get available times from any provider."""
    cache_key = (course["id"], date)
    now = time.time()
    cached = _cache.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL:
        results = cached[1]
    else:
        provider = course.get("provider", "chronogolf")
        
        if provider == "membersports":
            results = await get_membersports_times(course, date)
        elif provider == "golfnow":
            results = await get_golfnow_times(course, date)
        elif provider == "foreup":
            results = await get_foreup_times(course, date)
        elif provider == "teesnap":
            results = await get_teesnap_times(course, date)
        else:
            results = await get_chronogolf_times(course, date)
        
        _cache[cache_key] = (now, results)

    # Filter out past tee times for today
    today = datetime.utcnow().strftime("%Y-%m-%d")
    if date == today:
        now_minutes = datetime.utcnow().hour * 60 + datetime.utcnow().minute
        results = [t for t in results if t.get("time_minutes", 0) > now_minutes]

    return results

async def get_membersports_times(course: dict, date: str):
    data = await fetch_membersports_tee_times(
        course["club_id"], 
        course["course_id"], 
        date,
        course.get("config_type", 1),
        course.get("group_id", 1)
    )
    available = []
    if not isinstance(data, list):
        return available
    for slot in data:
        for item in slot.get("items", []):
            if item.get("golfCourseId") == course["course_id"] and item.get("playerCount", 4) < 4:
                spots_left = 4 - item.get("playerCount", 0)
                holes_type = item.get("holesRequirementTypeId", 2)
                holes = 9 if holes_type == 1 else 18
                available.append({
                    "course_id": course["course_id"],
                    "course_name": course["name"],
                    "date": date,
                    "time_minutes": slot["teeTime"],
                    "time_display": minutes_to_time(slot["teeTime"]),
                    "spots_available": spots_left,
                    "price": item.get("price", 0),
                    "holes": holes,
                    "scraped_at": datetime.utcnow().isoformat()
                })
    return available

async def get_chronogolf_times(course: dict, date: str):
    data = await fetch_chronogolf_tee_times(course["course_id"], date)
    available = []
    if not isinstance(data, dict) or "teetimes" not in data:
        return available
    for tt in data["teetimes"]:
        if tt.get("course", {}).get("uuid") != course["course_id"]:
            continue
        time_minutes = parse_time_to_minutes(tt["start_time"])
        available.append({
            "course_id": course["course_id"],
            "course_name": tt.get("course", {}).get("name", course["name"]),
            "date": tt.get("date", date),
            "time_minutes": time_minutes,
            "time_display": minutes_to_time(time_minutes),
            "spots_available": tt.get("max_player_size", 4),
            "price": tt.get("default_price", {}).get("green_fee", 0),
            "holes": tt.get("course", {}).get("holes", 18),
            "scraped_at": datetime.utcnow().isoformat()
        })
    return available

async def get_golfnow_times(course: dict, date: str):
    """Parse GolfNow API response into standard format."""
    data = await fetch_golfnow_tee_times(course["facility_id"], date)
    available = []
    
    tee_times = data.get("ttResults", {}).get("teeTimes", [])
    if not tee_times:
        return available
    
    for tt in tee_times:
        # Parse time from ISO format: "2026-02-02T10:10:00"
        time_str = tt.get("time", "")
        try:
            dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
            time_minutes = dt.hour * 60 + dt.minute
        except:
            continue
        
        # Get rate info from teeTimeRates
        rates = tt.get("teeTimeRates", [])
        price = 0
        holes = 18
        player_rule = 15  # Default to 4 spots
        if rates:
            rate = rates[0]
            holes = rate.get("holeCount", 18)
            price_info = rate.get("singlePlayerPrice", {}).get("greensFees", {})
            price = price_info.get("value", 0)
            player_rule = rate.get("playerRule", 15)
        
        # Player availability from playerRule bitmask (15 = 1111 = 1-4 players available)
        spots = bin(player_rule).count('1')  # Count available player slots
        
        available.append({
            "course_id": str(course["facility_id"]),
            "course_name": course["name"],
            "date": date,
            "time_minutes": time_minutes,
            "time_display": minutes_to_time(time_minutes),
            "spots_available": spots,
            "price": price,
            "holes": holes,
            "scraped_at": datetime.utcnow().isoformat()
        })
    
    return available

async def get_foreup_times(course: dict, date: str):
    """Parse ForeUP API response into standard format."""
    data = await fetch_foreup_tee_times(
        course["course_id"],
        course["schedule_id"],
        course["booking_class"],
        date
    )
    available = []
    
    if not isinstance(data, list):
        return available
    
    for tt in data:
        # Parse time from "2026-02-01 13:50" format
        time_str = tt.get("time", "")
        try:
            dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M")
            time_minutes = dt.hour * 60 + dt.minute
        except:
            continue
        
        available.append({
            "course_id": str(course["course_id"]),
            "course_name": tt.get("course_name", course["name"]),
            "date": date,
            "time_minutes": time_minutes,
            "time_display": minutes_to_time(time_minutes),
            "spots_available": tt.get("available_spots", 4),
            "price": tt.get("green_fee", 0),
            "holes": tt.get("teesheet_holes", 18),
            "scraped_at": datetime.utcnow().isoformat()
        })
    
    return available

_teesnap_sessions = {}  # subdomain -> (decoded_token, cookies_dict, timestamp)

async def fetch_teesnap_tee_times(subdomain: str, course_id: int, date: str):
    """Fetch tee times from Teesnap, caching session cookies to avoid Cloudflare 403s."""
    from urllib.parse import unquote

    BROWSER_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
    }
    params = {
        "course": course_id,
        "date": date,
        "players": 4,
        "holes": 9,
        "addons": "off",
    }

    try:
        # Use cached session if fresh (5 min TTL)
        cached = _teesnap_sessions.get(subdomain)
        if not cached or time.time() - cached[2] > 300:
            async with httpx.AsyncClient(follow_redirects=True, headers=BROWSER_HEADERS) as client:
                for attempt in range(3):
                    await client.get(f"https://{subdomain}.teesnap.net/", timeout=15.0)
                    if client.cookies.get("XSRF-TOKEN"):
                        break
                    await asyncio.sleep(1 + attempt)
                raw_token = client.cookies.get("XSRF-TOKEN")
                if not raw_token:
                    print(f"Teesnap: no XSRF token for {subdomain} after 3 attempts")
                    return {}
                cached = (unquote(raw_token), dict(client.cookies), time.time())
                _teesnap_sessions[subdomain] = cached

        token, cookies = cached[0], cached[1]
        async with httpx.AsyncClient(follow_redirects=True, headers=BROWSER_HEADERS, cookies=cookies) as client:
            resp = await client.get(
                f"https://{subdomain}.teesnap.net/customer-api/teetimes-day",
                params=params, timeout=15.0,
                headers={"Accept": "application/json", "Referer": f"https://{subdomain}.teesnap.net/", "X-XSRF-TOKEN": token},
            )
            if resp.status_code == 200:
                return resp.json()
            # Stale session — clear cache and retry once
            _teesnap_sessions.pop(subdomain, None)
            async with httpx.AsyncClient(follow_redirects=True, headers=BROWSER_HEADERS) as client2:
                await client2.get(f"https://{subdomain}.teesnap.net/", timeout=15.0)
                raw = client2.cookies.get("XSRF-TOKEN")
                if raw:
                    t2 = unquote(raw)
                    _teesnap_sessions[subdomain] = (t2, dict(client2.cookies), time.time())
                    r2 = await client2.get(
                        f"https://{subdomain}.teesnap.net/customer-api/teetimes-day",
                        params=params, timeout=15.0,
                        headers={"Accept": "application/json", "Referer": f"https://{subdomain}.teesnap.net/", "X-XSRF-TOKEN": t2},
                    )
                    if r2.status_code == 200:
                        return r2.json()
            return {}
    except Exception as e:
        _teesnap_sessions.pop(subdomain, None)
        print(f"Teesnap fetch error ({subdomain}): {e}")
        return {}

async def get_teesnap_times(course: dict, date: str):
    """Parse Teesnap API response into standard format."""
    data = await fetch_teesnap_tee_times(course["subdomain"], course["course_id"], date)
    available = []

    tee_times_data = data.get("teeTimes", {})
    tee_times = tee_times_data.get("teeTimes", [])
    bookings = tee_times_data.get("bookings", [])
    booking_golfers = {b["bookingId"]: len(b.get("golfers", [])) for b in bookings}

    for tt in tee_times:
        # Get 18-hole price (fall back to first price)
        price = 0
        for p in tt.get("prices", []):
            if p.get("roundType") == "EIGHTEEN_HOLE":
                price = float(p.get("price", 0))
                break
        if not price and tt.get("prices"):
            price = float(tt["prices"][0].get("price", 0))

        # Time is at top level of each entry
        time_str = tt.get("teeTime", "")
        try:
            dt = datetime.fromisoformat(time_str)
            time_minutes = dt.hour * 60 + dt.minute
        except:
            continue

        # Check if held/unavailable
        sections = tt.get("teeOffSections", [])
        if sections and sections[0].get("isHeld"):
            continue

        # Calculate available spots from bookings
        section_bookings = sections[0].get("bookings", []) if sections else []
        taken = sum(booking_golfers.get(bid, 0) for bid in section_bookings)
        spots = 4 - taken
        if spots <= 0:
            continue

        available.append({
            "course_id": str(course["course_id"]),
            "course_name": course["name"],
            "date": date,
            "time_minutes": time_minutes,
            "time_display": minutes_to_time(time_minutes),
            "spots_available": spots,
            "price": price,
            "holes": 18,
            "scraped_at": datetime.utcnow().isoformat()
        })

    return available
