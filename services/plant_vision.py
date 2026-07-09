"""Real plant/crop diagnosis for the farmer dashboard, using OpenAI's
vision-capable chat model instead of a narrow fixed-class classifier.
Given an arbitrary photo, it reasons in three steps: is this actually a
plant, does it look healthy, and if not, what's visibly wrong — instead of
being limited to a small pre-trained set of classes. Also exposes a plain
follow-up chat so the farmer can ask questions about a diagnosis.

If OPENAI_API_KEY isn't configured, callers should fall back to
services/crop_diagnosis.diagnose() so the app still works without it.
"""

import base64
import json

from openai import OpenAI, OpenAIError

from config import Config

SYSTEM_PROMPT = """أنت مساعد زراعي خبير يفحص صور النباتات (خصوصًا نخيل التمر) للمزارعين في القصيم بالسعودية.
حلّل الصورة المرسلة وأرجع النتيجة بصيغة JSON فقط بهذا الشكل بالضبط، بدون أي نص خارج الـ JSON:

{
  "is_plant": true أو false,
  "status": "not_plant" أو "healthy" أو "issue",
  "icon": "إيموجي واحد مناسب",
  "title": "عنوان قصير بالعربي يلخص الحالة",
  "description": "وصف تفصيلي (جملتين إلى أربع جمل) للحالة أو المرض وسببه المحتمل",
  "treatment": "خطوات علاج أو عناية عملية ومحددة (جملتين إلى أربع جمل)",
  "confidence": رقم من 0 إلى 100 يمثل ثقتك بالتشخيص
}

قواعد مهمة:
- إذا الصورة ما تبين نبتة أو نخلة أو جزء منها بشكل واضح (مثلاً صورة شخص، غرفة، شيء عشوائي): اجعل is_plant=false وstatus="not_plant"، والعنوان يطلب من المستخدم تصوير النبتة بوضوح، ووضّح في description ليش ما قدرت تفحص، وفي treatment اطلب صورة أوضح.
- إذا الصورة تبين نبتة سليمة بصريًا: status="healthy"، واذكر في description علامات السلامة اللي شفتها، وفي treatment نصائح عناية وقائية.
- إذا فيه علامات مرض أو آفة أو نقص غذائي واضح: status="issue"، واشرح في description المشكلة المحتملة وسببها، وفي treatment خطوات علاج عملية ومرتبة.
- كن صادقًا بنسبة الثقة، لا تبالغ فيها إذا الصورة غير واضحة."""

CHAT_SYSTEM_PROMPT = """أنت مساعد زراعي خبير تتكلم مع مزارعين في القصيم بالسعودية، خصوصًا بخصوص نخيل التمر والنباتات الأخرى.
جاوب بإيجاز ووضوح بالعربي، بأسلوب عملي ومباشر، وأعط خطوات قابلة للتطبيق فعليًا.
إذا سُئلت عن شي خارج نطاق الزراعة، وجّه المستخدم بلطف للسؤال عن شي متعلق بالزراعة أو النباتات."""

MAX_TOKENS = 600
CHAT_MAX_TOKENS = 400

NOT_CONFIGURED_RESULT = {
    "icon": "⚙️",
    "title": "فحص الذكاء الاصطناعي غير مفعّل بعد",
    "confidence": 0,
    "description": "لم يتم إعداد مفتاح OpenAI على الخادم بعد، فما قدرنا نحلل الصورة فعليًا.",
    "treatment": "استخدم الأزرار اليدوية أدناه كبديل مؤقت.",
    "tip_class": "",
}

UNAVAILABLE_RESULT = {
    "icon": "📡",
    "title": "تعذّر الاتصال بخدمة التحليل",
    "confidence": 0,
    "description": "حدثت مشكلة اتصال بخدمة الذكاء الاصطناعي.",
    "treatment": "حاول مرة أخرى بعد قليل أو استخدم الأزرار اليدوية أدناه.",
    "tip_class": "",
}

NOT_A_PLANT_FALLBACK_TITLE = "الصورة ما تبين نبتة واضحة"
NOT_A_PLANT_FALLBACK_TREATMENT = "الرجاء تصوير النخلة أو النبتة بشكل واضح وإعادة المحاولة."


class VisionError(Exception):
    pass


def is_configured():
    return bool(Config.OPENAI_API_KEY)


def diagnose_photo(image_bytes):
    """Returns {icon, title, confidence, description, treatment, tip_class}."""
    if not is_configured():
        raise VisionError("missing_api_key")

    client = OpenAI(api_key=Config.OPENAI_API_KEY)
    b64 = base64.b64encode(image_bytes).decode("ascii")
    data_url = f"data:image/jpeg;base64,{b64}"

    try:
        response = client.chat.completions.create(
            model=Config.OPENAI_VISION_MODEL,
            response_format={"type": "json_object"},
            max_tokens=MAX_TOKENS,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "افحص هذه الصورة وأرجع النتيجة بصيغة JSON."},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
        )
    except OpenAIError as e:
        raise VisionError(str(e)) from e

    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
    except (ValueError, TypeError) as e:
        raise VisionError(f"invalid_json_response: {e}") from e

    return _to_result(data)


def _to_result(data):
    status = data.get("status")
    confidence = data.get("confidence")
    confidence = max(0, min(99, round(confidence))) if isinstance(confidence, (int, float)) else 0

    if status == "not_plant" or data.get("is_plant") is False:
        return {
            "icon": data.get("icon") or "📷",
            "title": data.get("title") or NOT_A_PLANT_FALLBACK_TITLE,
            "confidence": confidence,
            "description": data.get("description") or "",
            "treatment": data.get("treatment") or NOT_A_PLANT_FALLBACK_TREATMENT,
            "tip_class": "",
        }

    tip_class = "ok" if status == "healthy" else ""
    return {
        "icon": data.get("icon") or ("🌿" if status == "healthy" else "⚠️"),
        "title": data.get("title") or "—",
        "confidence": confidence,
        "description": data.get("description") or "",
        "treatment": data.get("treatment") or "",
        "tip_class": tip_class,
    }


def chat_reply(messages, diagnosis=None):
    """messages: list of {"role": "user"|"assistant", "content": str}.
    diagnosis: optional dict from diagnose_photo(), used to give the model
    context about what it just told the farmer."""
    if not is_configured():
        raise VisionError("missing_api_key")

    client = OpenAI(api_key=Config.OPENAI_API_KEY)

    system = CHAT_SYSTEM_PROMPT
    if diagnosis:
        system += (
            "\n\nآخر تشخيص أعطيته للمستخدم على صورة نبتته:\n"
            f"العنوان: {diagnosis.get('title', '')}\n"
            f"الوصف: {diagnosis.get('description', '')}\n"
            f"العلاج المقترح: {diagnosis.get('treatment', '')}\n"
            "استخدم هذا السياق إذا سأل المستخدم أسئلة متابعة عنه."
        )

    full_messages = [{"role": "system", "content": system}] + messages

    try:
        response = client.chat.completions.create(
            model=Config.OPENAI_VISION_MODEL,
            max_tokens=CHAT_MAX_TOKENS,
            messages=full_messages,
        )
    except OpenAIError as e:
        raise VisionError(str(e)) from e

    return response.choices[0].message.content
