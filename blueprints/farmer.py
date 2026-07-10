import base64
import binascii
import uuid

from flask import Blueprint, render_template, request, jsonify, session
from firebase_admin import firestore as admin_firestore

from firebase_client import db
from services.crop_diagnosis import average_frames, diagnose, diagnose_preset
from services.plant_vision import (
    diagnose_photo, chat_reply, is_configured, VisionError,
    NOT_CONFIGURED_RESULT, UNAVAILABLE_RESULT,
)
from services.pest_alerts import alerts_for_location

CHAT_HISTORY_LIMIT = 20
CHAT_MESSAGE_MAX_CHARS = 2000
CHAT_NOT_CONFIGURED_REPLY = "الشات مو مفعّل بعد، لازم يتم إعداد مفتاح OpenAI على الخادم أولًا."
CHAT_UNAVAILABLE_REPLY = "حدثت مشكلة بالاتصال بالمساعد الزراعي، حاول مرة أخرى بعد قليل."

CHAT_SESSIONS_COLLECTION = "farmerChatSessions"
CHAT_SESSIONS_LIST_LIMIT = 20

bp = Blueprint("farmer", __name__, url_prefix="/farmer")


def _guest_uid():
    """The farmer portal has no login — each browser session gets a random
    id (stored in the Flask session cookie) so its chat history stays
    scoped to it, without requiring an account."""
    if "guest_uid" not in session:
        session["guest_uid"] = str(uuid.uuid4())
    return session["guest_uid"]


def _decode_data_url(data_url):
    try:
        _, encoded = data_url.split(",", 1)
        return base64.b64decode(encoded)
    except (ValueError, binascii.Error):
        return None


def _create_chat_session(uid, diagnosis):
    ref = db().collection(CHAT_SESSIONS_COLLECTION).document()
    ref.set({
        "uid": uid,
        "diagnosis": diagnosis,
        "messages": [],
        "createdAt": admin_firestore.SERVER_TIMESTAMP,
    })
    return ref.id


def _append_chat_messages(uid, session_id, new_messages):
    ref = db().collection(CHAT_SESSIONS_COLLECTION).document(session_id)
    snap = ref.get()
    if not snap.exists or snap.to_dict().get("uid") != uid:
        return False
    data = snap.to_dict()
    messages = data.get("messages", [])
    messages.extend(new_messages)
    ref.update({"messages": messages})
    return True


def _list_chat_sessions(uid, limit=CHAT_SESSIONS_LIST_LIMIT):
    # Filtering by uid only (no order_by) avoids needing a composite Firestore
    # index; sort happens in Python instead.
    docs = db().collection(CHAT_SESSIONS_COLLECTION).where("uid", "==", uid).stream()
    sessions = []
    for d in docs:
        data = d.to_dict()
        created = data.get("createdAt")
        sessions.append({
            "id": d.id,
            "title": (data.get("diagnosis") or {}).get("title", "—"),
            "icon": (data.get("diagnosis") or {}).get("icon", "🌿"),
            "sort_key": created.timestamp() if created else 0,
        })
    sessions.sort(key=lambda s: s["sort_key"], reverse=True)
    for s in sessions:
        del s["sort_key"]
    return sessions[:limit]


def _get_chat_session(uid, session_id):
    snap = db().collection(CHAT_SESSIONS_COLLECTION).document(session_id).get()
    if not snap.exists:
        return None
    data = snap.to_dict()
    if data.get("uid") != uid:
        return None
    return {"diagnosis": data.get("diagnosis"), "messages": data.get("messages", [])}


@bp.route("")
def dashboard():
    alerts = alerts_for_location()
    return render_template("farmer.html", alerts=alerts)


@bp.route("/diagnose-crop", methods=["POST"])
def diagnose_crop():
    body = request.get_json(silent=True, force=True) or {}

    if "sample" in body:
        result = diagnose_preset(body["sample"])
        if result is None:
            return jsonify({"error": "invalid_sample"}), 400
        return jsonify(result)

    if "image" in body:
        image_bytes = _decode_data_url(body["image"])
        if image_bytes is None:
            return jsonify({"error": "invalid_image"}), 400
        if not is_configured():
            return jsonify(NOT_CONFIGURED_RESULT)
        try:
            result = diagnose_photo(image_bytes)
        except VisionError:
            return jsonify(UNAVAILABLE_RESULT)

        result["session_id"] = _create_chat_session(_guest_uid(), result)
        return jsonify(result)

    frames = body.get("frames") or []
    if not frames:
        return jsonify({"error": "no_frames"}), 400
    ratios = average_frames(frames)
    return jsonify(diagnose(ratios))


@bp.route("/chat-sessions")
def chat_sessions():
    return jsonify({"sessions": _list_chat_sessions(_guest_uid())})


@bp.route("/chat-sessions/<session_id>")
def chat_session_detail(session_id):
    chat = _get_chat_session(_guest_uid(), session_id)
    if chat is None:
        return jsonify({"error": "not_found"}), 404
    return jsonify(chat)


@bp.route("/chat", methods=["POST"])
def chat():
    body = request.get_json(silent=True, force=True) or {}
    raw_messages = body.get("messages")
    diagnosis = body.get("diagnosis") if isinstance(body.get("diagnosis"), dict) else None
    session_id = body.get("session_id") if isinstance(body.get("session_id"), str) else None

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
        return jsonify({"reply": CHAT_NOT_CONFIGURED_REPLY})

    try:
        reply = chat_reply(messages, diagnosis)
    except VisionError:
        return jsonify({"reply": CHAT_UNAVAILABLE_REPLY})

    if session_id:
        _append_chat_messages(
            _guest_uid(), session_id,
            [messages[-1], {"role": "assistant", "content": reply}],
        )

    return jsonify({"reply": reply})


@bp.route("/pest-alerts", methods=["POST"])
def pest_alerts():
    body = request.get_json(silent=True, force=True) or {}
    lat = body.get("lat")
    lon = body.get("lon")
    alerts = alerts_for_location(lat, lon)
    return jsonify({"alerts": alerts, "located": lat is not None and lon is not None})
