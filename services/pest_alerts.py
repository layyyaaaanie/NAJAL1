"""Port of farmer.html's outbreaks dataset, haversineKm(), and
renderAlerts() sorting/formatting logic."""

import math

OUTBREAKS = [
    {"name": "سوسة النخيل الحمراء", "icon": "🪲", "severity": "high", "lat": 26.30, "lon": 43.93,
     "tip": "افحص جذوع النخيل عن ثقوب، وبلّغ الجهة الزراعية فورًا."},
    {"name": "حفار ساق النخيل", "icon": "🐛", "severity": "mid", "lat": 26.36, "lon": 44.03,
     "tip": "راقب ثقوب الساق أو ذبول السعف، وقلّل جروح التقليم."},
    {"name": "تبقّع الأوراق الفطري", "icon": "🍁", "severity": "mid", "lat": 26.09, "lon": 43.99,
     "tip": "حسّن التهوية، وقلّل الري المباشر على الأوراق."},
    {"name": "المن (حشرة المن)", "icon": "🐞", "severity": "low", "lat": 26.55, "lon": 43.70,
     "tip": "افحص أسفل الأوراق دوريًا، واستخدم صابونًا زراعيًا مخففًا."},
]

SEVERITY_LABEL = {"high": "حرجة", "mid": "متوسطة", "low": "منخفضة"}
FALLBACK_DISTANCES = [5, 12, 18, 24]


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def alerts_for_location(user_lat=None, user_lon=None):
    with_dist = []
    for i, outbreak in enumerate(OUTBREAKS):
        if user_lat is not None and user_lon is not None:
            dist = haversine_km(user_lat, user_lon, outbreak["lat"], outbreak["lon"])
        else:
            dist = FALLBACK_DISTANCES[i]
        with_dist.append({**outbreak, "dist": dist, "severity_label": SEVERITY_LABEL[outbreak["severity"]]})
    with_dist.sort(key=lambda o: o["dist"])
    return with_dist
