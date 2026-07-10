"""AI city-planning advisor for the municipality dashboard. Synthesizes
the real district data (need level, soil, sun exposure) already in
services/neighborhoods.py plus live Bureidah weather into a written,
prioritized greening action plan, and answers follow-up questions about
it — same OpenAI chat pattern already proven in services/plant_vision.py
for the farmer assistant, reused here for a different persona/context.
"""

from openai import OpenAI, OpenAIError

from config import Config
from services.neighborhoods import NEIGHBORHOODS

PLAN_SYSTEM_PROMPT = """أنت مستشار تخطيط حضري وزراعي خبير تساعد بلدية بريدة في تحديد أولويات التشجير.
سترجع خطة عمل شهرية موجزة ومنظمة بنص عادي فقط بالعربي — بدون أي رموز Markdown إطلاقًا
(لا تستخدم ### ولا ** ولا أي تنسيق، فقط عناوين مكتوبة بشكل طبيعي وأسطر جديدة وشرطات - للقوائم).
تتضمن الخطة:
1. أهم 3 أحياء تحتاج تدخل عاجل هذا الشهر ولماذا (استند لمستوى الاحتياج والطقس وبلاغات المزارعين المعطاة)
2. توصية عملية لكل حي من الثلاثة (نوع الشجرة المناسبة وطريقة الري)
3. إذا فيه بلاغات مزارعين عاجلة (أمراض أو آفات) اذكرها صراحة كأولوية واقترح إجراء عملي لها
4. ملاحظة ختامية قصيرة عن أولوية استخدام المياه حسب حالة الطقس الحالية

كن محددًا ومباشرًا، بدون مقدمات طويلة."""

CHAT_SYSTEM_PROMPT = """أنت مستشار تخطيط حضري وزراعي خبير تتحاور مع موظف بلدية بريدة حول خطة التشجير
التي اقترحتها. جاوب بإيجاز ووضوح بالعربي، بأسلوب عملي مباشر."""

PLAN_MAX_TOKENS = 700
CHAT_MAX_TOKENS = 400


class AdvisorError(Exception):
    pass


def is_configured():
    return bool(Config.OPENAI_API_KEY)


def _districts_summary():
    lines = []
    for n in NEIGHBORHOODS:
        lines.append(
            f"- {n['name']}: مستوى الاحتياج={n['category']}, عناصر خضراء قريبة={n['green_count']}, "
            f"نوع التربة={n['soil']}, التعرض للشمس={n['sun']}"
        )
    return "\n".join(lines)


def _weather_summary(weather):
    if weather is None:
        return "تعذّر جلب بيانات الطقس الحالية."
    return (
        f"الحرارة {round(weather['temp'])}°م، رطوبة {round(weather['humidity'])}%، "
        f"احتياج مائي (ET0) {weather['et0']:.1f} مم/يوم، احتمال أمطار {weather['rain_prob']}%."
    )


def _reports_summary(reports):
    if not reports:
        return "لا توجد بلاغات جديدة من المزارعين حاليًا."
    lines = []
    for r in reports:
        place = r.get("neighborhood_name") or "موقع غير محدد على الخريطة"
        title = (r.get("diagnosis") or {}).get("title", "بلاغ بدون تفاصيل")
        lines.append(f"- {place}: {title} (بلّغ عنه {r.get('farmer_name', 'زائر')})")
    return "\n".join(lines)


def generate_plan(weather, reports=None):
    if not is_configured():
        raise AdvisorError("missing_api_key")

    client = OpenAI(api_key=Config.OPENAI_API_KEY)
    user_content = (
        f"بيانات أحياء بريدة الحالية:\n{_districts_summary()}\n\n"
        f"طقس بريدة الآن:\n{_weather_summary(weather)}\n\n"
        f"بلاغات حديثة من مزارعين عن مشاكل بالنباتات (عبر لوحة المزارع):\n{_reports_summary(reports)}\n\n"
        "أعطني خطة العمل الشهرية."
    )

    try:
        response = client.chat.completions.create(
            model=Config.OPENAI_VISION_MODEL,
            max_tokens=PLAN_MAX_TOKENS,
            messages=[
                {"role": "system", "content": PLAN_SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
        )
    except OpenAIError as e:
        raise AdvisorError(str(e)) from e

    return response.choices[0].message.content


def chat_reply(messages, plan_text=None):
    if not is_configured():
        raise AdvisorError("missing_api_key")

    client = OpenAI(api_key=Config.OPENAI_API_KEY)
    system = CHAT_SYSTEM_PROMPT
    if plan_text:
        system += f"\n\nخطة العمل الحالية التي اقترحتها:\n{plan_text}"

    full_messages = [{"role": "system", "content": system}] + messages
    try:
        response = client.chat.completions.create(
            model=Config.OPENAI_VISION_MODEL,
            max_tokens=CHAT_MAX_TOKENS,
            messages=full_messages,
        )
    except OpenAIError as e:
        raise AdvisorError(str(e)) from e

    return response.choices[0].message.content
