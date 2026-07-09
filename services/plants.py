"""Port of the plant catalog and matching score from citizen.html's
`plants` array and `levelScore()`/suggestBtn handler."""

PLANTS = [
    {"name": "صبار الألوفيرا", "light": ["medium", "high"], "space": ["small"],
     "price": 15, "nursery": "مشتل الروضة – بريدة", "note": "صيانة قليلة جدًا وفوائده طبية معروفة"},
    {"name": "نبات الغار", "light": ["medium"], "space": ["medium"],
     "price": 25, "nursery": "مشتل الواحة الخضراء – عنيزة", "note": "رائحة عطرية ومناسب للحدائق الصغيرة"},
    {"name": "الجهنمية", "light": ["high"], "space": ["medium", "large"],
     "price": 30, "nursery": "مشتل النخيل الذهبي – بريدة", "note": "ألوان زاهية ويتحمل حر الصيف بامتياز"},
    {"name": "إكليل الجبل", "light": ["high"], "space": ["small", "medium"],
     "price": 12, "nursery": "مشتل الروضة – بريدة", "note": "عطري ويتحمل الجفاف بشكل ممتاز"},
    {"name": "شتلة سدر", "light": ["high"], "space": ["large"],
     "price": 40, "nursery": "مشتل بريدة الزراعي", "note": "شجرة محلية أصيلة تناسب مناخ القصيم"},
    {"name": "الياسمين", "light": ["medium"], "space": ["medium"],
     "price": 20, "nursery": "مشتل الواحة الخضراء – عنيزة", "note": "رائحة مميزة ويحتاج ريًا معتدلًا"},
    {"name": "نخيل الزينة", "light": ["high"], "space": ["large"],
     "price": 60, "nursery": "مشتل النخيل الذهبي – بريدة", "note": "يعطي طابعًا محليًا أصيلًا للحديقة"},
    {"name": "الصبار الشوكي الزخرفي", "light": ["high"], "space": ["small"],
     "price": 10, "nursery": "مشتل بريدة الزراعي", "note": "شبه معدوم الاحتياج للري"},
    {"name": "نبات البوتس", "light": ["low"], "space": ["small"],
     "price": 18, "nursery": "مشتل الروضة – بريدة", "note": "مثالي للأماكن الداخلية قليلة الإضاءة"},
    {"name": "زنبق السلام", "light": ["low", "medium"], "space": ["small", "medium"],
     "price": 22, "nursery": "مشتل الواحة الخضراء – عنيزة", "note": "ينقّي الهواء ويناسب الغرف الداخلية"},
    {"name": "شتلة ليمون", "light": ["high"], "space": ["large"],
     "price": 45, "nursery": "مشتل بريدة الزراعي", "note": "مثمر ويحتاج شمس مباشرة معظم اليوم"},
    {"name": "الحناء", "light": ["medium", "high"], "space": ["medium"],
     "price": 18, "nursery": "مشتل النخيل الذهبي – بريدة", "note": "نبات تراثي يتحمل حرارة القصيم"},
]

LIGHT_ORDER = ["low", "medium", "high"]
SPACE_ORDER = ["small", "medium", "large"]


def _level_score(selected, accepted, order):
    if selected in accepted:
        return 1
    sel_idx = order.index(selected)
    is_adjacent = any(abs(order.index(a) - sel_idx) == 1 for a in accepted)
    return 0.4 if is_adjacent else 0


def suggest_plants(light_level, space_level):
    if light_level not in LIGHT_ORDER or space_level not in SPACE_ORDER:
        return []
    scored = []
    for plant in PLANTS:
        light_part = _level_score(light_level, plant["light"], LIGHT_ORDER) * 0.65
        space_part = _level_score(space_level, plant["space"], SPACE_ORDER) * 0.35
        match = round((light_part + space_part) * 100)
        scored.append({**plant, "match": match})
    scored.sort(key=lambda p: p["match"], reverse=True)
    return scored[:3]
