# Course Expansion Discovery Scripts

## Current Inventory
| Platform | Have | Market Total | Gap |
|---|---|---|---|
| GolfNow | 1,586 | ~3,300 | Skip (dependency concern) |
| ForeUP | 491 | ~1,700+ | **~1,200 to find** |
| Chronogolf | 408 | ~1,700+ | **~1,300 to find** |
| Quick18 | 0 | ~100-300 | **All new** |
| Club Prophet | 40 | ~950 | Future |
| TeeSnap | 34 | declining | Low priority |
| MemberSports | 18 | growing | Future |
| EZLinks | 5 | unknown | Future |

## Priority Order (by expected new courses)

### 1. ForeUP Enumeration (~1,200 new courses expected)

Your 491 courses use IDs 3742-23063. ForeUP has 1,700+ total. The API
is completely open (`api_key: "no_limits"`).

```bash
pip install httpx
python3 foreup_enumerator.py
# Scans IDs 3000-35000, ~10 concurrent requests
# Takes ~30-60 min depending on your connection
# Checkpoint saves every 100 IDs - safe to ctrl+C and --resume
```

After scanning:
```bash
python3 foreup_enumerator.py --generate
# Creates courses_foreup_new.py with ONLY new courses not in your existing file
# Merge into your backend/courses_foreup.py
```

Speed up with more concurrency (ForeUP doesn't seem to rate-limit):
```bash
python3 foreup_enumerator.py --concurrency 20
```

### 2. Chronogolf Geo-Search (~1,300 new courses expected)

Searches the Chronogolf marketplace API across a grid of 400+ US coordinates.

```bash
python3 chronogolf_geo_search.py
# ~400 grid points × 0.5s = ~3-4 min
```

After scanning:
```bash
python3 chronogolf_geo_search.py --generate
# Creates courses_chronogolf_new.py with only new courses
```

### 3. Quick18/Sagacity Discovery (~100-300 new courses)

Uses certificate transparency logs (crt.sh) to find all *.quick18.com subdomains,
then probes each for course details.

```bash
python3 quick18_discovery.py
# Step 1: Fetches all subdomains from crt.sh (~10 sec)
# Step 2: Probes each subdomain (~0.5s each)
```

After scanning:
```bash
python3 quick18_discovery.py --generate
# Creates courses_quick18.py
```

**Note:** Quick18 is a NEW platform - you'll need to add a Quick18 scraper
to scraper.py and add the provider to main.py. Quick18 uses Sagacity's API
and the booking URL pattern is: `https://{subdomain}.quick18.com/teetimes/searchmatrix`

## Merging New Courses

After running each script, you'll have `courses_*_new.py` files. To merge:

```python
# In courses_foreup.py, append the new courses:
from courses_foreup_new import FOREUP_NEW_COURSES
FOREUP_COURSES = FOREUP_COURSES + FOREUP_NEW_COURSES
```

Or just manually paste the list entries into your existing files.

## Expected Result

If the scans find what we expect:
- ForeUP: 491 → ~1,700 (+1,200)
- Chronogolf: 408 → ~1,700 (+1,300)  
- Quick18: 0 → ~100-300 (+200)

**Total: ~2,580 → ~5,280+ courses** (more than doubled)

And importantly, the GolfNow share drops from 62% to ~30%, making
your app genuinely differentiated.
