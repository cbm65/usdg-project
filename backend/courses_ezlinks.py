# EZLinks courses - direct tee sheet API (real-time data)
# Each group is a subdomain on ezlinksgolf.com with its own set of courses
# default_rate_id = the "Public" / standard 18-hole rate type to filter on

EZLINKS_GROUPS = [
    {
        "subdomain": "cityofaurora",
        "default_rate_id": 19011,
        "courses": [
            {"ezlinks_course_id": 6386, "name": "Aurora Hills Golf Course", "state": "CO", "city": "Aurora", "latitude": 39.7011, "longitude": -104.8588},
            {"ezlinks_course_id": 6474, "name": "Meadow Hills Golf Course", "state": "CO", "city": "Aurora", "latitude": 39.6506538, "longitude": -104.819725},
            {"ezlinks_course_id": 19921, "name": "Murphy Creek Golf Course", "state": "CO", "city": "Aurora", "latitude": 39.68549, "longitude": -104.707649},
            {"ezlinks_course_id": 19197, "name": "Saddle Rock Golf Course", "state": "CO", "city": "Aurora", "latitude": 39.5958481, "longitude": -104.7362},
            {"ezlinks_course_id": 6516, "name": "Springhill Golf Course", "state": "CO", "city": "Aurora", "latitude": 39.7305832, "longitude": -104.77993},
        ],
    },
]

# Flatten into a list matching the pattern of other course files
EZLINKS_COURSES = []
for group in EZLINKS_GROUPS:
    for course in group["courses"]:
        EZLINKS_COURSES.append({
            **course,
            "subdomain": group["subdomain"],
            "default_rate_id": group["default_rate_id"],
        })
