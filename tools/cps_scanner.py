#!/usr/bin/env python3
"""
CPS.golf Course Scanner
Tests known subdomains from certificate transparency logs
"""

import requests
import json
from datetime import datetime, timedelta

# Subdomains found in crt.sh certificate transparency logs
# Filtered to likely golf courses (not infrastructure)
POTENTIAL_COURSES = [
    "shadowvalley",  # Confirmed working - Shadow Valley GC, Boise ID
    "emeraldvalley",
    "kananaskis",
    "kananaskiscc",
    "thedutch",
    "theduke",
    "redgate",
    "gccc",
    "premier",
    "ibx",
    "ccm",
    "thedacare",
    "bluegreendata",
    # Add more as discovered
]

def test_course(subdomain):
    """Test if a CPS.golf subdomain has bookable tee times."""
    base_url = f"https://{subdomain}.cps.golf"
    api_url = f"{base_url}/onlineres/onlineapi/api/v1/onlinereservation/TeeTimes"
    
    date = (datetime.now() + timedelta(days=5)).strftime('%a %b %d %Y')
    
    params = {
        "searchDate": date,
        "holes": "18",
        "numberOfPlayer": "2",
        "courseIds": "1",
        "searchTimeType": "0",
        "transactionId": "test-12345",
        "teeOffTimeMin": "0",
        "teeOffTimeMax": "23",
        "isChangeTeeOffTime": "true",
        "teeSheetSearchView": "5",
        "classCode": "R",
        "defaultOnlineRate": "N",
        "isUseCapacityPricing": "false",
        "memberStoreId": "1",
        "searchType": "1"
    }
    
    headers = {
        "Accept": "application/json",
        "client-id": "onlineresweb",
        "x-apikey": "8ea2914e-cac2-48a7-a3e5-e0f41350bf3a",  # May need per-course key
        "x-siteid": "1",
        "x-productid": "1",
        "x-moduleid": "7",
        "x-componentid": "1",
        "x-terminalid": "6",
        "x-timezoneid": "America/Denver",
        "Referer": f"{base_url}/",
    }
    
    try:
        # First check if the site exists
        resp = requests.get(base_url, timeout=10)
        if resp.status_code != 200:
            return None, f"Site not found ({resp.status_code})"
        
        # Try to get tee times
        resp = requests.get(api_url, params=params, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict) and data.get("content"):
                times = data["content"]
                if times:
                    course_name = times[0].get("courseName", "Unknown")
                    return {
                        "subdomain": subdomain,
                        "url": base_url,
                        "course_name": course_name,
                        "tee_times": len(times)
                    }, None
            elif isinstance(data, list) and data:
                course_name = data[0].get("courseName", "Unknown")
                return {
                    "subdomain": subdomain,
                    "url": base_url,
                    "course_name": course_name,
                    "tee_times": len(data)
                }, None
        
        return None, f"API returned {resp.status_code}"
        
    except requests.exceptions.ConnectionError:
        return None, "Connection refused"
    except requests.exceptions.Timeout:
        return None, "Timeout"
    except Exception as e:
        return None, str(e)

def main():
    print("CPS.golf Course Scanner")
    print("=" * 60)
    print(f"Testing {len(POTENTIAL_COURSES)} potential subdomains")
    print()
    
    found = []
    
    for subdomain in POTENTIAL_COURSES:
        print(f"Testing {subdomain}.cps.golf ... ", end="", flush=True)
        result, error = test_course(subdomain)
        
        if result:
            print(f"✓ {result['course_name']} ({result['tee_times']} times)")
            found.append(result)
        else:
            print(f"✗ {error}")
    
    print()
    print("=" * 60)
    print(f"FOUND {len(found)} WORKING COURSES")
    print("=" * 60)
    
    for c in found:
        print(f"  {c['course_name']}")
        print(f"    URL: {c['url']}")
        print(f"    Subdomain: {c['subdomain']}")
        print()
    
    # Save results
    with open("cps_courses.json", "w") as f:
        json.dump(found, f, indent=2)
    print("Saved to cps_courses.json")

if __name__ == "__main__":
    main()
