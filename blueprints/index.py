import re

from flask import Blueprint, render_template, request, redirect, url_for
from firebase_admin import firestore as admin_firestore

from auth import login_user, logout_user
from firebase_client import (
    db, synthetic_email, sign_in_with_password, sign_up_with_password,
    auth_error_message, AuthError,
)

bp = Blueprint("index", __name__)

ROLE_NAMES = {"citizen": "المواطن", "farmer": "مزارع", "municipality": "بلدية"}
NEXT_PAGE_FOR = {
    "citizen": "citizen.dashboard",
    "farmer": "farmer.dashboard",
    "municipality": "municipality.dashboard",
}

PHONE_RE = re.compile(r"0?5[0-9]{8}")


def _normalize_phone(value):
    return "".join(ch for ch in value.strip() if ch.isdigit())


def _is_valid_saudi_phone(value):
    return bool(PHONE_RE.fullmatch(value))


def _render(active_tab, initial_role, **overrides):
    ctx = {
        "role_names": ROLE_NAMES,
        "initial_role": initial_role,
        "active_tab": active_tab,
        "login_error": None, "login_phone": "",
        "signup_error": None, "signup_name": "", "signup_phone": "",
    }
    ctx.update(overrides)
    return render_template("index.html", **ctx)


@bp.route("/")
def role_screen():
    role = request.args.get("role")
    initial_role = role if role in ROLE_NAMES else None
    return _render("login", initial_role)


@bp.route("/auth/login", methods=["POST"])
def login():
    role = request.form.get("role")
    phone = _normalize_phone(request.form.get("phone", ""))
    password = request.form.get("password", "")

    if role not in ROLE_NAMES:
        return redirect(url_for("index.role_screen"))
    if not _is_valid_saudi_phone(phone):
        return _render("login", role, login_error="أدخل رقم جوال سعودي صحيح (05xxxxxxxx)", login_phone=phone)
    if len(password) < 4:
        return _render("login", role, login_error="أدخل كلمة المرور", login_phone=phone)

    email = synthetic_email(phone, role)
    try:
        result = sign_in_with_password(email, password)
    except AuthError as e:
        return _render("login", role, login_error=auth_error_message(e.code), login_phone=phone)

    uid = result["localId"]
    profile_snap = db().collection("users").document(uid).get()
    if not profile_snap.exists or profile_snap.to_dict().get("role") != role:
        return _render(
            "login", role,
            login_error=auth_error_message("INVALID_LOGIN_CREDENTIALS"),
            login_phone=phone,
        )

    profile = profile_snap.to_dict()
    login_user(uid, role, profile["name"], profile["phone"])
    return redirect(url_for(NEXT_PAGE_FOR[role]))


@bp.route("/auth/signup", methods=["POST"])
def signup():
    role = request.form.get("role")
    name = request.form.get("name", "").strip()
    phone = _normalize_phone(request.form.get("phone", ""))
    password = request.form.get("password", "")
    password2 = request.form.get("password2", "")

    if role not in ROLE_NAMES:
        return redirect(url_for("index.role_screen"))

    def error(msg):
        return _render("signup", role, signup_error=msg, signup_name=name, signup_phone=phone)

    if len(name) < 3:
        return error("أدخل اسمك كاملًا")
    if not _is_valid_saudi_phone(phone):
        return error("أدخل رقم جوال سعودي صحيح (05xxxxxxxx)")
    if len(password) < 8:
        return error("كلمة المرور يجب ألا تقل عن 8 أحرف")
    if password != password2:
        return error("كلمتا المرور غير متطابقتين")

    email = synthetic_email(phone, role)
    try:
        result = sign_up_with_password(email, password)
    except AuthError as e:
        return error(auth_error_message(e.code))

    uid = result["localId"]
    db().collection("users").document(uid).set({
        "name": name,
        "phone": phone,
        "role": role,
        "createdAt": admin_firestore.SERVER_TIMESTAMP,
    })
    login_user(uid, role, name, phone)
    return redirect(url_for(NEXT_PAGE_FOR[role]))


@bp.route("/auth/logout", methods=["POST"])
def logout():
    logout_user()
    return redirect(url_for("index.role_screen"))
