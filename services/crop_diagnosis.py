"""Port of farmer.html's sampleFrame()/renderDiagnosis() crop-health check.
Like light_analysis, the JS shim only samples raw pixels from the canvas
(unavoidably browser-only); the green/yellow/dark counting and the
diagnosis classification now run here."""

MANUAL_PRESETS = {
    "healthy": {"green": 0.72, "yellow": 0.08, "dark": 0.04},
    "yellow": {"green": 0.30, "yellow": 0.55, "dark": 0.05},
    "spots": {"green": 0.35, "yellow": 0.15, "dark": 0.42},
}


def _classify_frame(pixels):
    green = yellow = dark = total = 0
    for r, g, b in pixels:
        brightness = (r + g + b) / 3
        norm = 0.8 if brightness > 200 else 1
        rr, gg, bb = r * norm, g * norm, b * norm
        if gg > rr * 1.05 and gg > bb * 1.1:
            green += 1
        elif rr > 90 and gg > 70 and bb < gg * 0.75:
            yellow += 1
        elif brightness < 70:
            dark += 1
        total += 1
    if total == 0:
        return {"green": 0, "yellow": 0, "dark": 0}
    return {"green": green / total, "yellow": yellow / total, "dark": dark / total}


def average_frames(frames):
    """frames: list of pixel-triple lists, one per captured frame."""
    ratios = [_classify_frame(frame) for frame in frames]
    ratios = [r for r in ratios if r]
    if not ratios:
        return {"green": 0, "yellow": 0, "dark": 0}
    n = len(ratios)
    return {
        "green": sum(r["green"] for r in ratios) / n,
        "yellow": sum(r["yellow"] for r in ratios) / n,
        "dark": sum(r["dark"] for r in ratios) / n,
    }


def diagnose(ratios):
    green, yellow, dark = ratios["green"], ratios["yellow"], ratios["dark"]

    if dark > 0.25:
        return {
            "icon": "🕳️",
            "title": "احتمال إصابة فطرية أو بقع/ثقوب على الأوراق",
            "confidence": min(95, round(60 + dark * 90)),
            "description": "رصد فحص الألوان نسبة عالية من البقع الداكنة على الأوراق، وهذا مؤشر شائع لإصابة فطرية أو أضرار حشرية.",
            "treatment": "افحص السعف والجذع عن قرب بحثًا عن ثقوب أو إفرازات، وابعد النبتة عن باقي المحصول مؤقتًا، وبلّغ الجهة الزراعية المختصة إذا اتسعت البقع خلال أيام.",
            "tip_class": "",
        }
    if yellow > 0.35:
        return {
            "icon": "🍂",
            "title": "احتمال اصفرار الأوراق (نقص عناصر غذائية أو إجهاد ري)",
            "confidence": min(93, round(55 + yellow * 80)),
            "description": "نسبة الاصفرار في الأوراق مرتفعة، وغالبًا ما يعود هذا لنقص عناصر غذائية أو ري غير منتظم.",
            "treatment": "راجع جدول الري والتسميد، وتأكد من عدم تجمّع الماء عند الجذور، وتابع التطور خلال أسبوع.",
            "tip_class": "",
        }
    return {
        "icon": "🌿",
        "title": "المحصول يبدو سليمًا بصريًا",
        "confidence": min(96, round(65 + green * 40)),
        "description": "نسبة اللون الأخضر في الأوراق طبيعية ولا توجد مؤشرات واضحة على مرض أو إجهاد.",
        "treatment": "استمر على نفس روتين العناية، وأعد الفحص دوريًا خصوصًا في فصل الصيف.",
        "tip_class": "ok",
    }


def diagnose_preset(sample_key):
    ratios = MANUAL_PRESETS.get(sample_key)
    if not ratios:
        return None
    return diagnose(ratios)
