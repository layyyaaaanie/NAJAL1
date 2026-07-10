from flask import Blueprint, render_template, request, jsonify

from auth import login_required
from services.neighborhoods import (
    NEIGHBORHOODS, OTHER_NEIGHBORHOODS, NEED_TAG_LABEL, by_id, pick_recommendation,
)
from services.weather import fetch_municipality_weather, municipality_weather_strip
from services.city_advisor import (
    generate_plan, chat_reply, is_configured, AdvisorError,
)

bp = Blueprint("municipality", __name__, url_prefix="/municipality")

ADVISOR_NOT_CONFIGURED_REPLY = "المستشار الذكي غير مفعّل بعد، لازم يتم إعداد مفتاح OpenAI على الخادم أولًا."
ADVISOR_UNAVAILABLE_REPLY = "حدثت مشكلة بالاتصال بالمستشار الذكي، حاول مرة أخرى بعد قليل."
CHAT_HISTORY_LIMIT = 20
CHAT_MESSAGE_MAX_CHARS = 2000


@bp.route("")
@login_required("municipality")
def dashboard():
    weather = fetch_municipality_weather()

    counts = {"high": 0, "mid": 0, "low": 0}
    for n in NEIGHBORHOODS:
        counts[n["category"]] += 1

    return render_template(
        "municipality.html",
        neighborhoods=NEIGHBORHOODS,
        need_tag_label=NEED_TAG_LABEL,
        other_neighborhoods=OTHER_NEIGHBORHOODS,
        counts=counts,
        weather_strip=municipality_weather_strip(weather),
    )


@bp.route("/recommendation/<district_id>")
@login_required("municipality")
def recommendation(district_id):
    district = by_id(district_id)
    if district is None:
        return jsonify({"error": "unknown_district"}), 404
    weather = fetch_municipality_weather()
    rec = pick_recommendation(district, weather)
    return jsonify({
        "district": {"id": district["id"], "name": district["name"], "category": district["category"],
                      "green_count": district["green_count"]},
        "need_tag_label": NEED_TAG_LABEL[district["category"]],
        "recommendation": rec,
    })


@bp.route("/generate-plan", methods=["POST"])
@login_required("municipality")
def generate_plan_route():
    if not is_configured():
        return jsonify({"error": "not_configured", "message": ADVISOR_NOT_CONFIGURED_REPLY}), 200
    weather = fetch_municipality_weather()
    try:
        plan = generate_plan(weather)
    except AdvisorError:
        return jsonify({"error": "unavailable", "message": ADVISOR_UNAVAILABLE_REPLY}), 200
    return jsonify({"plan": plan})


@bp.route("/advisor-chat", methods=["POST"])
@login_required("municipality")
def advisor_chat():
    body = request.get_json(silent=True, force=True) or {}
    raw_messages = body.get("messages")
    plan_text = body.get("plan") if isinstance(body.get("plan"), str) else None

    if not isinstance(raw_messages, list):
        return jsonify({"error": "invalid_messages"}), 400

    messages = []
    for m in raw_messages[-CHAT_HISTORY_LIMIT:]:
        if not isinstance(m, dict):
            continue
        role = m.get("role")
        content = m.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            messages.append({"role": role, "content": content.strip()[:CHAT_MESSAGE_MAX_CHARS]})

    if not messages:
        return jsonify({"error": "empty_message"}), 400

    if not is_configured():
        return jsonify({"reply": ADVISOR_NOT_CONFIGURED_REPLY})

    try:
        reply = chat_reply(messages, plan_text)
    except AdvisorError:
        return jsonify({"reply": ADVISOR_UNAVAILABLE_REPLY})

    return jsonify({"reply": reply})
