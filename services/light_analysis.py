"""Port of citizen.html's captureBtn handler: classifies ambient light
from sampled camera pixels. The browser can only read canvas pixel data
itself, so the JS shim samples pixels (same every-40th-byte stride as the
original) and posts the [r, g, b] triples here; all the actual math and
classification now happen in Python."""

import math

LIGHT_LABELS = {"low": "منخفضة 🌑", "medium": "متوسطة 🔆", "high": "قوية ☀️"}


def analyze_light(pixels):
    """pixels: list of [r, g, b] samples from the captured frame."""
    if not pixels:
        return None

    total = 0.0
    total_sq = 0.0
    count = 0
    for r, g, b in pixels:
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        total += lum
        total_sq += lum * lum
        count += 1

    avg = total / count
    variance = max(0.0, (total_sq / count) - avg * avg)
    confidence = min(97, max(72, round(72 + math.sqrt(variance) / 3)))
    level = "low" if avg < 85 else ("medium" if avg < 165 else "high")

    return {"level": level, "confidence": confidence, "label": LIGHT_LABELS[level]}
