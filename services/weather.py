"""Port of loadWeather()/renderWeatherStrip()/irrigationSchedule()
(municipality.html). Used a browser fetch() straight to Open-Meteo; that
call now happens server-side."""

import requests

BUREIDAH_LAT = 26.3260
BUREIDAH_LON = 43.9750


def fetch_municipality_weather():
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={BUREIDAH_LAT}&longitude={BUREIDAH_LON}"
        "&current=temperature_2m,relative_humidity_2m"
        "&daily=et0_fao_evapotranspiration,precipitation_probability_max"
        "&timezone=auto"
    )
    try:
        resp = requests.get(url, timeout=8)
        resp.raise_for_status()
        data = resp.json()
        return {
            "temp": data["current"]["temperature_2m"],
            "humidity": data["current"]["relative_humidity_2m"],
            "rain_prob": data["daily"]["precipitation_probability_max"][0],
            "et0": data["daily"]["et0_fao_evapotranspiration"][0],
        }
    except (requests.RequestException, KeyError, IndexError):
        return None


def municipality_weather_strip(weather):
    if weather is None:
        return "🌤️ تعذّر جلب طقس بريدة الآن — جدول الري الظاهر افتراضي مؤقتًا"
    w = weather
    strip = f"🌡️ طقس بريدة الآن: {round(w['temp'])}°م · رطوبة {round(w['humidity'])}% · احتياج مائي (ET0) {w['et0']:.1f} مم/يوم"
    if w["rain_prob"] >= 30:
        strip += f" · فرصة أمطار {w['rain_prob']}%"
    return strip


def irrigation_schedule(weather):
    """Port of irrigationSchedule(): computed from real Bureidah weather,
    not a fixed schedule."""
    if weather is None:
        return "كل يومين صباحًا (جدول افتراضي لحين توفر الاتصال)"
    w = weather
    if w["rain_prob"] >= 30:
        return f"أجّلوا الري — فرصة أمطار {w['rain_prob']}%"
    if w["et0"] >= 9:
        return f"يوميًا في الصباح الباكر (إجهاد مائي مرتفع، ET0 {w['et0']:.1f} مم)"
    if w["et0"] >= 6:
        return f"كل يومين صباحًا أو بعد العصر (ET0 {w['et0']:.1f} مم)"
    return f"كل 3-4 أيام — احتياج مائي منخفض حاليًا (ET0 {w['et0']:.1f} مم)"
