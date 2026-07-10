"""Port of municipality.html's neighborhoods dataset, tree catalog, and
pickRecommendation()/chooseIrrigation() scoring logic."""

from services.geo import haversine_km
from services.weather import irrigation_schedule

NEIGHBORHOODS = [
    {"id": "ulya", "name": "العليا", "green_count": 0, "soil": "sandy", "sun": "high", "lat": 26.3717, "lon": 43.8843},
    {"id": "jumayana", "name": "جميعانة", "green_count": 0, "soil": "sandy", "sun": "high", "lat": 26.3959, "lon": 43.8907},
    {"id": "naqeSharqi", "name": "النقع الشرقي", "green_count": 0, "soil": "sandy", "sun": "high", "lat": 26.3663, "lon": 43.9988},
    {"id": "mishaal", "name": "مشعل", "green_count": 1, "soil": "sandy", "sun": "high", "lat": 26.3274, "lon": 43.9519},
    {"id": "bishrRawda", "name": "البشر / الروضة", "green_count": 3, "soil": "sandy", "sun": "high", "lat": 26.3810, "lon": 43.9249},
    {"id": "iskan", "name": "الإسكان", "green_count": 4, "soil": "sandy", "sun": "high", "lat": 26.3823, "lon": 43.9289},
    {"id": "ofoq", "name": "الأفق", "green_count": 4, "soil": "sandy", "sun": "high", "lat": 26.3894, "lon": 43.9569},
    {"id": "nahdaMuntazah", "name": "النهضة / المنتزه", "green_count": 5, "soil": "sandy", "sun": "high", "lat": 26.3881, "lon": 43.9323},
    {"id": "subaikhiya", "name": "الصبيحية / البصيرية", "green_count": 7, "soil": "sandy", "sun": "high", "lat": 26.3404, "lon": 43.9495},
]

OTHER_NEIGHBORHOODS = [
    "الدعيسة", "الشماس", "الضاحي", "القاع البارد", "الوسيطاء", "الهدية", "وهطان", "الرفيعة", "الفاخرية", "السالمية",
    "الأخضر", "الزراعي", "الصفراء", "الأمن", "الفايزية", "اللابدية", "الجامعيين", "الراشد", "عين الذيب", "الموطأ",
    "ابن صبيح", "الناصرية", "البريكة", "العوازم", "النازية", "الخالدية", "العجيبة", "السادة", "السلام", "النصار",
    "قرطبة", "النقيب", "التخصصي", "غنامة", "المعارض", "التغيرة", "جبارة", "الريان", "سلطانة", "المطار القديم",
    "الحويزة", "الصقعا", "الصنقر", "البوطة", "الصالحية", "السبيعية", "الفايزي", "الربوة", "الهلال", "المرقب",
    "التعليم", "الخبيب", "الجردة", "الجنوب", "الغدير", "الرحاب", "الرابية", "الخزامى", "الزيتونة", "الواحة",
]

TREE_CATALOG = [
    {"name": "السدر", "drought": 3, "soil": ["sandy", "mixed"], "sun": ["high"]},
    {"name": "الغاف", "drought": 3, "soil": ["sandy", "mixed", "clay"], "sun": ["high"]},
    {"name": "الأثل", "drought": 3, "soil": ["sandy", "mixed"], "sun": ["high"]},
    {"name": "الكازوارينا", "drought": 2, "soil": ["sandy"], "sun": ["high"]},
    {"name": "نخيل التمر", "drought": 1, "soil": ["sandy"], "sun": ["high"]},
    {"name": "السرو", "drought": 1, "soil": ["mixed", "clay"], "sun": ["medium", "high"]},
    {"name": "الجاكرندا", "drought": 1, "soil": ["mixed"], "sun": ["medium"]},
]

NEED_LOCATION = {
    "high": "محاور الشوارع الرئيسية ومداخل المدينة",
    "mid": "الساحات العامة ومحيط المدارس",
    "low": "المواقف والأحياء الفرعية",
}
NEED_TAG_LABEL = {"high": "احتياج عالٍ 🔴", "mid": "احتياج متوسط 🟡", "low": "تغطية جيدة 🟢"}


def category_of(green_count):
    if green_count == 0:
        return "high"
    if green_count <= 3:
        return "mid"
    return "low"


for n in NEIGHBORHOODS:
    n["category"] = category_of(n["green_count"])

_BY_ID = {n["id"]: n for n in NEIGHBORHOODS}


def by_id(district_id):
    return _BY_ID.get(district_id)


def nearest_neighborhood(lat, lon, max_km=6):
    """Matches a farmer-reported location to a tracked neighborhood, so
    plant-disease reports can be attributed to a real district on the
    municipality's map. Returns None if nothing is close enough to be
    a meaningful match (farmer reporting from outside Bureidah, etc.)."""
    best, best_dist = None, None
    for n in NEIGHBORHOODS:
        dist = haversine_km(lat, lon, n["lat"], n["lon"])
        if best_dist is None or dist < best_dist:
            best, best_dist = n, dist
    if best_dist is not None and best_dist <= max_km:
        return best
    return None


def choose_irrigation(tree_name, district):
    if tree_name == "نخيل التمر":
        return {"method": "الري بالفقاعات أو التنقيط", "source": "تصنيف منصة ري للأشجار المثمرة"}
    if district["category"] == "high":
        return {
            "method": "الري بالتنقيط تحت السطحي",
            "source": "دليل كفاءة استهلاك المياه الوطني — لتقليل التبخر بمناطق الاحتياج العالي",
        }
    return {"method": "الري بالتنقيط السطحي", "source": "تصنيف منصة ري لأشجار الظل والزينة"}


def pick_recommendation(district, weather):
    need_weight = {"high": 1.4, "mid": 1.1, "low": 0.8}[district["category"]]
    scored = []
    for tree in TREE_CATALOG:
        score = 0
        if district["soil"] in tree["soil"]:
            score += 2
        if district["sun"] in tree["sun"]:
            score += 2
        score += tree["drought"] * need_weight
        scored.append({**tree, "score": score})
    scored.sort(key=lambda t: t["score"], reverse=True)
    best_tree = scored[0]

    irrigation = choose_irrigation(best_tree["name"], district)
    schedule = irrigation_schedule(weather)
    confidence = min(97, max(74, round(72 + best_tree["score"] * 3.2)))

    return {
        "location": NEED_LOCATION[district["category"]],
        "tree": best_tree["name"],
        "irrigation_method": irrigation["method"],
        "irrigation_source": irrigation["source"],
        "schedule": schedule,
        "confidence": confidence,
    }
