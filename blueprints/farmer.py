import base64
import binascii
import uuid

from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from firebase_admin import firestore as admin_firestore

from auth import login_user, logout_user, current_user, normalize_phone, is_valid_saudi_phone
from firebase_client import (
    db, synthetic_email, sign_in_with_password, sign_up_with_password,
    auth_error_message, AuthError,
)
from services.crop_diagnosis import average_frames, diagnose, diagnose_preset
from services.plant_vision import (
    diagnose_photo, chat_reply, is_configured, VisionError,
    NOT_CONFIGURED_RESULT, UNAVAILABLE_RESULT,
)
from services.neighborhoods import nearest_neighborhood

CHAT_HISTORY_LIMIT = 20
CHAT_MESSAGE_MAX_CHARS = 2000
CHAT_NOT_CONFIGURED_REPLY = "الشات مو مفعّل بعد، لازم يتم إعداد مفتاح OpenAI على الخادم أولًا."
CHAT_UNAVAILABLE_REPLY = "حدثت مشكلة بالاتصال بالمساعد الزراعي، حاول مرة أخرى بعد قليل."

CHAT_SESSIONS_COLLECTION = "farmerChatSessions"
CHAT_SESSIONS_LIST_LIMIT = 20

ROLE = "farmer"

bp = Blueprint("farmer", __name__, url_prefix="/farmer")


# ============ هوية المستخدم: زائر (بمعرّف جلسة) أو مزارع مسجّل دخول ============

def _guest_uid():
    if "guest_uid" not in session:
        session["guest_uid"] = str(uuid.uuid4())
    return session["guest_uid"]


def _current_uid_and_name():
    user = current_user()
    if user and user["role"] == ROLE:
        return user["uid"], user["name"]
    return _guest_uid(), "زائر"


def _decode_data_url(data_url):
    try:
        _, encoded = data_url.split(",", 1)
        return base64.b64decode(encoded)
    except (ValueError, binascii.Error):
        return None


# ============ جلسات الفحص/المحادثة. البلاغ للبلدية يصير فقط لما المزارع
# يضغط "أبلغ البلدية" صراحة — ما يصير تلقائي عند التشخيص ============

def _should_report(diagnosis):
    return diagnosis.get("status") != "not_plant" and diagnosis.get("tip_class") != "ok"


def _create_chat_session(uid, diagnosis):
    ref = db().collection(CHAT_SESSIONS_COLLECTION).document()
    ref.set({
        "uid": uid,
        "diagnosis": diagnosis,
        "messages": [],
        "createdAt": admin_firestore.SERVER_TIMESTAMP,
    })
    return ref.id


def _finalize_diagnosis(result):
    uid, _ = _current_uid_and_name()
    result["session_id"] = _create_chat_session(uid, result)
    result["can_report"] = _should_report(result)
    return result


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
            "report_status": data.get("report_status"),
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
    diagnosis = data.get("diagnosis")
    return {
        "diagnosis": diagnosis,
        "messages": data.get("messages", []),
        "report_status": data.get("report_status"),
        "neighborhood_name": data.get("neighborhood_name"),
        "can_report": _should_report(diagnosis) if diagnosis else False,
    }


@bp.route("")
def dashboard():
    user = current_user()
    is_farmer = bool(user and user["role"] == ROLE)
    show_chooser = not is_farmer and not session.get("guest_started")
    return render_template("farmer.html", show_chooser=show_chooser)


@bp.route("/diagnose-crop", methods=["POST"])
def diagnose_crop():
    body = request.get_json(silent=True, force=True) or {}

    if "sample" in body:
        result = diagnose_preset(body["sample"])
        if result is None:
            return jsonify({"error": "invalid_sample"}), 400
        return jsonify(_finalize_diagnosis(result))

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
        return jsonify(_finalize_diagnosis(result))

    frames = body.get("frames") or []
    if not frames:
        return jsonify({"error": "no_frames"}), 400
    ratios = average_frames(frames)
    return jsonify(_finalize_diagnosis(diagnose(ratios)))


@bp.route("/report", methods=["POST"])
def submit_report():
    """Turns an existing diagnosis session into a municipality-visible
    report — only called when the farmer explicitly asks to report it,
    never automatically at diagnosis time."""
    body = request.get_json(silent=True, force=True) or {}
    session_id = body.get("session_id")
    lat = body.get("lat")
    lon = body.get("lon")
    if not isinstance(session_id, str):
        return jsonify({"error": "invalid_session"}), 400

    uid, farmer_name = _current_uid_and_name()
    ref = db().collection(CHAT_SESSIONS_COLLECTION).document(session_id)
    snap = ref.get()
    if not snap.exists or snap.to_dict().get("uid") != uid:
        return jsonify({"error": "not_found"}), 404

    data = snap.to_dict()
    if data.get("report_status"):
        return jsonify({"error": "already_reported"}), 400
    if not _should_report(data.get("diagnosis") or {}):
        return jsonify({"error": "not_reportable"}), 400

    neighborhood = nearest_neighborhood(lat, lon) if lat is not None and lon is not None else None
    update = {
        "farmer_name": farmer_name,
        "report_status": "submitted",
        "neighborhood_id": neighborhood["id"] if neighborhood else None,
        "neighborhood_name": neighborhood["name"] if neighborhood else None,
    }
    if lat is not None and lon is not None:
        update["location"] = {"lat": lat, "lon": lon}
    ref.update(update)

    return jsonify({"reported": True, "neighborhood_name": update["neighborhood_name"]})


@bp.route("/chat-sessions")
def chat_sessions():
    uid, _ = _current_uid_and_name()
    return jsonify({"sessions": _list_chat_sessions(uid)})


@bp.route("/chat-sessions/<session_id>")
def chat_session_detail(session_id):
    uid, _ = _current_uid_and_name()
    chat = _get_chat_session(uid, session_id)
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
        uid, _ = _current_uid_and_name()
        _append_chat_messages(
            uid, session_id,
            [messages[-1], {"role": "assistant", "content": reply}],
        )

    return jsonify({"reply": reply})


@bp.route("/continue-guest", methods=["POST"])
def continue_guest():
    _guest_uid()
    session["guest_started"] = True
    return ("", 204)


# ============ حساب مزارع اختياري — نفس نمط تسجيل دخول البلدية، لكن يبقى المزارع
# قادرًا على استخدام الصفحة كزائر بدون أي حساب ============

def _render_auth(active_tab, **overrides):
    ctx = {
        "active_tab": active_tab,
        "login_error": None, "login_phone": "",
        "signup_error": None, "signup_name": "", "signup_phone": "",
    }
    ctx.update(overrides)
    return render_template("farmer_auth.html", **ctx)


@bp.route("/login")
def login_screen():
    return _render_auth("login")


@bp.route("/auth/login", methods=["POST"])
def auth_login():
    phone = normalize_phone(request.form.get("phone", ""))
    password = request.form.get("password", "")

    if not is_valid_saudi_phone(phone):
        return _render_auth("login", login_error="أدخل رقم جوال سعودي صحيح (05xxxxxxxx)", login_phone=phone)
    if len(password) < 4:
        return _render_auth("login", login_error="أدخل كلمة المرور", login_phone=phone)

    email = synthetic_email(phone, ROLE)
    try:
        result = sign_in_with_password(email, password)
    except AuthError as e:
        return _render_auth("login", login_error=auth_error_message(e.code), login_phone=phone)

    uid = result["localId"]
    profile_snap = db().collection("users").document(uid).get()
    if not profile_snap.exists or profile_snap.to_dict().get("role") != ROLE:
        return _render_auth(
            "login",
            login_error=auth_error_message("INVALID_LOGIN_CREDENTIALS"),
            login_phone=phone,
        )

    profile = profile_snap.to_dict()
    login_user(uid, ROLE, profile["name"], profile["phone"])
    return redirect(url_for("farmer.dashboard"))


@bp.route("/auth/signup", methods=["POST"])
def auth_signup():
    name = request.form.get("name", "").strip()
    phone = normalize_phone(request.form.get("phone", ""))
    password = request.form.get("password", "")
    password2 = request.form.get("password2", "")

    def error(msg):
        return _render_auth("signup", signup_error=msg, signup_name=name, signup_phone=phone)

    if len(name) < 3:
        return error("أدخل اسمك كاملًا")
    if not is_valid_saudi_phone(phone):
        return error("أدخل رقم جوال سعودي صحيح (05xxxxxxxx)")
    if len(password) < 8:
        return error("كلمة المرور يجب ألا تقل عن 8 أحرف")
    if password != password2:
        return error("كلمتا المرور غير متطابقتين")

    email = synthetic_email(phone, ROLE)
    try:
        result = sign_up_with_password(email, password)
    except AuthError as e:
        return error(auth_error_message(e.code))

    uid = result["localId"]
    db().collection("users").document(uid).set({
        "name": name,
        "phone": phone,
        "role": ROLE,
        "createdAt": admin_firestore.SERVER_TIMESTAMP,
    })
    login_user(uid, ROLE, name, phone)
    return redirect(url_for("farmer.dashboard"))


@bp.route("/auth/logout", methods=["POST"])
def auth_logout():
    logout_user()
    return redirect(url_for("farmer.dashboard"))
